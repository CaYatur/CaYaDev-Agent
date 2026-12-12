"""OpenAI-compatible backend (llama.cpp server, Ollama /v1, vLLM, LM Studio...).

Same resilience as the Ollama backend: idle-based timeouts, retries before output, classified errors.
"""
from __future__ import annotations

import contextlib
import json
from typing import Any, AsyncIterator

import httpx

from ..types import BackendChunk, BackendError, ToolsNotSupported
from .base import ChatBackend, Retryable
from .errors import classify

_ALLOWED = {"temperature", "top_p", "max_tokens", "stop", "seed", "presence_penalty", "frequency_penalty",
            "top_k", "min_p", "repeat_penalty", "max_completion_tokens"}


def _clean_messages(messages: list[dict]) -> list[dict]:
    keep = ("role", "content", "tool_calls", "tool_call_id", "name")
    return [{k: v for k, v in m.items() if k in keep} for m in messages]


class OpenAICompatBackend(ChatBackend):
    def _client(self, read: float | None = None) -> httpx.AsyncClient:
        ep = self.endpoint
        headers = {"Authorization": f"Bearer {ep.api_key}"} if ep.api_key else {}
        return httpx.AsyncClient(base_url=ep.base_url.rstrip("/"), headers=headers,
                                 timeout=httpx.Timeout(connect=ep.connect_timeout, read=read, write=30.0, pool=10.0))

    async def list_models(self) -> list[str]:
        async with self._client(10) as c:
            r = await c.get("/models")
            r.raise_for_status()
            return [m["id"] for m in r.json().get("data", [])]

    async def _alive(self) -> bool:
        try:
            async with self._client(5) as c:
                return (await c.get("/models")).status_code < 500
        except Exception:
            return False

    async def stream_chat(self, model, messages, tools, options) -> AsyncIterator[BackendChunk]:
        opts = {**self.endpoint.options, **options}
        payload: dict[str, Any] = {"model": model, "messages": _clean_messages(messages), "stream": True,
                                   "stream_options": {"include_usage": True}}
        payload.update({k: v for k, v in opts.items() if k in _ALLOWED and v is not None})
        if tools:
            payload["tools"] = tools
        stream = self.retrying(lambda: self._attempt(model, payload, bool(tools)))
        async with contextlib.aclosing(stream):
            async for chunk in stream:
                yield chunk

    async def _attempt(self, model: str, payload: dict, tools_offered: bool) -> AsyncIterator[BackendChunk]:
        ep = self.endpoint
        try:
            async with self._client(None) as c:
                async with c.stream("POST", "/chat/completions", json=payload) as r:
                    if r.status_code >= 400:
                        body = (await r.aread()).decode("utf-8", "replace")
                        if tools_offered and "tool" in body.lower() and r.status_code in (400, 422, 500):
                            raise ToolsNotSupported(f"'{model}' modeli/sunucusu araç çağırmayı desteklemiyor: {body[:200]}", 400)
                        err, retryable = classify(r.status_code, body, model, tools_offered)
                        if retryable:
                            raise Retryable(err)
                        raise err
                    acc: dict[int, dict] = {}
                    finish = None
                    usage = None
                    async for line in self.iter_idle(r.aiter_lines(), self._alive):
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        if obj.get("usage"):
                            usage = {"prompt_tokens": obj["usage"].get("prompt_tokens", 0),
                                     "completion_tokens": obj["usage"].get("completion_tokens", 0)}
                        for ch in obj.get("choices") or []:
                            delta = ch.get("delta") or {}
                            for tc in delta.get("tool_calls") or []:
                                slot = acc.setdefault(tc.get("index", 0), {"id": "", "function": {"name": "", "arguments": ""}})
                                if tc.get("id"):
                                    slot["id"] = tc["id"]
                                fn = tc.get("function") or {}
                                slot["function"]["name"] += fn.get("name") or ""
                                args = fn.get("arguments")
                                if isinstance(args, dict):
                                    args = json.dumps(args)
                                slot["function"]["arguments"] += args or ""
                            if ch.get("finish_reason"):
                                finish = ch["finish_reason"]
                            think = delta.get("reasoning_content") or delta.get("reasoning") or ""
                            if delta.get("content") or think:
                                yield BackendChunk(text=delta.get("content") or "", thinking=think)
                    calls = [acc[i] for i in sorted(acc)]
                    yield BackendChunk(tool_calls=calls, done=True,
                                       finish_reason="length" if finish == "length" else "stop", usage=usage)
        except httpx.ConnectError as e:
            raise Retryable(BackendError(f"Model sunucusuna bağlanılamadı ({ep.base_url}).", 503)) from e
        except (httpx.ReadError, httpx.RemoteProtocolError, httpx.WriteError) as e:
            raise Retryable(BackendError(f"Model sunucusu bağlantısı koptu: {type(e).__name__}.", 502)) from e
        except httpx.TimeoutException as e:
            raise Retryable(BackendError("Model sunucusu zaman aşımına uğradı.", 504)) from e
