"""Native Ollama API backend (/api/chat, /api/tags, /api/show).

Robustness (lessons from CaYaDev AI Hub): always streams; idle-based timeouts (connect / first token / between
chunks) instead of a total timeout; retries with backoff before any output; clear Turkish errors; thinking field
kept apart from the answer; keep_alive; explicit num_ctx; model warm-up.
"""
from __future__ import annotations

import contextlib
import json
import logging
from typing import Any, AsyncIterator

import httpx

from ..multimodal import AttachmentError, image_urls, parse_data_url
from ..types import BackendChunk, BackendError
from .base import _Silence,  ChatBackend, Retryable, content_text
from .errors import classify

log = logging.getLogger("tilvar.ollama")

_OPTION_MAP = {"max_tokens": "num_predict", "max_completion_tokens": "num_predict"}
_TOP_LEVEL = {"keep_alive", "think", "format"}


def to_ollama_messages(messages: list[dict]) -> list[dict]:
    names: dict[str, str] = {}
    out = []
    for m in messages:
        role = m["role"]
        msg: dict[str, Any] = {"role": role, "content": content_text(m.get("content"))}
        urls = image_urls(m.get("content"))
        if urls:
            try:
                msg["images"] = [parse_data_url(u)[1] for u in urls]
            except AttachmentError as e:
                raise BackendError(str(e), 400) from e
        if role == "assistant" and m.get("tool_calls"):
            calls = []
            for tc in m["tool_calls"]:
                fn = tc["function"]
                names[tc.get("id", "")] = fn["name"]
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                calls.append({"function": {"name": fn["name"], "arguments": args}})
            msg["tool_calls"] = calls
        if role == "tool":
            name = m.get("name") or names.get(m.get("tool_call_id", ""), "")
            if name:
                msg["tool_name"] = name
        out.append(msg)
    return out


def context_length_from_show(data: dict) -> int | None:
    """model_info has "<arch>.context_length" (GGUF metadata) = the model's true maximum."""
    info = data.get("model_info") or {}
    vals = [v for k, v in info.items() if k.endswith(".context_length") and isinstance(v, int) and v > 0]
    return min(vals) if vals else None


def kv_bytes_per_token_from_show(data: dict) -> int | None:
    """Approximate KV-cache bytes per context token at f16, from GGUF metadata in /api/show.

    2 (K and V) * layers that keep a growing cache * kv heads * head dim * 2 bytes (f16).
    Hybrid models (recurrent/linear-attention layers) only count the full-attention layers.
    Returns None when the layout is unknown or unusual (shared KV, compressed attention,
    sliding window without a layer pattern), so the UI can omit the estimate.
    """
    info = data.get("model_info") or {}
    arch = info.get("general.architecture")
    if not arch:
        return None
    g = lambda k: info.get(f"{arch}.{k}")
    layers, heads = g("block_count"), g("attention.head_count")
    if not isinstance(layers, int) or layers <= 0:
        return None
    kv_heads = g("attention.head_count_kv")
    if isinstance(kv_heads, list):
        kv_heads = max(kv_heads) if kv_heads else None
    if not isinstance(kv_heads, int) or kv_heads <= 0:
        kv_heads = heads if isinstance(heads, int) and heads > 0 else None
    if not kv_heads:
        return None
    k_len, v_len = g("attention.key_length"), g("attention.value_length")
    if not (isinstance(k_len, int) and isinstance(v_len, int) and k_len > 0 and v_len > 0):
        emb = g("embedding_length")
        if not (isinstance(emb, int) and isinstance(heads, int) and heads > 0):
            return None
        k_len = v_len = emb // heads
    if g("attention.shared_kv_layers"):
        return None
    comp = g("attention.compress_ratios")
    if isinstance(comp, list) and any(comp):
        return None
    n = layers
    rec = g("attention.recurrent_layers")
    if isinstance(rec, list) and rec:
        n = sum(1 for x in rec[:layers] if not x)
    elif g("attention.sliding_window"):
        pat = g("attention.sliding_window_pattern")
        if isinstance(pat, list) and pat:
            n = sum(1 for x in pat[:layers] if not x)
        else:
            return None
    if n <= 0:
        return None
    return int(n * kv_heads * (k_len + v_len) * 2)


def _args_text(a) -> str:
    if a is None:
        return ""
    if isinstance(a, str):
        return a
    return json.dumps(a, ensure_ascii=False)


def _merge_calls(calls: list[dict], new: list[dict]) -> None:
    """Collect native tool calls. If a server streams argument pieces, append them to the open call."""
    for tc in new:
        fn = tc.get("function") or {}
        idx = tc.get("index")
        if calls and isinstance(fn.get("arguments"), str) and not fn.get("name") and idx is not None:
            prev = calls[-1].get("function") or {}
            if isinstance(prev.get("arguments"), str):
                prev["arguments"] += fn["arguments"]
                continue
        if calls and isinstance(fn.get("arguments"), str) and fn.get("name") and (calls[-1].get("function") or {}).get("name") == fn.get("name") \
                and isinstance((calls[-1].get("function") or {}).get("arguments"), str) and tc.get("_partial"):
            calls[-1]["function"]["arguments"] += fn["arguments"]
            continue
        calls.append(json.loads(json.dumps(tc)))


def _call_view(tc: dict) -> dict:
    fn = tc.get("function") or {}
    return {"name": fn.get("name") or "", "arguments": _args_text(fn.get("arguments"))}


class OllamaBackend(ChatBackend):
    silence_events = True

    def _client(self, read: float | None = None) -> httpx.AsyncClient:
        ep = self.endpoint
        # 'read' is None while streaming: silence is judged by iter_idle (first-token / idle budgets), not by httpx.
        return httpx.AsyncClient(base_url=ep.base_url.rstrip("/"),
                                 timeout=httpx.Timeout(connect=ep.connect_timeout, read=read, write=30.0, pool=10.0))

    async def list_models_detailed(self) -> list[dict]:
        """/api/tags: [{name, size, parameter_size, family, quantization}]"""
        async with self._client(10) as c:
            r = await c.get("/api/tags")
            r.raise_for_status()
            out = []
            for m in r.json().get("models", []):
                d = m.get("details") or {}
                out.append({"name": m["name"], "size": m.get("size") or 0, "parameter_size": d.get("parameter_size") or "",
                            "family": d.get("family") or "", "quantization": d.get("quantization_level") or ""})
            return out

    async def list_models(self) -> list[str]:
        return [m["name"] for m in await self.list_models_detailed()]

    async def is_loaded(self, model: str, num_ctx: int | None = None) -> bool:
        """/api/ps: is the model resident (with this context length)? Used to announce "Model yükleniyor"."""
        async with self._client(3) as c:
            r = await c.get("/api/ps")
            r.raise_for_status()
            for m in r.json().get("models", []):
                if m.get("name") == model or m.get("model") == model:
                    cl = m.get("context_length")
                    return not (num_ctx and cl and int(cl) != int(num_ctx))
            return False

    async def loaded_models(self) -> list[dict]:
        """/api/ps: [{"name", "context_length"}] of models currently resident."""
        async with self._client(3) as c:
            r = await c.get("/api/ps")
            r.raise_for_status()
            return [{"name": m.get("name") or m.get("model"), "context_length": m.get("context_length")}
                    for m in r.json().get("models", [])]

    async def model_info(self, model: str) -> dict:
        async with self._client(15) as c:
            r = await c.post("/api/show", json={"model": model})
            r.raise_for_status()
            d = r.json()
            return {"capabilities": [str(x) for x in d.get("capabilities", [])], "context_length": context_length_from_show(d),
                    "parameter_size": (d.get("details") or {}).get("parameter_size") or "",
                    "kv_bytes_per_token": kv_bytes_per_token_from_show(d)}

    async def capabilities(self, model: str) -> list[str]:
        return (await self.model_info(model))["capabilities"]

    async def warm_up(self, model: str, num_ctx: int | None = None) -> bool:
        """An /api/chat call with no messages loads the model and applies keep_alive + num_ctx, without generating."""
        ctx = int(num_ctx or self.endpoint.num_ctx or 0) or None
        try:
            if await self.is_loaded(model, ctx):
                return True
        except Exception:
            pass
        try:
            payload: dict[str, Any] = {"model": model, "messages": [], "stream": False,
                                       "keep_alive": self.endpoint.keep_alive}
            if ctx:
                payload["options"] = {"num_ctx": ctx}
            async with self._client(self.endpoint.first_token_timeout) as c:
                r = await c.post("/api/chat", json=payload)
                return r.status_code < 400
        except Exception as e:
            log.warning("Model ısıtılamadı (%s): %s", model, e)
            return False

    async def _alive(self) -> bool:
        try:
            async with self._client(5) as c:
                return (await c.get("/api/version")).status_code < 500
        except Exception:
            return False

    def build_payload(self, model: str, messages: list[dict], tools: list[dict] | None, options: dict[str, Any]) -> dict:
        opts = {**self.endpoint.options, **options}
        payload: dict[str, Any] = {"model": model, "messages": to_ollama_messages(messages), "stream": True}
        if self.endpoint.keep_alive:
            payload["keep_alive"] = self.endpoint.keep_alive
        o: dict[str, Any] = {}
        for k, v in opts.items():
            if v is None:
                continue
            if k in _TOP_LEVEL:
                payload[k] = v
            else:
                o[_OPTION_MAP.get(k, k)] = v
        if o:
            payload["options"] = o
        if tools:
            payload["tools"] = tools
        return payload

    async def stream_chat(self, model, messages, tools, options) -> AsyncIterator[BackendChunk]:
        payload = self.build_payload(model, messages, tools, options)
        stream = self.retrying(lambda: self._attempt(model, payload, bool(tools)))
        async with contextlib.aclosing(stream):
            async for chunk in stream:
                yield chunk

    async def _attempt(self, model: str, payload: dict, tools_offered: bool) -> AsyncIterator[BackendChunk]:
        ep = self.endpoint
        try:
            async with self._client(None) as c:
                async with c.stream("POST", "/api/chat", json=payload) as r:
                    if r.status_code >= 400:
                        body = (await r.aread()).decode("utf-8", "replace")
                        err, retryable = classify(r.status_code, body, model, tools_offered)
                        if retryable:
                            raise Retryable(err)
                        raise err
                    calls: list[dict] = []
                    async for line in self.iter_idle(r.aiter_lines(), self._alive):
                        if isinstance(line, _Silence):
                            yield BackendChunk(silence=line.seconds)
                            continue
                        if not line.strip():
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if data.get("error"):
                            err, retryable = classify(500, json.dumps({"error": data["error"]}), model, tools_offered)
                            if retryable and not calls:
                                raise Retryable(err)
                            raise err
                        msg = data.get("message") or {}
                        partial = None
                        if msg.get("tool_calls"):
                            _merge_calls(calls, msg["tool_calls"])
                            partial = [_call_view(c) for c in calls]
                        text = msg.get("content") or ""
                        think = msg.get("thinking") or ""
                        if data.get("done"):
                            usage = {"prompt_tokens": data.get("prompt_eval_count", 0) or 0,
                                     "completion_tokens": data.get("eval_count", 0) or 0,
                                     "eval_duration_ns": data.get("eval_duration", 0) or 0,
                                     "prompt_eval_duration_ns": data.get("prompt_eval_duration", 0) or 0,
                                     "load_duration_ns": data.get("load_duration", 0) or 0}
                            reason = "length" if data.get("done_reason") == "length" else "stop"
                            yield BackendChunk(text=text, thinking=think, tool_calls=calls, done=True, finish_reason=reason, usage=usage)
                            return
                        if text or think or partial:
                            yield BackendChunk(text=text, thinking=think, tool_progress=partial)
                        else:
                            yield BackendChunk(activity=True)
                    yield BackendChunk(tool_calls=calls, done=True, finish_reason="stop")
        except httpx.ConnectError as e:
            raise Retryable(BackendError(f"Ollama'ya bağlanılamadı ({ep.base_url}). Ollama çalışıyor mu? ('ollama serve')", 503)) from e
        except (httpx.ConnectTimeout, httpx.PoolTimeout) as e:
            raise Retryable(BackendError(f"Ollama'ya bağlanma zaman aşımına uğradı ({ep.base_url}).", 504)) from e
        except (httpx.ReadError, httpx.RemoteProtocolError, httpx.WriteError) as e:
            raise Retryable(BackendError(f"Ollama bağlantısı koptu: {type(e).__name__}.", 502)) from e
        except httpx.TimeoutException as e:
            raise Retryable(BackendError("Ollama zaman aşımına uğradı.", 504)) from e
