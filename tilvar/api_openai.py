"""OpenAI-compatible endpoints: POST /v1/chat/completions, GET /v1/models."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from .agent import AgentRequest
from .auth import Principal
from .sse import sse
from .streaming import with_keepalive
from .types import BackendError

router = APIRouter()
log = logging.getLogger("tilvar.api")


def oai_error(status: int, message: str, etype: str = "invalid_request_error", code: str | None = None,
              headers: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, headers=headers,
                        content={"error": {"message": message, "type": etype, "code": code}})


async def authenticate(request: Request) -> Principal | JSONResponse:
    state = request.app.state.tilvar
    auth = request.headers.get("authorization", "")
    key = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-api-key", "")
    principal = state.keys.verify(key) if key else None
    if principal is None:
        if not state.config.security.require_api_key:
            principal = Principal(kind="api_key", name="anonim", allowed_tools=["*"],
                                  rate_limit=state.config.security.default_rate_limit_per_minute)
        else:
            log.warning("Geçersiz veya eksik API anahtarı (%s)", request.client.host if request.client else "?")
            return oai_error(401, "Geçersiz veya eksik API anahtarı. 'Authorization: Bearer <anahtar>' başlığını gönderin.",
                             "authentication_error", "invalid_api_key")
    ok, retry = state.limiter.check(principal.key_id or principal.name, principal.rate_limit)
    if not ok:
        return oai_error(429, f"İstek sınırı aşıldı ({principal.rate_limit}/dk). {int(retry) + 1} sn sonra tekrar deneyin.",
                         "rate_limit_error", "rate_limit_exceeded", headers={"Retry-After": str(int(retry) + 1)})
    return principal


@router.get("/v1/models")
async def list_models(request: Request):
    p = await authenticate(request)
    if isinstance(p, JSONResponse):
        return p
    reg = request.app.state.tilvar.models
    models = await reg.list_models()
    visions = await asyncio.gather(*(reg.supports_vision(m) for m in models))
    now = int(time.time())
    return {"object": "list", "data": [
        {"id": m.id, "object": "model", "created": now, "owned_by": m.endpoint_id,
         "tilvar": {"display_name": m.display_name, "discovered": m.discovered, "backend_model": m.backend_model, "vision": v}}
        for m, v in zip(models, visions)] + _bot_models(request, now)}


def _bot_models(request: Request, now: int) -> list[dict]:
    st = request.app.state.tilvar
    if not st.config.bots.expose_api:
        return []
    return [{"id": "bot:" + b["slug"], "object": "model", "created": now, "owned_by": "bots",
             "tilvar": {"display_name": b["name"], "bot": True, "role": b.get("role") or ""}} for b in st.bots.store.list()]


@router.post("/v1/chat/completions")
async def chat_completions(request: Request):
    p = await authenticate(request)
    if isinstance(p, JSONResponse):
        return p
    try:
        body: dict[str, Any] = await request.json()
    except Exception:
        return oai_error(400, "Geçersiz JSON gövdesi.")
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        return oai_error(400, "'messages' alanı boş olmayan bir liste olmalı.")
    ext = body.get("tilvar") or {}
    options = {k: body[k] for k in ("temperature", "top_p", "max_tokens", "max_completion_tokens", "stop", "seed",
                                    "presence_penalty", "frequency_penalty") if body.get(k) is not None}
    if body.get("reasoning_effort") is not None:  # none|minimal|low|medium|high -> Ollama think (mapped per model in the agent)
        options["reasoning_effort"] = body["reasoning_effort"]
    n_ctx = ext.get("num_ctx") or body.get("num_ctx")
    if isinstance(n_ctx, int) and n_ctx > 0:
        options["num_ctx"] = n_ctx
    req = AgentRequest(messages=messages, model=body.get("model"), client_tools=body.get("tools"),
                       options=options, tool_choice=body.get("tool_choice"),
                       server_tools=ext.get("server_tools", True))
    _st = request.app.state.tilvar
    if isinstance(req.model, str) and req.model.startswith("bot:"):
        _b = _st.bots.store.find(req.model[4:]) if _st.config.bots.expose_api else None
        if not _b:
            return oai_error(404, f"Model bulunamadı: {req.model}", code="model_not_found")
        req.model = _b.get("model") or _st.config.default_model
        _opts = dict(req.options or {})
        if _b.get("think") and "think" not in _opts:
            _opts["think"] = {"on": True, "off": False}.get(_b["think"], _b["think"])
        if _b.get("num_ctx") and "num_ctx" not in _opts:
            _opts["num_ctx"] = _b["num_ctx"]
        req.options = _opts or None
        req.server_tools = [t for t in _b["tools"] if not t.startswith("mcp:")] if req.server_tools is True else req.server_tools
        req.system_extra = f"[Bot kimliği]\nAdın: {_b['name']}." + (f" Görevin: {_b['role']}" if _b.get("role") else "") + (
            "\n\n[Talimatlar]\n" + _b["system_prompt"] if _b.get("system_prompt") else "")
    _sec = request.app.state.tilvar.config.security
    if _sec.project_files_for_api_keys and _sec.project_files_api_root:
        req.project_dir = _sec.project_files_api_root  # only when explicitly enabled in config; fixed root
        req.project_cid = "api"
    agent = request.app.state.tilvar.agent
    try:
        await agent.check_request(req, p)
    except BackendError as e:
        return oai_error(e.status, str(e), "invalid_request_error" if e.status == 400 else "backend_error")
    cid = "chatcmpl-" + uuid.uuid4().hex[:24]
    created = int(time.time())
    include_usage = bool((body.get("stream_options") or {}).get("include_usage"))
    gen = agent.run(req, p)
    state_cfg = request.app.state.tilvar.config

    if not body.get("stream"):
        final = None
        try:
            async for ev in gen:
                if ev["type"] == "final":
                    final = ev
        except BackendError as e:
            log.error("Model hatası: %s", e)
            return oai_error(e.status, str(e), "backend_error")
        msg: dict[str, Any] = {"role": "assistant", "content": final["content"] or None}
        reasoning = "\n\n".join(m["_thinking"] for m in final["new_messages"] if m.get("_thinking"))
        if reasoning:
            msg["reasoning_content"] = reasoning
        if final["tool_calls"]:
            msg["tool_calls"] = final["tool_calls"]
        else:
            msg["content"] = final["content"]
        return {"id": cid, "object": "chat.completion", "created": created, "model": final["model"],
                "choices": [{"index": 0, "message": msg, "finish_reason": final["finish_reason"]}],
                "usage": final["usage"], "sources": final["sources"],
                "tilvar": {"steps": final["steps"], "metrics": final.get("metrics"), "server_tool_calls": [
                    {"name": m["tool_calls"][i]["function"]["name"], "arguments": m["tool_calls"][i]["function"]["arguments"]}
                    for m in final["new_messages"] if m.get("role") == "assistant" and m.get("tool_calls")
                    for i in range(len(m["tool_calls"]))
                    if m["tool_calls"][i]["id"] not in {c["id"] for c in final["tool_calls"]}]}}

    async def stream():
        model_name = body.get("model") or ""

        def chunk(delta: dict, finish=None, **extra):
            d = {"id": cid, "object": "chat.completion.chunk", "created": created, "model": model_name,
                 "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
            d.update(extra)
            return sse(d)
        first = True
        pump = with_keepalive(gen, state_cfg.agent.keepalive_seconds)
        try:
            async for kind, ev in pump:
                if kind == "keepalive":
                    yield ": keepalive\n\n"  # SSE comment, ignored by OpenAI clients; keeps proxies from timing out
                    continue
                t = ev["type"]
                if t == "model":
                    model_name = ev["model"]
                    yield chunk({"role": "assistant", "content": ""})
                    first = False
                elif t == "delta":
                    yield chunk({"content": ev["text"]})
                elif t == "thinking":
                    yield chunk({"reasoning_content": ev["text"]})  # DeepSeek/OpenAI-compatible reasoning delta
                elif t == "tool_call" and ev["executor"] == "server":
                    yield chunk({}, tilvar={"event": "tool_call", "name": ev["name"], "arguments": ev["arguments"]})
                elif t == "tool_result":
                    yield chunk({}, tilvar={"event": "tool_result", "name": ev["name"], "is_error": ev["is_error"],
                                            "content": ev["content"][:1000]})
                elif t == "final":
                    if ev["tool_calls"]:
                        yield chunk({"tool_calls": [{"index": i, **tc} for i, tc in enumerate(ev["tool_calls"])]})
                    yield chunk({}, ev["finish_reason"], sources=ev["sources"])
                    if include_usage:
                        yield sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                                   "model": model_name, "choices": [], "usage": ev["usage"]})
        except BackendError as e:
            log.error("Model hatası (stream): %s", e)
            if first:
                yield chunk({"role": "assistant", "content": ""})
            yield sse({"error": {"message": str(e), "type": "backend_error"}})
        except Exception:
            log.exception("Stream hatası")
            yield sse({"error": {"message": "Sunucu hatası oluştu.", "type": "server_error"}})
        finally:
            await pump.aclose()  # client went away -> cancel the agent run and the Ollama request
        yield sse("[DONE]")

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
