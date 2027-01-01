"""CaYaDev Tilvar v1 yerel PyTorch çıkarım modeli ve KV önbelleği (Apache-2.0).

Mimari (CaYatur/Tilvar): decoder-only transformer, 8 katman, n_embd=960, 12 kafa,
RoPE (interleaved pairs), RMSNorm, QK-norm, ReLU² MLP, value embeddings (0, 1, 6, 7),
U-net skip bağlantıları ve bağlı (tied) giriş/çıkış gömmesi.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import tilvar_format as F


@dataclass
class TilvarConfig:
    vocab_size: int = 49152
    block_size: int = 2048
    n_layer: int = 8
    n_head: int = 12
    n_kv_head: int = 12
    n_embd: int = 960
    rope_theta: float = 10000.0
    rms_norm_eps: float = 1e-6
    qk_norm: bool = True
    mlp_type: str = "relu2"
    value_embed: bool = True
    unet_skip: bool = True

    @classmethod
    def from_hf_json(cls, raw: dict[str, Any]) -> "TilvarConfig":
        return cls(
            vocab_size=int(raw.get("vocab_size", 49152)),
            block_size=int(raw.get("max_position_embeddings", 2048)),
            n_layer=int(raw.get("num_hidden_layers", 8)),
            n_head=int(raw.get("num_attention_heads", 12)),
            n_kv_head=int(raw.get("num_key_value_heads", raw.get("num_attention_heads", 12))),
            n_embd=int(raw.get("hidden_size", 960)),
            rope_theta=float(raw.get("rope_theta", 10000.0)),
            rms_norm_eps=float(raw.get("rms_norm_eps", 1e-6)),
            qk_norm=bool(raw.get("qk_norm", True)),
            mlp_type=str(raw.get("hidden_act", "relu2")),
            value_embed=bool(raw.get("value_embed_layers")),
            unet_skip=bool(raw.get("unet_skip", True)),
        )


def _import_runtime():
    try:
        import torch
        import torch.nn as nn
        import torch.nn.functional as tF
        from safetensors.torch import load_file
        from tokenizers import Tokenizer
    except ImportError as e:
        from .tilvar_runtime import is_frozen
        if is_frozen():
            raise RuntimeError(
                "Tilvar çalışma paketleri henüz indirilmedi. "
                "Ayarlar > Modeller bölümünden 'Çalışma paketlerini indir' düğmesine tıklayın."
            ) from e
        raise RuntimeError(
            "Tilvar'ı yerel çalıştırmak için 'torch', 'safetensors' ve 'tokenizers' paketleri gerekli. "
            'Kurmak için: pip install torch safetensors "tokenizers>=0.20,<1.0"'
        ) from e
    return torch, nn, tF, load_file, Tokenizer


def _build_classes():
    torch, nn, tF, _, _ = _import_runtime()

    class RMSNorm(nn.Module):
        def __init__(self, dim: int, eps: float = 1e-6):
            super().__init__()
            self.eps = eps
            self.weight = nn.Parameter(torch.ones(dim))

        def forward(self, x):
            xf = x.float()
            xf = xf * torch.rsqrt(xf.pow(2).mean(-1, keepdim=True) + self.eps)
            return xf.type_as(x) * self.weight

    def rope_cache(seq_len: int, head_dim: int, theta: float, device):
        inv = 1.0 / (theta ** (torch.arange(0, head_dim, 2, device=device).float() / head_dim))
        t = torch.arange(seq_len, device=device).float()
        freqs = torch.outer(t, inv)
        return freqs.cos(), freqs.sin()

    def apply_rope(x, cos, sin):
        x1, x2 = x[..., 0::2], x[..., 1::2]
        cos, sin = cos[None, None], sin[None, None]
        out = torch.stack((x1 * cos - x2 * sin, x1 * sin + x2 * cos), dim=-1)
        return out.flatten(-2).type_as(x)

    class Attention(nn.Module):
        def __init__(self, cfg: TilvarConfig):
            super().__init__()
            self.n_head = cfg.n_head
            self.n_kv_head = cfg.n_kv_head or cfg.n_head
            self.head_dim = cfg.n_embd // cfg.n_head
            self.kv_dim = self.n_kv_head * self.head_dim
            self.qkv = nn.Linear(cfg.n_embd, cfg.n_embd + 2 * self.kv_dim, bias=False)
            self.proj = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
            self.qk_norm = cfg.qk_norm
            if cfg.qk_norm:
                self.q_norm = RMSNorm(self.head_dim, cfg.rms_norm_eps)
                self.k_norm = RMSNorm(self.head_dim, cfg.rms_norm_eps)

    class ReLU2(nn.Module):
        def __init__(self, cfg: TilvarConfig):
            super().__init__()
            hidden = 4 * cfg.n_embd
            self.w_up = nn.Linear(cfg.n_embd, hidden, bias=False)
            self.w_down = nn.Linear(hidden, cfg.n_embd, bias=False)

        def forward(self, x):
            return self.w_down(tF.relu(self.w_up(x)).square())

    class Block(nn.Module):
        def __init__(self, cfg: TilvarConfig):
            super().__init__()
            self.norm1 = RMSNorm(cfg.n_embd, cfg.rms_norm_eps)
            self.attn = Attention(cfg)
            self.norm2 = RMSNorm(cfg.n_embd, cfg.rms_norm_eps)
            self.mlp = ReLU2(cfg)

    class TilvarGPT(nn.Module):
        def __init__(self, cfg: TilvarConfig):
            super().__init__()
            self.cfg = cfg
            self.tok_emb = nn.Embedding(cfg.vocab_size, cfg.n_embd)
            self.blocks = nn.ModuleList([Block(cfg) for _ in range(cfg.n_layer)])
            self.norm_f = RMSNorm(cfg.n_embd, cfg.rms_norm_eps)
            self.lm_head = nn.Linear(cfg.n_embd, cfg.vocab_size, bias=False)
            self.lm_head.weight = self.tok_emb.weight
            kv_dim = (cfg.n_kv_head or cfg.n_head) * (cfg.n_embd // cfg.n_head)
            if cfg.value_embed:
                self.value_emb = nn.Embedding(cfg.vocab_size, kv_dim)
                L = cfg.n_layer
                self.ve_layers = sorted({0, 1, L - 2, L - 1} & set(range(L)))
                self.ve_lambda = nn.Parameter(torch.full((len(self.ve_layers),), 0.5))
            if cfg.unet_skip:
                self.skip_w = nn.Parameter(torch.ones(cfg.n_layer // 2))
            cos, sin = rope_cache(cfg.block_size, cfg.n_embd // cfg.n_head, cfg.rope_theta, "cpu")
            self.register_buffer("rope_cos", cos, persistent=False)
            self.register_buffer("rope_sin", sin, persistent=False)

    class KVCache:
        def __init__(self, model: TilvarGPT):
            self.m = model
            self.bs = model.cfg.block_size
            self.k: list[Any] = [None] * len(model.blocks)
            self.v: list[Any] = [None] * len(model.blocks)
            self.history: list[int] = []
            self.n = 0

        @torch.no_grad()
        def step(self, tokens: list[int]):
            tokens = list(tokens)
            self.history.extend(tokens)
            dev = self.m.tok_emb.weight.device
            if len(self.history) > self.bs:
                self.history = self.history[-self.bs:]
                self.k = [None] * len(self.m.blocks)
                self.v = [None] * len(self.m.blocks)
                self.n = 0
                return self._forward(torch.tensor([self.history], device=dev), incremental=False)
            return self._forward(torch.tensor([tokens], device=dev), incremental=True)

        def _forward(self, idx, incremental: bool):
            m, c = self.m, self.m.cfg
            B, T = idx.shape
            p0 = self.n if incremental else 0
            cos, sin = m.rope_cos[p0:p0 + T], m.rope_sin[p0:p0 + T]
            x = m.tok_emb(idx)
            ve_all = m.value_emb(idx) if c.value_embed else None
            L = len(m.blocks)
            skips = []
            for i, blk in enumerate(m.blocks):
                if c.unet_skip and i >= L - L // 2 and skips:
                    x = x + m.skip_w[L - 1 - i] * skips.pop()
                ve, lam = None, None
                if ve_all is not None and i in m.ve_layers:
                    ve, lam = ve_all, m.ve_lambda[m.ve_layers.index(i)]
                h = blk.norm1(x)
                x = x + self._attn(blk.attn, i, h, cos, sin, ve, lam, p0)
                x = x + blk.mlp(blk.norm2(x))
                if c.unet_skip and i < L // 2:
                    skips.append(x)
            self.n = p0 + T
            return m.lm_head(m.norm_f(x[:, [-1], :]))[:, -1, :].float()

        def _attn(self, a, i: int, x, cos, sin, ve, lam, p0: int):
            B, T, C = x.shape
            q, k, v = a.qkv(x).split([C, a.kv_dim, a.kv_dim], dim=2)
            q = q.view(B, T, a.n_head, a.head_dim).transpose(1, 2)
            k = k.view(B, T, a.n_kv_head, a.head_dim).transpose(1, 2)
            if ve is not None:
                v = v + lam * ve
            v = v.view(B, T, a.n_kv_head, a.head_dim).transpose(1, 2)
            if a.qk_norm:
                q, k = a.q_norm(q), a.k_norm(k)
            q, k = apply_rope(q, cos, sin), apply_rope(k, cos, sin)
            if p0 and self.k[i] is not None:
                k = torch.cat([self.k[i], k], dim=2)
                v = torch.cat([self.v[i], v], dim=2)
            self.k[i], self.v[i] = k, v
            if a.n_kv_head != a.n_head:
                rep = a.n_head // a.n_kv_head
                k = k.repeat_interleave(rep, dim=1)
                v = v.repeat_interleave(rep, dim=1)
            if T == 1:
                y = tF.scaled_dot_product_attention(q, k, v)
            elif p0 == 0:
                y = tF.scaled_dot_product_attention(q, k, v, is_causal=True)
            else:
                S = k.size(2)
                mask = torch.arange(S, device=x.device)[None, :] <= (p0 + torch.arange(T, device=x.device))[:, None]
                y = tF.scaled_dot_product_attention(q, k, v, attn_mask=mask[None, None])
            return a.proj(y.transpose(1, 2).contiguous().view(B, T, C))

    return TilvarGPT, KVCache


def load_tilvar_model(model_dir: Path, device: str | None = None):
    """config.json, model.safetensors ve tokenizer.json dosyalarından Tilvar modelini yükler."""
    torch, _, _, load_file, Tokenizer = _import_runtime()
    TilvarGPT, KVCache = _build_classes()
    model_dir = Path(model_dir)
    raw_cfg = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    cfg = TilvarConfig.from_hf_json(raw_cfg)
    tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    bad = [t for t, i in F.SPECIAL_IDS.items() if tok.encode(t).ids != [i]]
    if bad:
        raise RuntimeError("Tilvar tokenizer özel token kimlikleri uyuşmuyor: " + ", ".join(bad[:4]))

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    if dev == "cpu":
        torch.set_num_threads(os.cpu_count() or 4)
    st = load_file(str(model_dir / "model.safetensors"), device="cpu")
    sd: dict[str, Any] = {}
    for k, v in st.items():
        if k.endswith("attn.q.weight"):
            p = k[:-len("q.weight")]
            sd[p + "qkv.weight"] = torch.cat([st[p + "q.weight"], st[p + "k.weight"], st[p + "v.weight"]], dim=0)
        elif k.endswith("attn.k.weight") or k.endswith("attn.v.weight"):
            continue
        else:
            sd[k] = v
    sd["lm_head.weight"] = sd["tok_emb.weight"]
    model = TilvarGPT(cfg)
    model.load_state_dict(sd)
    if dev == "cuda":
        model = model.to(dtype=torch.bfloat16, device=dev)
    else:
        model = model.to(device=dev)
    model.eval()
    return model, tok, KVCache, dev
