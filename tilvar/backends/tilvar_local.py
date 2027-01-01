"""Yerel Tilvar arka ucu (endpoint türü: "tilvar_local"): harici sunucu gerektirmeden PyTorch + KV önbellekle çalışır.

Hugging Face'ten (CaYatur/Tilvar) indirilen resmi safetensors ağırlıklarını doğrudan yükler,
tilvar_format.py ile eğitimdeki birebir sohbet/araç/düşünme biçimini kullanır ve tokenları
gerçek zamanlı akıtır (streaming).
"""
from __future__ import annotations

import asyncio
import gc
import logging
import threading
from pathlib import Path
from typing import Any, AsyncIterator

from .. import tilvar_format as F
from ..tilvar_manager import MODEL_CONTEXT_LENGTH, MODEL_ID, MODEL_PARAMETER_SIZE, TilvarManager
from ..tilvar_model import load_tilvar_model
from ..types import BackendChunk, BackendError
from .base import ChatBackend

log = logging.getLogger("tilvar.local")

THINK_LIMIT = 200
_ID_TO_SPECIAL = {i: t for t, i in F.SPECIAL_IDS.items()}

# Bellekte yüklü model önbelleği: model_dir -> (model, tok, KVCache, device)
_CACHE_LOCK = threading.Lock()
_LOADED: dict[str, tuple[Any, Any, Any, str]] = {}
_GEN_LOCK = threading.Lock()  # CPU/GPU çıkarımını çakışmadan sırayla çalıştır


def unload_local_model(model_dir: Path | None = None) -> None:
    """Bellekteki Tilvar modelini boşaltır (kaldırma veya yeniden indirme sırasında)."""
    with _CACHE_LOCK:
        if model_dir is None:
            _LOADED.clear()
        else:
            _LOADED.pop(str(Path(model_dir).resolve()), None)
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _think_on(opts: dict[str, Any]) -> bool:
    v = opts.get("think")
    if v is None:
        v = opts.get("reasoning_effort")
    if isinstance(v, str):
        return v.strip().lower() not in ("", "none", "off", "false", "no", "0", "kapali", "kapalı")
    return bool(v)


def _sample_next(logits, gen: list[int], *, temperature: float, repeat_penalty: float, ngram: int,
                 top_k: int, top_p: float, allow_think_end: bool, torch_mod):
    lg = logits[0].float().clone()
    if repeat_penalty != 1.0 and gen:
        prev = torch_mod.tensor(sorted(set(gen)), device=lg.device)
        sel = lg[prev]
        lg[prev] = torch_mod.where(sel > 0, sel / repeat_penalty, sel * repeat_penalty)
    if ngram > 1 and len(gen) >= ngram - 1:
        prefix = tuple(gen[-(ngram - 1):])
        for i in range(len(gen) - ngram + 1):
            if tuple(gen[i:i + ngram - 1]) == prefix:
                lg[gen[i + ngram - 1]] = -float("inf")
    lg[9] = -float("inf")  # <|think|> istemle açılır, model kendisi üretmez
    if not allow_think_end:
        lg[10] = -float("inf")
    if temperature <= 0:
        return int(lg.argmax())
    lg = lg / temperature
    if top_k and top_k > 0:
        v, _ = torch_mod.topk(lg, min(int(top_k), lg.size(-1)))
        lg[lg < v[-1]] = -float("inf")
    probs = torch_mod.softmax(lg, dim=-1)
    if top_p and 0 < top_p < 1.0:
        sp, si = torch_mod.sort(probs, descending=True)
        cum = sp.cumsum(-1)
        sp[(cum - sp) > top_p] = 0
        probs = torch_mod.zeros_like(probs).scatter_(-1, si, sp)
        s = probs.sum()
        if s > 0:
            probs = probs / s
    return int(torch_mod.multinomial(probs, 1).item())


class TilvarLocalBackend(ChatBackend):
    """Yerel indirilen CaYaDev Tilvar modelini çalıştıran arka uç."""

    def __init__(self, endpoint, manager: TilvarManager | None = None):
        super().__init__(endpoint)
        self._manager = manager

    def _model_dir(self) -> Path:
        if self._manager is not None:
            return self._manager.model_dir
        raw = (self.endpoint.base_url or "").strip()
        if raw and not raw.startswith(("http://", "https://")):
            return Path(raw)
        return Path("data") / "models" / "tilvar-v1"

    def _is_installed(self) -> bool:
        if self._manager is not None:
            return self._manager.is_installed()
        d = self._model_dir()
        return (d / "config.json").is_file() and (d / "tokenizer.json").is_file() and (d / "model.safetensors").is_file()

    def _get_loaded(self):
        if not self._is_installed():
            raise BackendError(
                "Tilvar modeli henüz indirilmedi. Model seçiciden veya Ayarlar > Modeller bölümünden 'Tilvar modelini indir' düğmesine tıklayın.",
                503,
            )
        if self._manager is not None:
            from ..tilvar_runtime import activate_runtime
            activate_runtime(self._manager.runtime_dir)
        d = self._model_dir().resolve()
        key = str(d)
        with _CACHE_LOCK:
            if key in _LOADED:
                return _LOADED[key]
        try:
            loaded = load_tilvar_model(d)
        except RuntimeError as e:
            raise BackendError(str(e), 503) from e
        except Exception as e:
            raise BackendError(f"Tilvar modeli yüklenemedi: {e}", 500) from e
        with _CACHE_LOCK:
            _LOADED[key] = loaded
        log.info("Tilvar yerel modeli yüklendi (%s, cihaz=%s).", d, loaded[3])
        return loaded

    async def list_models(self) -> list[str]:
        return [MODEL_ID] if self._is_installed() else []

    async def list_models_detailed(self) -> list[dict]:
        if not self._is_installed():
            return []
        size = self._manager.total_bytes if self._manager is not None else 735042444
        return [{"name": MODEL_ID, "size": size, "parameter_size": MODEL_PARAMETER_SIZE}]

    async def capabilities(self, model: str) -> list[str]:
        return ["completion", "tools", "thinking"]

    async def model_info(self, model: str) -> dict:
        return {
            "capabilities": await self.capabilities(model),
            "context_length": MODEL_CONTEXT_LENGTH,
            "parameter_size": MODEL_PARAMETER_SIZE,
        }

    async def warm_up(self, model: str, num_ctx: int | None = None) -> bool:
        if not self._is_installed():
            return False
        try:
            await asyncio.to_thread(self._get_loaded)
            return True
        except Exception as e:
            log.warning("Tilvar ısıtma başarısız: %s", e)
            return False

    async def stream_chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        options: dict[str, Any],
    ) -> AsyncIterator[BackendChunk]:
        opts = {**self.endpoint.options, **options}
        think = _think_on(opts)
        mode = str(opts.get("tilvar_system") or "short")
        prompt = F.render(messages, tools, think=think, system_mode=mode)

        # CaYatur/Tilvar önerilen ayarlar: temperature=0, repeat_penalty=1.10, 4-gram tekrar yasağı, max 320 token
        temperature = float(opts.get("temperature", 0.0))
        repeat_penalty = float(opts.get("repeat_penalty", 1.10))
        ngram = int(opts.get("ngram", 4))
        top_k = int(opts.get("top_k", 0) or 0)
        top_p = float(opts.get("top_p", 1.0) or 1.0)
        raw_max = opts.get("max_tokens") or opts.get("max_completion_tokens") or opts.get("num_predict")
        # Agent varsayılan 8192 gönderebilir; Tilvar için makul tavan 320 (kullanıcı küçük bir değer isterse ona uy)
        max_new = int(raw_max) if (raw_max and int(raw_max) <= 512) else 320

        loop = asyncio.get_running_loop()
        q: asyncio.Queue[BackendChunk | Exception | None] = asyncio.Queue()
        stop_flag = threading.Event()

        def _worker():
            try:
                import torch
                model_obj, tok, KVCache, _dev = self._get_loaded()
                with _GEN_LOCK:
                    st = F.OutputState(thinking_mode=think)
                    prompt_ids = tok.encode(prompt).ids
                    if len(prompt_ids) > model_obj.cfg.block_size:
                        prompt_ids = prompt_ids[-model_obj.cfg.block_size:]
                    kv = KVCache(model_obj)
                    logits = kv.step(prompt_ids)
                    gen: list[int] = []
                    finish = "stop"
                    for _ in range(max_new):
                        if stop_flag.is_set():
                            break
                        if st.in_think and st.think_tokens >= THINK_LIMIT:
                            st.feed_special("<|/think|>")
                            logits = kv.step([10])
                            continue
                        nxt = _sample_next(
                            logits,
                            gen,
                            temperature=temperature,
                            repeat_penalty=repeat_penalty,
                            ngram=ngram,
                            top_k=top_k,
                            top_p=top_p,
                            allow_think_end=st.in_think,
                            torch_mod=torch,
                        )
                        gen.append(nxt)
                        if nxt in _ID_TO_SPECIAL:
                            if not st.feed_special(_ID_TO_SPECIAL[nxt]):
                                break
                        else:
                            piece = tok.decode([nxt], skip_special_tokens=False)
                            th_txt, vis_txt = st.feed_text(piece)
                            if th_txt or vis_txt:
                                loop.call_soon_threadsafe(q.put_nowait, BackendChunk(text=vis_txt, thinking=th_txt))
                        logits = kv.step([nxt])
                    else:
                        finish = "length"

                    call = st.tool_call()
                    calls = []
                    if call is not None and call["name"]:
                        calls = [{"id": "", "function": {"name": call["name"], "arguments": call["arguments"]}}]
                        finish = "stop"
                    elif call is not None:
                        loop.call_soon_threadsafe(
                            q.put_nowait,
                            BackendChunk(text="<|tool_call|>" + str(call["arguments"])),
                        )
                    usage = {
                        "prompt_tokens": len(prompt_ids),
                        "completion_tokens": len(gen),
                        "total_tokens": len(prompt_ids) + len(gen),
                    }
                    loop.call_soon_threadsafe(
                        q.put_nowait,
                        BackendChunk(tool_calls=calls, done=True, finish_reason=finish, usage=usage),
                    )
            except Exception as e:
                loop.call_soon_threadsafe(q.put_nowait, e)
            finally:
                loop.call_soon_threadsafe(q.put_nowait, None)

        thread = threading.Thread(target=_worker, name="tilvar-local-gen", daemon=True)
        thread.start()
        try:
            while True:
                item = await q.get()
                if item is None:
                    break
                if isinstance(item, Exception):
                    if isinstance(item, BackendError):
                        raise item
                    raise BackendError(f"Tilvar üretim hatası: {item}", 500) from item
                yield item
        finally:
            stop_flag.set()
