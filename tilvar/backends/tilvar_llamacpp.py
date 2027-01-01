"""Tilvar on llama.cpp's llama-server, with Tilvar's own chat format (endpoint type "tilvar").

Tilvar's chat format uses special tokens (<|tool_call|>, <|cite|>, <|think|> ...) that a chat template cannot
express fully. So this backend renders the prompt itself (tilvar_format.render, identical to training) and calls
llama-server's raw /completion endpoint. Prompt special tokens are parsed by the server; generated special tokens
are not part of the returned text, so they are read back by token id (return_tokens).

To the agent, Tilvar then looks like a model with native tool calls: the default openai_tools adapter just works.

    endpoints:
      - id: tilvar
        type: tilvar
        base_url: http://localhost:8080     # llama-server -m tilvar.gguf --port 8080
        options: {temperature: 0.3, tilvar_system: short}

Options: temperature, top_k, top_p, min_p, repeat_penalty, seed, max_tokens; tilvar_system = short (the short system
prompt Tilvar was trained with, default) | keep (the agent's system prompt) | none; think = true starts every answer in
thinking mode (also turned on by reasoning_effort).
"""
from __future__ import annotations

import contextlib
import json
from typing import Any, AsyncIterator

import httpx

from .. import tilvar_format as F
from ..types import BackendChunk, BackendError
from .base import ChatBackend, Retryable
from .errors import classify

_SAMPLING = {"temperature", "top_k", "top_p", "min_p", "repeat_penalty", "seed", "presence_penalty",
             "frequency_penalty", "repeat_last_n", "typical_p"}
THINK_LIMIT = 200  # thinking is closed by force after this many tokens (same as the training-time test sampler)
_CHECKED: dict[str, dict[int, str]] = {}  # base_url -> special token id -> text (verified against the server)


def _think_on(opts: dict) -> bool:
    v = opts.get("think")
    if v is None:
        v = opts.get("reasoning_effort")
    if isinstance(v, str):
        return v.strip().lower() not in ("", "none", "off", "false", "no", "0")
    return bool(v)


class TilvarLlamaCppBackend(ChatBackend):
    def _client(self, read: float | None = None) -> httpx.AsyncClient:
        ep = self.endpoint
        headers = {"Authorization": f"Bearer {ep.api_key}"} if ep.api_key else {}
        base = ep.base_url.rstrip("/")
        if base.endswith("/v1"):
            base = base[:-3]
        return httpx.AsyncClient(base_url=base, headers=headers,
                                 timeout=httpx.Timeout(connect=ep.connect_timeout, read=read, write=30.0, pool=10.0))

    async def list_models(self) -> list[str]:
        async with self._client(10) as c:
            r = await c.get("/v1/models")
            r.raise_for_status()
            return [m["id"] for m in r.json().get("data", [])] or ["tilvar"]

    async def capabilities(self, model: str) -> list[str]:
        return ["completion", "tools"]

    async def model_info(self, model: str) -> dict:
        ctx = None
        with contextlib.suppress(Exception):
            async with self._client(5) as c:
                p = (await c.get("/props")).json()
                ctx = (p.get("default_generation_settings") or {}).get("n_ctx") or p.get("n_ctx")
        return {"capabilities": await self.capabilities(model), "context_length": ctx}

    async def warm_up(self, model: str, num_ctx: int | None = None) -> bool:
        return await self._alive()

    async def _alive(self) -> bool:
        try:
            async with self._client(5) as c:
                return (await c.get("/health")).status_code == 200
        except Exception:
            return False

    async def _specials(self, c: httpx.AsyncClient) -> dict[int, str]:
        """Checks that the server runs a Tilvar tokenizer (special token ids) once per server."""
        key = self.endpoint.base_url
        if key in _CHECKED:
            return _CHECKED[key]
        ids = sorted(F.SPECIAL_IDS.values())
        bad = []
        for tok, i in F.SPECIAL_IDS.items():
            r = await c.post("/tokenize", json={"content": tok, "parse_special": True})
            r.raise_for_status()
            if r.json().get("tokens") != [i]:
                bad.append(tok)
        if bad:
            raise BackendError("Bu sunucudaki model Tilvar tokenizer'ını kullanmıyor (özel tokenlar uyuşmuyor: "
                               + ", ".join(bad[:4]) + "). 'tilvar' uç noktası yalnız Tilvar GGUF'u ile çalışır.", 400)
        _CHECKED[key] = {i: t for t, i in F.SPECIAL_IDS.items() if i in ids}
        return _CHECKED[key]

    async def stream_chat(self, model, messages, tools, options) -> AsyncIterator[BackendChunk]:
        opts = {**self.endpoint.options, **options}
        think = _think_on(opts)
        mode = str(opts.get("tilvar_system") or "short")
        prompt = F.render(messages, tools, think=think, system_mode=mode)
        payload: dict[str, Any] = {"prompt": prompt, "stream": True, "return_tokens": True, "cache_prompt": True,
                                   # <|think|> is set by the mode, never generated; <|/think|> only while thinking
                                   "logit_bias": [[9, False]] + ([] if think else [[10, False]])}
        payload.update({k: v for k, v in opts.items() if k in _SAMPLING and v is not None})
        n = opts.get("max_tokens") or opts.get("max_completion_tokens") or opts.get("num_predict")
        if n:
            payload["n_predict"] = int(n)
        stream = self.retrying(lambda: self._attempt(model, payload, think))
        async with contextlib.aclosing(stream):
            async for chunk in stream:
                yield chunk

    async def _attempt(self, model: str, payload: dict, think: bool) -> AsyncIterator[BackendChunk]:
        st = F.OutputState(thinking_mode=think)
        state = {"usage": None, "finish": "stop", "cut_think": False}
        try:
            async with self._client(None) as c:
                specials = await self._specials(c)
                async for ch in self._generate(c, model, payload, st, specials, state):
                    yield ch
                if state["cut_think"]:
                    # thinking ran too long: close it (as the training-time sampler does) and let the model answer
                    st.feed_special("<|/think|>")
                    more = {**payload, "prompt": payload["prompt"] + st.raw, "logit_bias": [[9, False], [10, False]]}
                    state["cut_think"] = False
                    async for ch in self._generate(c, model, more, st, specials, state):
                        yield ch
            call = st.tool_call()
            calls = []
            finish = state["finish"]
            if call is not None and call["name"]:
                calls = [{"id": "", "function": {"name": call["name"], "arguments": call["arguments"]}}]
                finish = "stop"
            elif call is not None:
                # malformed call: hand the raw text to the adapter's tolerant parser
                yield BackendChunk(text="<|tool_call|>" + str(call["arguments"]))
            yield BackendChunk(tool_calls=calls, done=True, finish_reason=finish, usage=state["usage"])
        except httpx.ConnectError as e:
            raise Retryable(BackendError(f"Tilvar sunucusuna bağlanılamadı ({self.endpoint.base_url}). llama-server çalışıyor mu?", 503)) from e
        except (httpx.ReadError, httpx.RemoteProtocolError, httpx.WriteError) as e:
            raise Retryable(BackendError(f"Tilvar sunucusu bağlantısı koptu: {type(e).__name__}.", 502)) from e
        except httpx.TimeoutException as e:
            raise Retryable(BackendError("Tilvar sunucusu zaman aşımına uğradı.", 504)) from e

    async def _generate(self, c: httpx.AsyncClient, model: str, payload: dict, st: F.OutputState,
                        specials: dict[int, str], state: dict) -> AsyncIterator[BackendChunk]:
        """One /completion request; feeds st. Stops at a closed tool call, the end of the turn or the thinking limit."""
        async with c.stream("POST", "/completion", json=payload) as r:
            if r.status_code >= 400:
                body = (await r.aread()).decode("utf-8", "replace")
                err, retryable = classify(r.status_code, body, model, False)
                if retryable:
                    raise Retryable(err)
                raise err
            go = True
            lines = self.iter_idle(r.aiter_lines(), self._alive)
            async with contextlib.aclosing(lines):
                async for line in lines:
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue
                    try:
                        obj = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    toks = obj.get("tokens") or []
                    text = obj.get("content") or ""
                    thought, shown = "", ""
                    sp = [t for t in toks if t in specials]
                    if sp:
                        # a chunk with a special token: its text (if any) belongs to the tokens before it
                        if text:
                            thought, shown = st.feed_text(text)
                        for t in sp:
                            if not st.feed_special(specials[t]):
                                go = False
                                break
                        if not st.in_call and not st.in_think:
                            shown += st.new_visible()
                    elif text:
                        thought, shown = st.feed_text(text)
                    if thought or shown:
                        yield BackendChunk(text=shown, thinking=thought)
                    else:
                        yield BackendChunk(activity=True)
                    if st.in_think and st.think_tokens >= THINK_LIMIT and not obj.get("stop"):
                        go = False
                        state["cut_think"] = True
                    if obj.get("stop") or not go:
                        if obj.get("stop"):
                            if obj.get("stop_type") == "limit":
                                state["finish"] = "length"
                            u = state["usage"] or {"prompt_tokens": 0, "completion_tokens": 0}
                            state["usage"] = {"prompt_tokens": u["prompt_tokens"] + int(obj.get("tokens_evaluated") or 0),
                                              "completion_tokens": u["completion_tokens"] + int(obj.get("tokens_predicted") or 0)}
                        break
