"""Endpoints for the local chat UI and settings (/ui/api/*). Local-only + CSRF header."""
from __future__ import annotations

import asyncio
import base64
import json
import re
from pathlib import Path
import logging
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from .adapters import list_adapters
from .mcp_presets import BY_ID, CATEGORIES, PRESETS, detect_runtimes, preset_to_server
from .agent import AgentRequest
from .auth import LOCAL_PRINCIPAL, is_local_address
from .config import AppConfig, EndpointConfig, McpServerConfig, ModelConfig, ToolSettings
from .sse import sse
from .streaming import with_keepalive
from .multimodal import (MAX_ATTACHMENTS, MAX_IMAGE_BYTES, AttachmentError, build_user_content, clean_files,
                             clean_images)
from .thinking import think_choices, think_mode
from .types import BackendError

log = logging.getLogger("tilvar.ui")
MASK = "••••••"


def require_local(request: Request):
    state = request.app.state.tilvar
    host = request.client.host if request.client else None
    if not is_local_address(host, state.config.security.local_networks):
        raise HTTPException(403, "Bu arayüz sadece yerel makineden kullanılabilir.")
    # CSRF: a custom header cannot be sent cross-site without a CORS preflight (which we never allow)
    if request.headers.get("x-tilvar-ui") != "1":
        raise HTTPException(403, "Geçersiz istek (X-Tilvar-UI başlığı eksik).")
    return state


router = APIRouter(prefix="/ui/api", dependencies=[Depends(require_local)])


def _mask(v: str) -> str:
    return (MASK + v[-4:]) if v and len(v) > 8 else (MASK if v else "")


def _unmask(new: str, old: str) -> str:
    return old if new and new.startswith(MASK) else new


@router.get("/app")
async def app_info(request: Request):
    cfg = request.app.state.tilvar.config
    return {"name": cfg.app.name, "tagline": cfg.app.tagline}


GROUPS = [("tilvar", "CaYaDev"), ("qwen", "Qwen"), ("gemma", "Gemma"), ("llama", "Llama"), ("phi", "Phi"), ("gpt-oss", "GPT-OSS"), ("glm", "GLM")]
GROUP_ORDER = ["Tanımlı modeller", "CaYaDev", "Qwen", "Gemma", "Llama", "Phi", "GPT-OSS", "GLM", "Diğer"]


def model_group(name: str) -> str:
    low = name.lower()
    return next((g for k, g in GROUPS if k in low), "Diğer")


def clean_model_name(name: str) -> str:
    n = name[:-7] if name.endswith(":latest") else name
    return n.removesuffix(" (ollama)")


def _visible(st, ms):
    """The mock model is hidden unless debug/test mode is on."""
    if st.config.server.debug:
        return ms
    vis = [m for m in ms if (st.config.endpoint(m.endpoint_id) or None) is None or st.config.endpoint(m.endpoint_id).type != "mock"]
    return vis or ms


def _default_num_ctx(st, ep, info) -> int:
    want = int((ep.num_ctx if ep else 0) or 8192)
    mx = info.get("context_length")
    return min(want, mx) if mx else want


@router.get("/models")
async def models(request: Request, refresh: bool = False):
    st = request.app.state.tilvar
    ms = _visible(st, await st.models.list_models(force=refresh))
    infos = await asyncio.gather(*(st.models.model_info(m) for m in ms))
    out = []
    for m, info in zip(ms, infos):
        caps = info.get("capabilities") or []
        ep = st.config.endpoint(m.endpoint_id)
        det = st.models.details(m)
        vision = m.vision if m.vision is not None else "vision" in caps
        tmode = think_mode(m.backend_model, caps)
        kind = ep.type if ep else ("tilvar_local" if m.endpoint_id == "tilvar-local" else "")
        name = m.display_name if kind == "tilvar_local" else clean_model_name(m.display_name if not m.discovered else m.backend_model)
        out.append({"id": m.id, "display_name": m.display_name, "name": name, "endpoint": m.endpoint_id,
                    "backend_model": m.backend_model, "discovered": m.discovered, "adapter": m.adapter, "kind": kind,
                    "group": model_group(m.backend_model) if m.discovered else "Tanımlı modeller",
                    "family_group": model_group(m.backend_model),
                    "size": det.get("size") or 0, "parameter_size": det.get("parameter_size") or info.get("parameter_size") or "",
                    "vision": vision, "thinking": tmode is not None, "think_mode": tmode, "think_choices": think_choices(tmode),
                    "tools": ("tools" in caps) if caps else None,
                    "context_length": info.get("context_length"), "num_ctx_default": _default_num_ctx(st, ep, info),
                    "kv_bytes_per_token": info.get("kv_bytes_per_token")})
    default = st.config.default_model
    ids = {o["id"] for o in out}
    if default not in ids and default + ":latest" in ids:
        default += ":latest"  # Ollama: "qwen3" means "qwen3:latest"
    if default not in ids and out:
        default = out[0]["id"]
    return {"default": default, "debug": st.config.server.debug, "group_order": GROUP_ORDER,
            "endpoint_status": st.models.endpoint_status(), "models": out, "tilvar": st.tilvar_manager.status()}


@router.post("/warmup")
async def warmup(request: Request):
    """Load a model into memory (keep_alive) without generating, e.g. when the user selects it."""
    st = request.app.state.tilvar
    body = await request.json()
    try:
        m = await st.models.resolve(body.get("model") or st.config.default_model)
    except BackendError as e:
        raise HTTPException(e.status, str(e))
    ep = st.config.endpoint(m.endpoint_id)
    is_tilvar_local = (ep is not None and ep.type == "tilvar_local") or m.endpoint_id == "tilvar-local"
    if is_tilvar_local:
        asyncio.create_task(st.models.warm_up(m))
        return {"ok": True}
    if ep is None or ep.type != "ollama" or not ep.warmup_on_select:
        return {"ok": False, "skipped": True}
    asyncio.create_task(st.models.warm_up(m, num_ctx=_norm_num_ctx(body.get("num_ctx"))))
    return {"ok": True}


# ---------- CaYaDev Tilvar otomatik indirme ve yönetim ----------

@router.get("/tilvar/status")
async def tilvar_status(request: Request):
    return request.app.state.tilvar.tilvar_manager.status()


@router.post("/tilvar/install")
async def tilvar_install(request: Request):
    st = request.app.state.tilvar
    try:
        body = await request.json()
    except Exception:
        body = {}
    force = bool(body.get("force")) if isinstance(body, dict) else False
    return st.tilvar_manager.start_install(force=force)


@router.post("/tilvar/cancel")
async def tilvar_cancel(request: Request):
    return request.app.state.tilvar.tilvar_manager.cancel()


@router.delete("/tilvar")
async def tilvar_remove(request: Request, remove_runtime: bool = False):
    st = request.app.state.tilvar
    if not remove_runtime:
        try:
            body = await request.json()
            if isinstance(body, dict) and body.get("remove_runtime"):
                remove_runtime = True
        except Exception:
            pass
    return await st.tilvar_manager.remove(remove_runtime_dir=remove_runtime)


@router.delete("/tilvar/runtime")
async def tilvar_remove_runtime(request: Request):
    st = request.app.state.tilvar
    return await st.tilvar_manager.remove_runtime_only()


@router.post("/tilvar/default")
async def tilvar_set_default(request: Request):
    st = request.app.state.tilvar
    if not st.tilvar_manager.is_installed():
        raise HTTPException(400, "Tilvar henüz kurulu değil.")
    cfg = st.config.model_copy(deep=True)
    cfg.default_model = "tilvar"
    st.store.save(cfg)
    return {"ok": True, "default_model": "tilvar"}


@router.get("/loaded")
async def loaded(request: Request):
    """Which models are resident in Ollama and with which context length (for the "Model ayarlari" hint)."""
    st = request.app.state.tilvar
    try:
        return {"models": await st.models.loaded()}
    except Exception:
        return {"models": []}



# ---------- uploaded image attachments (multipart; chat then references ids) ----------
_ATT_ID = re.compile(r"^[0-9a-f]{32}$")
_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"GIF87a", "image/gif", "gif"),
    (b"GIF89a", "image/gif", "gif"),
)


def _sniff_image(raw: bytes) -> tuple[str, str] | None:
    for magic, mime, ext in _MAGIC:
        if raw.startswith(magic):
            return mime, ext
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


def _att_dir(st) -> Path:
    d = st.config.data_path() / "attachments"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _att_path(st, aid: str) -> Path | None:
    if not _ATT_ID.match(aid or ""):
        return None
    for p in _att_dir(st).glob(aid + ".*"):
        if p.suffix != ".json":
            return p
    return None


def _images_from_ids(st, ids: Any) -> list[dict]:
    if not ids:
        return []
    if not isinstance(ids, list) or len(ids) > MAX_ATTACHMENTS:
        raise AttachmentError(f"En fazla {MAX_ATTACHMENTS} resim eklenebilir.")
    out = []
    for aid in ids:
        p = _att_path(st, str(aid))
        if p is None:
            raise AttachmentError("Ek bulunamadı; resmi yeniden ekleyin.")
        raw = p.read_bytes()
        sniff = _sniff_image(raw)
        mime = sniff[0] if sniff else "image/png"
        name = p.name
        meta = p.with_suffix(".json")
        if meta.exists():
            try:
                name = json.loads(meta.read_text(encoding="utf-8")).get("name") or name
            except Exception:
                pass
        out.append({"name": name, "data_url": f"data:{mime};base64," + base64.b64encode(raw).decode("ascii"),
                    "id": str(aid), "size": len(raw), "mime": mime})
    return out


@router.post("/attachments")
async def upload_attachment(request: Request, file: UploadFile = File(...)):
    """Store one image in data/attachments and return its id. The chat request then sends only ids."""
    st = request.app.state.tilvar
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Resim çok büyük (en fazla 10 MB).")
    sniff = _sniff_image(raw)
    if sniff is None:
        raise HTTPException(415, "Desteklenmeyen resim türü. PNG, JPEG, WEBP veya GIF kullanın.")
    mime, ext = sniff
    aid = uuid.uuid4().hex
    d = _att_dir(st)
    name = (file.filename or "resim")[:120]
    (d / f"{aid}.{ext}").write_bytes(raw)
    (d / f"{aid}.json").write_text(json.dumps({"name": name, "mime": mime, "size": len(raw)}, ensure_ascii=False), encoding="utf-8")
    return {"id": aid, "name": name, "size": len(raw), "mime": mime, "url": f"/ui/api/attachments/{aid}"}


@router.get("/attachments/{aid}")
async def get_attachment(aid: str, request: Request):
    p = _att_path(request.app.state.tilvar, aid)
    if p is None:
        raise HTTPException(404, "Ek bulunamadı.")
    sniff = _sniff_image(p.read_bytes()[:16])
    return FileResponse(p, media_type=sniff[0] if sniff else "application/octet-stream", headers={"Cache-Control": "private, max-age=86400"})


@router.delete("/attachments/{aid}")
async def delete_attachment(aid: str, request: Request):
    st = request.app.state.tilvar
    p = _att_path(st, aid)
    if p is not None:
        p.unlink(missing_ok=True)
        p.with_suffix(".json").unlink(missing_ok=True)
    return {"ok": True}


# ---------- conversations ----------
VALID_THINK = {"", "off", "on", "low", "medium", "high"}


def _norm_think_setting(v: Any) -> str | None:
    """Stored per conversation: "" (model default) | off | on | low | medium | high."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "on" if v else "off"
    v = str(v).strip().lower()
    return v if v in VALID_THINK else None


def _norm_num_ctx(v: Any) -> int | None:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return max(512, min(n, 4_194_304)) if n > 0 else None


def _conv_out(c: dict, cfg) -> dict:
    """Existing rows (created before per-conversation settings) fall back to the default model / defaults."""
    return {**c, "project_dir": c.get("project_dir") or None, "model": c.get("model") or cfg.default_model, "think": c.get("think") or None, "num_ctx": c.get("num_ctx") or None}


@router.get("/conversations")
async def conversations(request: Request):
    st = request.app.state.tilvar
    return [_conv_out(c, st.config) for c in st.db.list_conversations()]


@router.get("/conversations/{cid}")
async def conversation(cid: str, request: Request, limit: int = 0):
    db = request.app.state.tilvar.db
    conv = db.get_conversation(cid)
    if not conv:
        raise HTTPException(404, "Konuşma bulunamadı.")
    msgs = db.get_messages(cid)
    more = 0
    if limit and len(msgs) > limit:
        i = len(msgs) - limit
        while i > 0 and msgs[i]["role"] != "user":  # never start inside an assistant/tool sequence
            i -= 1
        more, msgs = i, msgs[i:]
    return {"conversation": _conv_out(conv, request.app.state.tilvar.config), "messages": msgs, "has_more": more > 0, "older": more}


@router.patch("/conversations/{cid}")
async def rename(cid: str, request: Request):
    body = await request.json()
    db = request.app.state.tilvar.db
    if not db.get_conversation(cid):
        raise HTTPException(404, "Konuşma bulunamadı.")
    if "title" in body:
        db.rename_conversation(cid, str(body.get("title", ""))[:200] or "Adsız")
    fields: dict[str, Any] = {}
    if body.get("model"):
        fields["model"] = str(body["model"])
    if "think" in body:
        fields["think"] = _norm_think_setting(body["think"]) or ""
    if "num_ctx" in body:
        fields["num_ctx"] = _norm_num_ctx(body["num_ctx"])
    if "auto_commands" in body:
        v = body["auto_commands"]
        fields["auto_commands"] = None if v is None else (1 if v else 0)
    db.update_conversation(cid, **fields)
    return {"ok": True, "conversation": _conv_out(db.get_conversation(cid), request.app.state.tilvar.config)}


@router.delete("/conversations/{cid}")
async def delete_conv(cid: str, request: Request):
    request.app.state.tilvar.db.delete_conversation(cid)
    return {"ok": True}



def _img_ref(a: dict) -> dict:
    """History image: inline data_url (old rows) or a stored attachment loaded from data/attachments."""
    if a.get("data_url"):
        return {"name": a["name"], "data_url": a["data_url"]}
    return {"name": a.get("name") or "resim", "data_url": a.get("_data_url") or "", "id": a.get("id")}

def _hydrate_attachments(st, rows: list[dict]) -> None:
    """Stored attachments keep only an id; load the bytes from data/attachments and build the data URL for the model."""
    for r in rows:
        for a in ((r.get("meta") or {}).get("attachments") or []):
            if a.get("kind") == "image" and not a.get("data_url") and a.get("id"):
                p = _att_path(st, str(a["id"]))
                if p is not None:
                    raw = p.read_bytes()
                    sniff = _sniff_image(raw)
                    a["_data_url"] = f"data:{sniff[0] if sniff else 'image/png'};base64," + base64.b64encode(raw).decode("ascii")


def _history_for_model(rows: list[dict], vision: bool = False, after_id: int = 0) -> list[dict]:
    out = []
    for r in rows:
        if r["id"] <= after_id:
            continue  # already folded into the persisted conversation summary
        m: dict[str, Any] = {"role": r["role"], "content": r["content"]}
        fb = (r.get("meta") or {}).get("from_name") if r["role"] == "user" else None
        # sender of inter-bot messages goes to the system prompt (bots.build_request), never into the content
        # (small models copied a "[X botundan mesaj]" header verbatim into web_search queries)
        att = ((r.get("meta") or {}).get("attachments") or []) if r["role"] == "user" else []
        if att:
            files = [a for a in att if a.get("kind") == "file"]
            imgs = [_img_ref(a) for a in att if a.get("kind") == "image"]
            m["content"] = build_user_content(r["content"] or "", files, imgs, with_images=vision)
        if r["tool_calls"]:
            m["tool_calls"] = r["tool_calls"]
        if r["role"] == "tool":
            m["tool_call_id"] = r["tool_call_id"]
            m["name"] = r["name"]
        out.append(m)
    return out


async def _cancel_conv_runs(st, cid: str, wait: float = 5.0) -> int:
    """Stop the active run(s) of a conversation and wait until they have written their last message."""
    rc = getattr(st, "run_cid", {})
    ids = [r for r, c in rc.items() if c == cid]
    for r in ids:
        ev = st.runs.get(r)
        if ev:
            ev.set()
    t0 = time.monotonic()
    while any(r in rc for r in ids) and time.monotonic() - t0 < wait:
        await asyncio.sleep(0.05)
    return len(ids)


async def _prepare_rewind(st, cid: str, body: dict) -> tuple[str, list, list]:
    """Edit (edit_of=user msg id, new text) or regenerate (regenerate_of=assistant msg id): cancel the active run,
    delete the user message and everything after it, and return (text, files, images) to send again."""
    rows = st.db.get_messages(cid)
    if body.get("regenerate_of") is not None:
        tid = int(body["regenerate_of"])
        users = [r for r in rows if r["role"] == "user" and r["id"] < tid]
        if not users or not any(r["id"] == tid and r["role"] != "user" for r in rows):
            raise HTTPException(404, "Yeniden oluşturulacak yanıt bulunamadı.")
        u = users[-1]
        text = u["content"] or ""
    else:
        u = next((r for r in rows if r["id"] == int(body["edit_of"]) and r["role"] == "user"), None)
        if not u:
            raise HTTPException(404, "Düzenlenecek mesaj bulunamadı.")
        text = str(body.get("message") or "").strip() or (u["content"] or "")
    await _cancel_conv_runs(st, cid)
    att = ((u.get("meta") or {}).get("attachments") or [])
    files = [{"name": a["name"], "content": a.get("content") or ""} for a in att if a.get("kind") == "file"]
    images = _images_from_ids(st, [a["id"] for a in att if a.get("kind") == "image" and a.get("id")])
    images += [{"name": a["name"], "data_url": a["data_url"]} for a in att if a.get("kind") == "image" and a.get("data_url")]
    conv = st.db.get_conversation(cid) or {}
    first_user = next((r for r in rows if r["role"] == "user"), None)
    st.db.execute("DELETE FROM messages WHERE conversation_id=? AND id>=?", (cid, u["id"]))
    if int(conv.get("summary_upto") or 0) >= u["id"]:
        st.db.set_summary(cid, None, 0)
    if first_user and first_user["id"] == u["id"] and (conv.get("title") or "") == (u["content"] or "")[:60] and text[:60] != conv.get("title"):
        st.db.rename_conversation(cid, text[:60])  # auto-generated title follows the edited first message
    return text, files, images


@router.post("/chats/{cid}/messages/{mid}/edit")
async def edit_message(cid: str, mid: int, request: Request):
    body = await request.json()
    return await _chat(request, {**body, "conversation_id": cid, "edit_of": mid})


@router.post("/chats/{cid}/messages/{mid}/regenerate")
async def regenerate_message(cid: str, mid: int, request: Request):
    body = await request.json() if (await request.body()) else {}
    return await _chat(request, {**body, "conversation_id": cid, "regenerate_of": mid})


@router.post("/chat")
async def chat(request: Request):
    return await _chat(request, await request.json())


async def _chat(request: Request, body: dict):
    st = request.app.state.tilvar
    text = str(body.get("message") or "").strip()
    try:
        files, images = clean_files(body.get("files")), clean_images(body.get("images"))
        images = images + _images_from_ids(request.app.state.tilvar, body.get("attachment_ids"))
    except AttachmentError as e:
        raise HTTPException(400, str(e))
    if body.get("conversation_id") and (body.get("edit_of") is not None or body.get("regenerate_of") is not None):
        if not st.db.get_conversation(body["conversation_id"]):
            raise HTTPException(404, "Sohbet bulunamadı.")
        text, files, images = await _prepare_rewind(st, body["conversation_id"], body)
        body = {k: v for k, v in body.items() if k != "project_dir"}
    if not text and (files or images):
        text = "Ekli dosya ve resimleri incele."
    if not text:
        raise HTTPException(400, "Mesaj boş olamaz.")
    model = body.get("model") or st.config.default_model
    cid = body.get("conversation_id")
    if cid and not st.db.get_conversation(cid):
        cid = None
    _c0 = st.db.get_conversation(cid) if cid else None
    _bid = (_c0 or {}).get("bot_id") or (body.get("bot_id") if not cid else None)
    bot = st.bots.store.get(_bid) if _bid else None
    if bot:
        model = bot.get("model") or st.config.default_model
        cid = st.bots.store.timeline(bot)  # a bot is one person: one continuous timeline
        _c0 = st.db.get_conversation(cid)
    try:
        resolved = await st.models.resolve(model)
        vision = await st.models.supports_vision(resolved)
    except BackendError as e:
        raise HTTPException(e.status, str(e))
    blind_images = bool(images) and not vision
    conv = st.db.get_conversation(cid) if cid else None
    upto = int((conv or {}).get("summary_upto") or 0)
    rows_after = [r for r in (st.db.get_messages(cid) if cid else []) if r["id"] > upto]
    _hydrate_attachments(st, rows_after)
    history = _history_for_model(rows_after, vision)
    user_msg = {"role": "user", "content": build_user_content(text, files, [] if blind_images else images, with_images=True)}
    if blind_images:
        user_msg["content"] = (user_msg["content"] or "") + (f"\n\n[Sistem notu: Kullanıcı {len(images)} resim ekledi ama seçili model '{model}' görselleri göremiyor. "
                                                             "Resmin içeriğini tahmin etme; bunu açıkça söyle ve görsel destekli bir model seçmesini öner.]")
        user_msg["_images_omitted"] = True
    options: dict[str, Any] = {}
    think_setting = _norm_think_setting(body["think"]) if "think" in body else (conv or {}).get("think")
    num_ctx = _norm_num_ctx(body["num_ctx"]) if body.get("num_ctx") else (conv or {}).get("num_ctx")
    if think_setting not in (None, ""):
        options["think"] = {"on": True, "off": False}.get(think_setting, think_setting)
    if num_ctx:
        options["num_ctx"] = num_ctx
    # project folder: locked once the conversation has messages; a new chat may pass project_dir with its first message
    proj = (conv or {}).get("project_dir") or ""
    if cid and body.get("project_dir") and str(body.get("project_dir")) != ((_c0 or {}).get("project_dir") or ""):
        raise HTTPException(409, "Proje klasörü yalnızca sohbet başında seçilebilir; yeni sohbet açın.")
    if not cid and body.get("project_dir"):
        from .project_fs import SandboxError, validate_project_dir
        try:
            proj = str(validate_project_dir(str(body.get("project_dir"))))
        except SandboxError as e:
            raise HTTPException(400, str(e))
    if proj and not Path(proj).is_dir():
        proj = ""
    req = AgentRequest(messages=history + [user_msg], model=model, options=options or None,
                       summary=(conv or {}).get("summary") or "")
    try:
        await st.agent.check_request(req, LOCAL_PRINCIPAL)
    except BackendError as e:
        raise HTTPException(e.status, str(e))
    if not cid:
        cid = st.db.create_conversation(text[:60], model)
        if bot:
            st.db.execute("UPDATE conversations SET bot_id=? WHERE id=?", (bot["id"], cid))
        if proj:
            st.db.update_conversation(cid, project_dir=proj)
            st.db.touch_project_dir(proj)
    req.project_dir = proj
    req.project_cid = cid
    req.project_local = True
    rc = None
    if bot:
        from .bots import RunCtx
        rc = RunCtx(bot, cid, None, 0, text)
        req = st.bots.build_request(bot, req.messages, rc)
    st.db.update_conversation(cid, model=model, **({"think": think_setting or ""} if ("think" in body or conv is None) else {}),
                              **({"num_ctx": num_ctx} if ("num_ctx" in body or conv is None) else {}))
    attachments = ([{"kind": "file", "name": f["name"], "size": len(f["content"].encode("utf-8")), "content": f["content"]} for f in files]
                   + [({"kind": "image", "name": i["name"], "id": i["id"], "size": i.get("size"), "url": "/ui/api/attachments/" + i["id"]}
                       if i.get("id") else {"kind": "image", "name": i["name"], "data_url": i["data_url"]}) for i in images])
    st.db.add_message(cid, {"role": "user", "content": text}, meta={"attachments": attachments} if attachments else None)

    run_id = uuid.uuid4().hex

    async def stream():
        cancel = asyncio.Event()
        st.runs[run_id] = cancel
        if not hasattr(st, "run_cid"):
            st.run_cid = {}
        st.run_cid[run_id] = cid
        yield sse({"type": "conversation", "id": cid, "run_id": run_id})
        if blind_images:
            yield sse({"type": "notice", "text": f"Seçili model ({model}) görselleri göremiyor; eklenen resimler modele iletilmedi. Görsel destekli bir model seçin."})
        acc, thinking, last_stats, finished, saved_final = "", "", None, False, False
        partial: list[dict] = []  # produced messages so far (for Stop / disconnect)
        step_txt = ""
        pend_calls: list[dict] = []
        pend_think = ""
        think_ts: dict[int, list[float]] = {}  # step -> [first, last] timestamp of its thinking
        slot = None
        if rc is not None:
            from .bots import Slot
            slot = Slot(st.bots, bot["id"])
            rc.slot = slot
            st.bots.ui_runs[run_id] = cancel
            st.bots.ui_run_bot[run_id] = bot["id"]
            st.bots.log("user", bot["id"], text, {"from_user": True}, cid, None)
            await slot.acquire()
        gsem = None
        if slot is None:  # Sohbet answers share the global Ollama queue
            gsem = _global_sem(st)
            if gsem.locked():
                buf = st.run_bufs.get(run_id)
                if buf:
                    buf.status = "queued"
                yield sse({"type": "queued"})
            await gsem.acquire()
            if st.run_bufs.get(run_id):
                st.run_bufs[run_id].status = "running"
        gen = with_keepalive(st.agent.run(req, LOCAL_PRINCIPAL), st.config.agent.keepalive_seconds, cancel)
        try:
            async for kind, ev in gen:
                if kind == "cancelled":
                    yield sse({"type": "stopped"})
                    break
                if kind == "keepalive":
                    yield ": keepalive\n\n"  # SSE comment: keeps proxies/clients from dropping a long prefill
                    continue
                t = ev["type"]
                if rc is not None:
                    st.bots.on_event(rc, ev)
                    if t == "final":
                        st.bots.log("result", bot["id"], ev.get("content") or "", {"from_user": True}, cid, rc.root_id)
                if t == "delta":
                    acc += ev["text"]
                    step_txt += ev["text"]
                elif t == "reset":
                    acc, thinking = "", ""
                    step_txt = ""
                elif t == "thinking":
                    thinking += ev["text"]
                    pend_think += ev["text"]
                    now = time.monotonic()
                    think_ts.setdefault(int(ev.get("step") or 0), [now, now])[1] = now
                elif t == "stats":
                    last_stats = ev
                elif t == "summary":
                    # map "covered" (non-system messages of the history that were folded) to message ids
                    covered = int(ev.get("covered") or 0)
                    if 0 < covered <= len(rows_after):
                        upto_id = rows_after[covered - 1]["id"]
                        st.db.set_summary(cid, ev["text"], upto_id)
                        ev = {**ev, "upto": upto_id}
                if t == "tool_call":
                    pend_calls.append({"id": ev["id"], "type": "function", "function": {"name": ev["name"], "arguments": ev.get("arguments") or ""}})
                elif t == "tool_result":
                    if pend_calls:
                        am: dict[str, Any] = {"role": "assistant", "content": step_txt.strip() or None, "tool_calls": pend_calls}
                        if pend_think.strip():
                            am["_thinking"] = pend_think
                        partial.append(am)
                        pend_calls, step_txt, pend_think = [], "", ""
                    tm: dict[str, Any] = {"role": "tool", "tool_call_id": ev.get("id"), "name": ev.get("name"), "content": ev.get("content")}
                    if ev.get("thumb"):
                        tm["_thumb"] = ev["thumb"]
                    if ev.get("saved_path"):
                        tm["_saved_path"] = ev["saved_path"]
                    if ev.get("file_change"):
                        tm["_file_change"] = ev["file_change"]
                    partial.append(tm)
                if t == "final":
                    finished = True
                    new = ev["new_messages"]
                    for i, m in enumerate(new):
                        last = i == len(new) - 1
                        m = dict(m)
                        meta: dict[str, Any] = {}
                        fc = m.pop("_file_change", None)
                        _th = m.pop("_thumb", None)
                        if _th:
                            meta["thumb"] = _th
                        _sp = m.pop("_saved_path", None)
                        if _sp:
                            meta["saved_path"] = _sp
                        th = m.pop("_thinking", None)  # reasoning text lives in meta only; it is never sent back to the model
                        if fc:
                            meta["file_change"] = fc
                        if m["role"] == "assistant" and th:
                            meta["thinking"] = th
                            ts = think_ts.get(i)
                            if ts:
                                meta["think_s"] = round(ts[1] - ts[0], 1)
                        if last:
                            meta["model"] = ev["model"]
                            if last_stats and last_stats.get("tok_s"):
                                meta["tok_s"] = last_stats["tok_s"]
                            if ev.get("context"):
                                meta["context"] = ev["context"]
                            if ev.get("metrics"):
                                meta["metrics"] = ev["metrics"]
                            if ev.get("finish_reason") == "length":
                                meta["finish_reason"] = "length"
                            if ev.get("stop_reason"):
                                meta["stop_reason"] = ev["stop_reason"]
                        st.db.add_message(cid, m, sources=ev["sources"] if last else None, meta=meta or None)
                    saved_final = True
                    yield sse({k: v for k, v in ev.items() if k != "new_messages"})
                else:
                    yield sse(ev)
        except BackendError as e:
            log.error("Model hatası (UI): %s", e)
            finished = True
            st.db.add_message(cid, {"role": "assistant", "content": f"Hata: {e}"}, meta={"error": True})
            yield sse({"type": "error", "message": str(e)})
        except Exception:
            log.exception("UI sohbet hatası")
            finished = True
            if not saved_final and acc.strip():
                # never lose a streamed answer: keep the text and attach an error note
                try:
                    st.db.add_message(cid, {"role": "assistant", "content": acc}, meta={"error": True})
                    saved_final = True
                except Exception:  # noqa: BLE001
                    log.exception("kısmi yanıt kaydedilemedi")
            yield sse({"type": "error", "message": "Sunucu hatası oluştu." + (" Yanıt metni kaydedildi." if saved_final and acc.strip() else "")})
        finally:
            st.runs.pop(run_id, None)
            if gsem is not None:
                gsem.release()
            if slot is not None:
                slot.release()
                st.bots.ui_runs.pop(run_id, None)
                st.bots.ui_run_bot.pop(run_id, None)
                if finished:
                    try:
                        st.bots.after_run(bot, acc, cid, rc)
                    except Exception:  # noqa: BLE001
                        log.exception("bot after_run")
            await gen.aclose()  # closes the agent run -> closes the HTTP stream to Ollama (generation stops)
            if not finished and (acc.strip() or thinking.strip()):
                # Stop button / client disconnect: keep what was generated so far (answer and reasoning)
                if pend_calls:
                    am = {"role": "assistant", "content": step_txt.strip() or None, "tool_calls": pend_calls}
                    partial.append(am)
                    step_txt = ""
                if step_txt.strip() or not partial or partial[-1].get("role") != "assistant" or True:
                    partial.append({"role": "assistant", "content": step_txt})
                for m in partial:
                    m = dict(m)
                    meta = {}
                    th = m.pop("_thinking", None)
                    if th:
                        meta["thinking"] = th
                    for k, mk in (("_thumb", "thumb"), ("_saved_path", "saved_path"), ("_file_change", "file_change")):
                        v = m.pop(k, None)
                        if v:
                            meta[mk] = v
                    if m.get("role") == "assistant" and m == partial[-1]:
                        meta["stopped"] = True
                        if thinking.strip() and not meta.get("thinking"):
                            meta["thinking"] = thinking
                    st.db.add_message(cid, m, meta=meta or None)
                # mark the last assistant message as stopped
                try:
                    rows_ = st.db.get_messages(cid)
                    last_a = [r for r in rows_ if r["role"] == "assistant"]
                    if last_a:
                        mt = dict(last_a[-1].get("meta") or {})
                        mt["stopped"] = True
                        if thinking.strip() and not mt.get("thinking") and not any((r.get("meta") or {}).get("thinking") for r in last_a[-len(partial):]):
                            mt["thinking"] = thinking
                        st.db.execute("UPDATE messages SET meta=? WHERE id=?", (json.dumps(mt, ensure_ascii=False), last_a[-1]["id"]))
                except Exception:  # noqa: BLE001
                    log.exception("durduruldu işareti yazılamadı")
                log.info("Üretim kullanıcı tarafından durduruldu (cid=%s, %d karakter)", cid, len(acc))
            getattr(st, "run_cid", {}).pop(run_id, None)

    buf = RunBuf(run_id, cid, bool(bot))
    st.run_bufs[run_id] = buf
    st.db.execute("INSERT OR REPLACE INTO runs_active (run_id, cid, started) VALUES (?,?,?)", (run_id, cid, time.time()))

    async def pump():
        try:
            async for chunk in stream():
                if not chunk.startswith(":"):
                    await buf.push(chunk)
        except Exception:  # noqa: BLE001
            log.exception("run pump")
        finally:
            st.db.execute("DELETE FROM runs_active WHERE run_id=?", (run_id,))
            await buf.finish()
            asyncio.get_running_loop().call_later(600, lambda: st.run_bufs.pop(run_id, None))
    buf.task = asyncio.create_task(pump())  # the answer keeps running even if the browser goes away
    return StreamingResponse(buf.follow(0), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


class RunBuf:
    """Buffered SSE events of one UI answer; any number of clients can follow it from any index."""

    def __init__(self, run_id: str, cid: str, is_bot: bool):
        self.run_id, self.cid, self.is_bot = run_id, cid, is_bot
        self.chunks: list[str] = []
        self.done = False
        self.status = "running"
        self.started = time.time()
        self.cond = asyncio.Condition()
        self.task = None

    async def push(self, chunk: str):
        async with self.cond:
            self.chunks.append(chunk)
            self.cond.notify_all()

    async def finish(self):
        async with self.cond:
            self.done = True
            self.status = "done"
            self.cond.notify_all()

    async def follow(self, after: int = 0):
        i = max(0, after)
        while True:
            while i < len(self.chunks):
                yield self.chunks[i]
                i += 1
            if self.done:
                return
            async with self.cond:
                if i >= len(self.chunks) and not self.done:
                    try:
                        await asyncio.wait_for(self.cond.wait(), 10)
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"


def _global_sem(st) -> asyncio.Semaphore:
    n = max(1, int(getattr(getattr(st.config, "ollama", None), "max_parallel", 1) or 1))
    s = getattr(st, "_gsem", None)
    if s is None or getattr(st, "_gsem_n", 0) != n:
        s = asyncio.Semaphore(n)
        st._gsem, st._gsem_n = s, n
    return s


def mark_interrupted_runs(db) -> int:
    """Answers that were running when the server stopped: close them with a visible note."""
    db.execute("CREATE TABLE IF NOT EXISTS runs_active (run_id TEXT PRIMARY KEY, cid TEXT, started REAL)")
    rows = db.query("SELECT run_id, cid FROM runs_active")
    for r in rows:
        if db.get_conversation(r["cid"]):
            db.add_message(r["cid"], {"role": "assistant", "content": "Yanıt, sunucu yeniden başlatıldığı için yarıda kaldı. Yeniden oluşturabilirsiniz."},
                           meta={"interrupted": True})
    db.execute("DELETE FROM runs_active")
    return len(rows)


@router.get("/runs")
async def list_runs(request: Request):
    st = request.app.state.tilvar
    from .commands import HUB
    _waiting = {x["conversation_id"] for x in HUB.list()}
    return {"approvals": sorted(_waiting), "runs": [{"awaiting_approval": b.cid in _waiting, "run_id": b.run_id, "conversation_id": b.cid, "status": b.status, "bot": b.is_bot, "events": len(b.chunks),
                      "started": b.started} for b in st.run_bufs.values() if not b.done]}


@router.get("/runs/{run_id}/events")
async def run_events(run_id: str, request: Request, after: int = 0):
    buf = request.app.state.tilvar.run_bufs.get(run_id)
    if not buf:
        raise HTTPException(404, "Çalışma bulunamadı (bitmiş olabilir).")
    return StreamingResponse(buf.follow(after), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# ---------- project folder (per conversation, optional) ----------
from .project_fs import SandboxError, browse as _fs_browse, restore_backup, validate_project_dir


def _project_view(st, conv: dict) -> dict:
    locked = st.db.conversation_has_messages(conv["id"])
    pd = conv.get("project_dir") or None
    return {"conversation_id": conv["id"], "project_dir": pd, "name": Path(pd).name if pd else None,
            "locked": locked, "exists": bool(pd and Path(pd).is_dir())}


@router.get("/project/browse")
async def project_browse(request: Request, path: str = ""):
    try:
        return _fs_browse(path)
    except SandboxError as e:
        raise HTTPException(400, str(e))


@router.get("/project/native-dialog")
async def native_dialog_info(request: Request):
    from . import native_dialog
    return {"available": native_dialog.available()}


@router.post("/project/native-dialog")
async def native_dialog_pick(request: Request):
    from . import native_dialog
    if not native_dialog.available():
        raise HTTPException(404, "Windows klasör penceresi bu sistemde kullanılamıyor.")
    body = await request.json()
    try:
        path = await native_dialog.pick_folder(str(body.get("initial") or ""))
    except native_dialog.DialogBusy as e:
        raise HTTPException(409, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Windows klasör penceresi açılamadı: {e}")
    return {"path": path}


@router.get("/project/recent")
async def project_recent(request: Request):
    st = request.app.state.tilvar
    return [{"path": r["path"], "name": Path(r["path"]).name or r["path"], "exists": Path(r["path"]).is_dir()}
            for r in st.db.recent_project_dirs()]


@router.post("/conversations")
async def create_conv(request: Request):
    """Create an empty conversation so a project folder can be chosen before the first message."""
    st = request.app.state.tilvar
    body = await request.json()
    cid = st.db.create_conversation("Yeni sohbet", body.get("model") or st.config.default_model)
    return {"id": cid, "conversation": _conv_out(st.db.get_conversation(cid), st.config)}


@router.get("/conversations/{cid}/project")
async def get_project(cid: str, request: Request):
    st = request.app.state.tilvar
    conv = st.db.get_conversation(cid)
    if not conv:
        raise HTTPException(404, "Konuşma bulunamadı.")
    return _project_view(st, conv)


@router.put("/conversations/{cid}/project")
async def set_project(cid: str, request: Request):
    st = request.app.state.tilvar
    conv = st.db.get_conversation(cid)
    if not conv:
        raise HTTPException(404, "Konuşma bulunamadı.")
    if st.db.conversation_has_messages(cid):
        raise HTTPException(409, "Proje klasörü ilk mesajdan sonra değiştirilemez.")
    body = await request.json()
    raw = body.get("path")
    if raw in (None, ""):
        st.db.update_conversation(cid, project_dir=None)
    else:
        try:
            real = validate_project_dir(str(raw))
        except SandboxError as e:
            raise HTTPException(400, str(e))
        st.db.update_conversation(cid, project_dir=str(real))
        st.db.touch_project_dir(str(real))
    return _project_view(st, st.db.get_conversation(cid))


@router.post("/conversations/{cid}/file-undo")
async def file_undo(cid: str, request: Request):
    st = request.app.state.tilvar
    conv = st.db.get_conversation(cid)
    if not conv:
        raise HTTPException(404, "Konuşma bulunamadı.")
    if not conv.get("project_dir") and not conv.get("bot_id"):
        raise HTTPException(400, "Bu sohbetin proje klasörü yok.")
    body = await request.json()
    backup = str(body.get("backup") or "")
    if not backup.startswith(cid + "/"):
        raise HTTPException(400, "Yedek bu sohbete ait değil.")
    known = any(((m.get("meta") or {}).get("file_change") or {}).get("backup") == backup for m in st.db.get_messages(cid))
    if not known:
        raise HTTPException(404, "Bu değişiklik bu sohbette bulunamadı.")
    try:
        root_dir = conv.get("project_dir")
        if conv.get("bot_id"):
            import os
            meta_p = st.config.data_path() / "file-backups" / backup / "meta.json"
            mroot = json.loads(meta_p.read_text(encoding="utf-8")).get("root", "") if meta_p.is_file() else ""
            ok = [w["path"] for w in st.bots.store.workspaces(conv["bot_id"]) if w["mode"] == "rw"
                  and os.path.normcase(os.path.realpath(w["path"])) == os.path.normcase(os.path.realpath(mroot or "-"))]
            if not ok:
                raise HTTPException(400, "Yedek bu botun yazılabilir çalışma alanlarına ait değil.")
            root_dir = ok[0]
        msg = restore_backup(st.config.data_path() / "file-backups", backup, root_dir)
    except SandboxError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "message": msg}


# ---------- settings ----------
@router.post("/chat/{run_id}/cancel")
async def cancel_chat(run_id: str, request: Request):
    """Stop button: end the running generation now (closes the upstream Ollama request, cancels a running tool)."""
    ev = request.app.state.tilvar.runs.get(run_id)
    if ev is None:
        return {"ok": False}
    ev.set()
    return {"ok": True}


@router.get("/settings")
async def get_settings(request: Request):
    st = request.app.state.tilvar
    cfg = st.config
    data = cfg.model_dump(mode="json")
    for e in data["endpoints"]:
        e["api_key"] = _mask(e["api_key"])
    for m in data["mcp_servers"]:
        m["env"] = {k: _mask(v) for k, v in m["env"].items()}
        m["headers"] = {k: _mask(v) for k, v in m["headers"].items()}
    tools = []
    for name, t in st.tools.all().items():
        schema = list(getattr(t, "options_schema", []) or [])
        opts = dict(cfg.tool_settings(name).options)
        for f in schema:
            if f["type"] == "secret":
                opts[f["name"]] = _mask(str(opts.get(f["name"], "") or ""))
        tools.append({"name": name, "description": t.description, "sensitive": t.sensitive, "source": t.source,
                      "enabled": st.tools.is_enabled(t, cfg), "options_schema": schema,
                      "options": {f["name"]: opts.get(f["name"], f.get("default", "")) for f in schema}})
    for name, ts in data.get("tools", {}).items():  # never leak secrets in the raw config dump
        for k, v in list(ts.get("options", {}).items()):
            if isinstance(v, str) and v and ("key" in k.lower() or "token" in k.lower()):
                ts["options"][k] = _mask(v)
    return {"config": data, "tools": tools, "adapters": list_adapters(), "mcp_status": st.mcp.status()}


@router.put("/settings/models")
async def put_models(request: Request):
    st = request.app.state.tilvar
    body = await request.json()
    old = {e.id: e for e in st.config.endpoints}
    try:
        endpoints = []
        for e in body.get("endpoints", []):
            ep = EndpointConfig.model_validate(e)
            ep.api_key = _unmask(ep.api_key, old[ep.id].api_key if ep.id in old else "")
            endpoints.append(ep)
        models = [ModelConfig.model_validate(m) for m in body.get("models", [])]
    except Exception as e:
        raise HTTPException(400, f"Geçersiz model ayarı: {e}")
    if len({e.id for e in endpoints}) != len(endpoints) or len({m.id for m in models}) != len(models):
        raise HTTPException(400, "Uç nokta ve model kimlikleri benzersiz olmalı.")
    for m in models:
        if m.endpoint not in {e.id for e in endpoints}:
            raise HTTPException(400, f"'{m.id}' modeli bilinmeyen uç noktaya bağlı: {m.endpoint}")
    cfg = st.config.model_copy(deep=True)
    cfg.endpoints, cfg.models = endpoints, models
    if "default_model" in body:
        cfg.default_model = body["default_model"]
    st.store.save(cfg)
    return {"ok": True}


@router.put("/settings/tools")
async def put_tools(request: Request):
    st = request.app.state.tilvar
    body = await request.json()  # {"web_search": true, ...}
    cfg = st.config.model_copy(deep=True)
    for name, enabled in body.items():
        if name in st.tools.builtin:
            ts = cfg.tools.get(name) or ToolSettings()
            ts.enabled = bool(enabled)
            cfg.tools[name] = ts
    st.store.save(cfg)
    return {"ok": True}


@router.put("/settings/app")
async def put_app(request: Request):
    st = request.app.state.tilvar
    body = await request.json()
    cfg = st.config.model_copy(deep=True)
    name = str(body.get("name", cfg.app.name)).strip()[:60]
    if not name:
        raise HTTPException(400, "Uygulama adı boş olamaz.")
    cfg.app.name = name
    cfg.app.tagline = str(body.get("tagline", cfg.app.tagline)).strip()[:160]
    st.store.save(cfg)
    return {"ok": True}


@router.put("/settings/tool-options/{name}")
async def put_tool_options(name: str, request: Request):
    st = request.app.state.tilvar
    tool = st.tools.builtin.get(name)
    if tool is None:
        raise HTTPException(404, "Araç bulunamadı.")
    body = await request.json()
    cfg = st.config.model_copy(deep=True)
    ts = cfg.tools.get(name) or ToolSettings()
    for f in tool.options_schema:
        if f["name"] in body:
            v = str(body[f["name"]] if body[f["name"]] is not None else "").strip()
            if f["type"] == "secret":
                v = _unmask(v, str(ts.options.get(f["name"], "") or ""))
            if v:
                ts.options[f["name"]] = v
            else:
                ts.options.pop(f["name"], None)
    cfg.tools[name] = ts
    st.store.save(cfg)
    return {"ok": True}


@router.put("/settings/agent")
async def put_agent(request: Request):
    st = request.app.state.tilvar
    body = await request.json()
    if "download_max_mb" in body:
        try:
            body["download_max_bytes"] = max(0, int(float(body.pop("download_max_mb")))) * 1024 * 1024
        except (TypeError, ValueError):
            body.pop("download_max_mb", None)
    for k in ("auto_run_commands", "summarize", "chitchat_no_tools"):
        if isinstance(body.get(k), str):
            body[k] = body[k].lower() == "true"
    cfg = st.config.model_copy(deep=True)
    try:
        cfg.agent = cfg.agent.model_validate({**cfg.agent.model_dump(), **body})
    except Exception as e:
        raise HTTPException(400, f"Geçersiz ajan ayarı: {e}")
    st.store.save(cfg)
    return {"ok": True}


@router.put("/settings/mcp")
async def put_mcp(request: Request):
    st = request.app.state.tilvar
    body = await request.json()
    old = {m.name: m for m in st.config.mcp_servers}
    try:
        servers = []
        for raw in body.get("mcp_servers", []):
            m = McpServerConfig.model_validate(raw)
            o = old.get(m.name)
            m.env = {k: _unmask(v, o.env.get(k, "") if o else "") for k, v in m.env.items()}
            m.headers = {k: _unmask(v, o.headers.get(k, "") if o else "") for k, v in m.headers.items()}
            servers.append(m)
    except Exception as e:
        raise HTTPException(400, f"Geçersiz MCP ayarı: {e}")
    cfg = st.config.model_copy(deep=True)
    cfg.mcp_servers = servers
    st.store.save(cfg)
    await st.mcp.reload(servers, wait=False)
    return {"ok": True, "mcp_status": st.mcp.status()}


# ---------- MCP presets ----------
def _preset_view(st, p) -> dict:
    rts = detect_runtimes()
    cfg = next((m for m in st.config.mcp_servers if m.preset == p.id or m.name == p.id), None)
    status = st.mcp.status().get(p.id, {}).get("status", "")
    return {"id": p.id, "title": p.title, "description": p.description, "icon": p.icon, "runtime": p.runtime, "sensitive": p.sensitive,
            "note": p.note, "auto_enable": p.auto_enable, "category": p.category, "local": p.local, "runtime_available": rts[p.runtime]["available"], "runtime_hint": rts[p.runtime]["hint"],
            "added": cfg is not None, "enabled": bool(cfg and cfg.enabled), "status": status,
            "fields": [{"name": f.name, "label": f.label, "secret": f.secret, "required": f.required, "default": f.default,
                        "placeholder": f.placeholder} for f in p.fields]}


@router.get("/mcp/presets")
async def mcp_presets(request: Request):
    st = request.app.state.tilvar
    return {"runtimes": detect_runtimes(), "categories": CATEGORIES, "presets": [_preset_view(st, p) for p in PRESETS]}


@router.get("/mcp/status")
async def mcp_status(request: Request):
    return request.app.state.tilvar.mcp.status()


@router.post("/mcp/presets/{preset_id}")
async def add_mcp_preset(preset_id: str, request: Request):
    st = request.app.state.tilvar
    p = BY_ID.get(preset_id)
    if p is None:
        raise HTTPException(404, "Hazır sunucu bulunamadı.")
    rt = detect_runtimes()[p.runtime]
    if not rt["available"]:
        raise HTTPException(400, rt["hint"])
    body = await request.json()
    try:
        server = preset_to_server(p, body.get("fields") or {})
    except ValueError as e:
        raise HTTPException(400, str(e))
    cfg = st.config.model_copy(deep=True)
    cfg.mcp_servers = [m for m in cfg.mcp_servers if m.name != server.name] + [server]
    st.store.save(cfg)
    await st.mcp.reload(cfg.mcp_servers, wait=False)
    return {"ok": True}


@router.delete("/mcp/presets/{preset_id}")
async def remove_mcp_preset(preset_id: str, request: Request):
    """"Kaldır" in the connect screen: removes the server from the config and disconnects it."""
    st = request.app.state.tilvar
    if preset_id not in BY_ID:
        raise HTTPException(404, "Hazır sunucu bulunamadı.")
    cfg = st.config.model_copy(deep=True)
    cfg.mcp_servers = [m for m in cfg.mcp_servers if not (m.preset == preset_id or m.name == preset_id)]
    st.store.save(cfg)
    await st.mcp.reload(cfg.mcp_servers, wait=False)
    return {"ok": True}


# ---------- API keys ----------
@router.get("/keys")
async def keys(request: Request):
    return request.app.state.tilvar.keys.list()


@router.post("/keys")
async def create_key(request: Request):
    st = request.app.state.tilvar
    body = await request.json()
    name = str(body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "Anahtar adı gerekli.")
    allowed = body.get("allowed_tools") or ["*"]
    rate = int(body.get("rate_limit") or st.config.security.default_rate_limit_per_minute)
    info, key = st.keys.create(name, list(allowed), rate)
    log.info("API anahtarı oluşturuldu: %s (%s)", name, info["id"])
    return {"key": key, "info": info, "notice": "Bu anahtar sadece bir kez gösterilir. Güvenli bir yere kaydedin."}


@router.patch("/keys/{kid}")
async def update_key(kid: str, request: Request):
    body = await request.json()
    request.app.state.tilvar.keys.update(kid, body.get("allowed_tools"), body.get("rate_limit"), body.get("name"))
    return {"ok": True}


@router.delete("/keys/{kid}")
async def delete_key(kid: str, request: Request):
    if not request.app.state.tilvar.keys.delete(kid):
        raise HTTPException(404, "Anahtar bulunamadı.")
    log.info("API anahtarı silindi: %s", kid)
    return {"ok": True}


# ---------------- run_command approvals ----------------
@router.get("/approvals")
async def list_approvals(request: Request):
    from .commands import HUB
    return {"approvals": HUB.list()}


@router.post("/approvals/{aid}")
async def decide_approval(aid: str, request: Request):
    from .commands import HUB
    body = await request.json()
    ok = HUB.resolve(aid, bool(body.get("approve")))
    if not ok:
        raise HTTPException(404, "Onay isteği bulunamadı veya süresi geçti.")
    return {"ok": True}
