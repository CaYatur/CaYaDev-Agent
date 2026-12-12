"""Botlar mode endpoints (/ui/api/bots/*), local UI only."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from .api_ui import _conv_out, require_local
from .bots import BotError, monogram
from .project_fs import SandboxError, validate_project_dir

router = APIRouter(prefix="/ui/api/bots", dependencies=[Depends(require_local)])


def _mgr(request: Request):
    return request.app.state.tilvar.bots


def _view(mgr, b: dict) -> dict:
    return {**b, "status": mgr.status(b["id"]), "workspaces": mgr.store.workspaces(b["id"]),
            "threads": len(mgr.store.threads(b["id"]))}


@router.get("")
async def list_bots(request: Request):
    m = _mgr(request)
    return {"bots": [_view(m, b) for b in m.store.list()], "paused": m.paused_tasks(), "settings": request.app.state.tilvar.config.bots.model_dump()}


@router.get("/catalog")
async def catalog(request: Request):
    st = request.app.state.tilvar
    builtin = [{"id": n, "name": n, "description": t.description} for n, t in st.tools.builtin.items() if st.tools.is_enabled(t, st.config)]
    servers = sorted({n.split("__")[0] for n in st.tools.mcp_tools})
    return {"tools": builtin + [{"id": "mcp:" + s, "name": s, "description": "MCP sunucusu"} for s in servers]}


@router.post("")
async def create_bot(request: Request):
    m = _mgr(request)
    try:
        b = m.store.save(await request.json())
    except ValueError as e:
        raise HTTPException(400, str(e))
    m.log("bot", b["id"], f"Bot oluşturuldu: {b['name']}")
    return _view(m, b)


@router.get("/{bid}")
async def get_bot(bid: str, request: Request):
    m = _mgr(request)
    b = m.store.get(bid)
    if not b:
        raise HTTPException(404, "Bot bulunamadı.")
    st = request.app.state.tilvar
    return {**_view(m, b), "thread_list": [_conv_out(c, st.config) for c in m.store.threads(bid)]}


@router.put("/{bid}")
async def update_bot(bid: str, request: Request):
    m = _mgr(request)
    if not m.store.get(bid):
        raise HTTPException(404, "Bot bulunamadı.")
    try:
        b = m.store.save(await request.json(), bid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _view(m, b)


@router.post("/{bid}/duplicate")
async def duplicate_bot(bid: str, request: Request):
    m = _mgr(request)
    b = m.store.get(bid)
    if not b:
        raise HTTPException(404, "Bot bulunamadı.")
    data = {k: b[k] for k in ("role", "system_prompt", "model", "think", "num_ctx", "tools", "unlimited", "unlimited_peers")}
    nb = m.store.save({**data, "name": b["name"] + " (kopya)"})
    for w in m.store.workspaces(bid):
        m.store.add_workspace(nb["id"], w["path"], w["mode"], w["name"])
    return _view(m, nb)


@router.delete("/{bid}")
async def delete_bot(bid: str, request: Request):
    m = _mgr(request)
    b = m.store.get(bid)
    if not b:
        raise HTTPException(404, "Bot bulunamadı.")
    m.store.delete(bid)
    m.log("bot", None, f"Bot silindi: {b['name']}")
    return {"ok": True}


@router.post("/{bid}/threads")
async def new_thread(bid: str, request: Request):
    m = _mgr(request)
    b = m.store.get(bid)
    if not b:
        raise HTTPException(404, "Bot bulunamadı.")
    return {"id": m.store.create_thread(b)}


@router.post("/{bid}/workspaces")
async def add_ws(bid: str, request: Request):
    m = _mgr(request)
    if not m.store.get(bid):
        raise HTTPException(404, "Bot bulunamadı.")
    body = await request.json()
    try:
        real = validate_project_dir(str(body.get("path") or ""))
    except SandboxError as e:
        raise HTTPException(400, str(e))
    request.app.state.tilvar.db.touch_project_dir(str(real))
    return m.store.add_workspace(bid, str(real), body.get("mode") or "rw", body.get("name") or "")


@router.patch("/{bid}/workspaces/{wid}")
async def mode_ws(bid: str, wid: str, request: Request):
    body = await request.json()
    request.app.state.tilvar.db.execute("UPDATE bot_workspaces SET mode=? WHERE id=? AND bot_id=?",
                                        ("ro" if body.get("mode") == "ro" else "rw", wid, bid))
    return {"ok": True}


@router.delete("/{bid}/workspaces/{wid}")
async def del_ws(bid: str, wid: str, request: Request):
    request.app.state.tilvar.db.execute("DELETE FROM bot_workspaces WHERE id=? AND bot_id=?", (wid, bid))
    return {"ok": True}


@router.get("/activity/list")
async def activity(request: Request, bot: str = "", limit: int = 100, before: int = 0):
    return _mgr(request).activity(bot or None, max(1, min(limit, 500)), before or None)


@router.get("/activity/stream")
async def activity_stream(request: Request):
    m = _mgr(request)
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    m.listeners.add(q)

    async def gen():
        try:
            yield "data: " + json.dumps({"type": "hello", "status": {b["id"]: m.status(b["id"]) for b in m.store.list()}}) + "\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield "data: " + json.dumps(ev, ensure_ascii=False) + "\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                if await request.is_disconnected():
                    break
        finally:
            m.listeners.discard(q)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.post("/tasks/{root_id}/resume")
async def resume(root_id: str, request: Request):
    body = await request.json()
    try:
        t = _mgr(request).decide(root_id, str(body.get("action") or "continue"), int(body.get("amount") or 0))
    except BotError as e:
        raise HTTPException(404, str(e))
    return {"ok": True, "task": t}


@router.post("/{bid}/reset")
async def reset_bot(bid: str, request: Request):
    try:
        return await _mgr(request).reset_bot(bid)
    except BotError as e:
        raise HTTPException(404, str(e))


def _env_num_parallel() -> str | None:
    import os
    import sys
    v = os.environ.get("OLLAMA_NUM_PARALLEL")
    if v or sys.platform != "win32":
        return v or None
    try:
        import winreg
        for root, path in ((winreg.HKEY_CURRENT_USER, "Environment"),
                           (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
            try:
                with winreg.OpenKey(root, path) as k:
                    return str(winreg.QueryValueEx(k, "OLLAMA_NUM_PARALLEL")[0])
            except OSError:
                continue
    except ImportError:
        pass
    return None


@router.get("/info/parallel")
async def parallel_info(request: Request):
    """Ollama parallel hints: loaded models (/api/ps) and OLLAMA_NUM_PARALLEL (env / Windows registry, best effort)."""
    import httpx
    st = request.app.state.tilvar
    out = {"num_parallel": _env_num_parallel(), "loaded": [], "max_parallel": st.config.bots.max_parallel, "ollama": None}
    for ep in st.config.endpoints:
        if ep.type != "ollama":
            continue
        try:
            async with httpx.AsyncClient(timeout=3) as c:
                r = await c.get(ep.base_url.rstrip("/") + "/api/ps")
            out["ollama"] = ep.base_url
            out["loaded"] = [{"name": m.get("name"), "vram": m.get("size_vram"), "ctx": m.get("context_length")} for m in r.json().get("models", [])]
        except Exception:  # noqa: BLE001
            out["ollama"] = ep.base_url + " (ulaşılamadı)"
        break
    return out


@router.get("/tasks/list")
async def tasks_list(request: Request, limit: int = 100):
    return {"tasks": _mgr(request).list_tasks(min(max(limit, 1), 500))}


@router.post("/tasks/{tid}/stop")
async def task_stop(tid: str, request: Request):
    t = _mgr(request).stop_task(tid)
    if not t:
        raise HTTPException(404, "Görev bulunamadı.")
    return {"ok": True, "task": t}


@router.post("/tasks/{tid}/retry")
async def task_retry(tid: str, request: Request):
    try:
        return await _mgr(request).retry_task(tid)
    except BotError as e:
        raise HTTPException(400, str(e))


@router.post("/stop-all")
async def stop_all(request: Request):
    return await _mgr(request).stop_all()


@router.put("/settings/limits")
async def put_settings(request: Request):
    st = request.app.state.tilvar
    body = await request.json()
    cfg = st.config.model_copy(deep=True)
    cur = cfg.bots.model_dump()
    for k, v in body.items():
        if k in cur and k != "pair_allowlist":
            cur[k] = v
    if isinstance(body.get("pair_allowlist"), list):
        cur["pair_allowlist"] = [[str(x) for x in p][:2] for p in body["pair_allowlist"] if isinstance(p, list) and len(p) == 2]
    from .config import BotSettings
    try:
        cfg.bots = BotSettings.model_validate(cur)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Geçersiz ayar: {e}")
    st.store.save(cfg)
    return cfg.bots.model_dump()
