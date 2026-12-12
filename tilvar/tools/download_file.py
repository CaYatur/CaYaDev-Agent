"""download_file: save a web image or safe document into the chat's project folder.
Project tool: attached per request only when a project folder is selected."""
from __future__ import annotations

import asyncio
import base64
import io
import json
import os
from pathlib import Path
from typing import Any
import re
from urllib.parse import urlsplit, unquote

from .base import Tool, ToolContext, ToolResult
from .url_reader import safe_fetch

# Any file type may be downloaded (user decision). Only SSRF guard, path rules/denylist and size cap apply.
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico"}
DEFAULT_MAX = 100 * 1024 * 1024
EXEC_EXTS = {".exe", ".msi", ".bat", ".cmd", ".ps1", ".psm1", ".sh", ".bash", ".dll", ".scr", ".js", ".mjs",
            ".vbs", ".vbe", ".com", ".jar", ".hta", ".wsf", ".lnk", ".reg", ".sys", ".cpl", ".apk", ".app",
            ".py", ".pyw", ".php", ".pl", ".rb", ".msc", ".inf", ".jse", ".ws", ".pif", ".msix", ".appx"}
CT_EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif",
          "image/svg+xml": ".svg", "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico", "application/pdf": ".pdf",
          "application/zip": ".zip", "application/x-zip-compressed": ".zip", "application/gzip": ".gz",
          "application/x-7z-compressed": ".7z", "application/vnd.rar": ".rar", "application/x-rar-compressed": ".rar",
          "text/html": ".html", "application/json": ".json", "text/markdown": ".md", "text/csv": ".csv",
          "audio/mpeg": ".mp3", "audio/wav": ".wav", "audio/ogg": ".ogg", "video/mp4": ".mp4", "video/webm": ".webm",
          "application/x-msdownload": ".exe", "application/wasm": ".wasm"}
KIND_EXT = {"png": ".png", "jpg": ".jpg", "gif": ".gif", "webp": ".webp", "ico": ".ico", "pdf": ".pdf",
            "svg": ".svg", "zip": ".zip", "gz": ".gz", "7z": ".7z", "rar": ".rar", "exe": ".exe",
            "mp3": ".mp3", "ogg": ".ogg", "wav": ".wav", "mp4": ".mp4", "webm": ".webm"}
EXT_EQUIV = {".jpeg": "jpg", ".jpe": "jpg", ".htm": "html", ".tiff": "tif", ".yml": "yaml"}


def _kind(raw: bytes) -> str | None:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw[:3] == b"\xff\xd8\xff":
        return "jpg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        return "wav"
    if raw[:4] == b"\x00\x00\x01\x00":
        return "ico"
    if raw[:5] == b"%PDF-":
        return "pdf"
    if raw[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return "zip"
    if raw[:2] == b"\x1f\x8b":
        return "gz"
    if raw[:6] == b"7z\xbc\xaf\x27\x1c":
        return "7z"
    if raw[:4] == b"Rar!":
        return "rar"
    if raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if raw[:4] == b"OggS":
        return "ogg"
    if raw[4:8] == b"ftyp":
        return "mp4"
    if raw[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    head = raw[:2048].lstrip(b"\xef\xbb\xbf \t\r\n")
    if head[:5].lower() == b"<?xml" or head[:4].lower() == b"<svg":
        if b"<svg" in raw[:8192].lower():
            return "svg"
    if raw[:2] == b"MZ":
        return "exe"
    return None


def detect_ext(raw: bytes, ctype: str) -> str:
    """Best-effort extension (with dot) for the content; '' when it cannot be determined."""
    k = _kind(raw)
    if k and KIND_EXT.get(k):
        return KIND_EXT[k]
    ct = (ctype or "").split(";")[0].strip().lower()
    if k is None and ct in CT_EXT:
        return CT_EXT[ct]
    return ""


def _norm(ext: str) -> str:
    ext = ext.lower()
    return EXT_EQUIV.get(ext, ext.lstrip("."))


def correct_target(target: Path, raw: bytes, ctype: str) -> tuple[Path, str]:
    """Return (target, note). Mismatch -> replace extension; missing -> append detected extension."""
    det = detect_ext(raw, ctype)
    ext = target.suffix.lower()
    if not det:
        return target, ""
    if not ext:
        return target.with_name(target.name + det), f" Uzantı yoktu; algılanan türe göre '{det}' eklendi."
    if _norm(ext) == _norm(det):
        return target, ""
    # container formats that share a magic signature keep the requested extension
    if det == ".zip" and ext in (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".apk", ".jar", ".epub", ".whl"):
        return target, ""
    if det == ".mp4" and ext in (".m4a", ".m4v", ".mov", ".3gp"):
        return target, ""
    if det == ".exe" and ext in (".dll", ".msi", ".scr", ".sys", ".ocx", ".cpl"):
        return target, ""
    fixed = target.with_suffix(det)
    return fixed, f" Uzantı düzeltildi: istenen '{ext}', içerik '{det}' biçiminde; dosya '{fixed.name}' olarak kaydedildi."


def _registry(config) -> Path | None:
    try:
        return Path(config.server.data_dir) / "downloaded_executables.json"
    except Exception:  # noqa: BLE001
        return None


def record_download(config, path: Path) -> None:
    reg = _registry(config)
    if reg is None:
        return
    try:
        items = json.loads(reg.read_text(encoding="utf-8")) if reg.exists() else []
    except Exception:  # noqa: BLE001
        items = []
    s = str(path.resolve())
    if s not in items:
        items.append(s)
        reg.parent.mkdir(parents=True, exist_ok=True)
        reg.write_text(json.dumps(items[-2000:], ensure_ascii=False), encoding="utf-8")


def downloaded_exec_in_command(config, command: str, root: str) -> str | None:
    """If the command references a downloaded executable/script, return its name."""
    reg = _registry(config)
    try:
        items = json.loads(reg.read_text(encoding="utf-8")) if reg and reg.exists() else []
    except Exception:  # noqa: BLE001
        items = []
    cmd = command.lower().replace("/", "\\")
    for it in items:
        p = Path(it)
        if not p.exists():
            continue
        try:
            rel = os.path.relpath(p, root)
        except ValueError:
            rel = p.name
        if rel.startswith(".."):
            continue
        cands = {p.name.lower(), rel.lower().replace("/", "\\"), str(p).lower().replace("/", "\\")}
        if p.suffix.lower() in (".exe", ".com", ".bat", ".cmd"):
            cands.add(p.stem.lower())
        for c in cands:
            if c and re.search(r"(?<![\w.-])" + re.escape(c) + r"(?![\w-])", cmd):
                return p.name
    return None


def unique_path(p: Path) -> Path:
    if not p.exists():
        return p
    i = 1
    while True:
        c = p.with_name(f"{p.stem} ({i}){p.suffix}")
        if not c.exists():
            return c
        i += 1


def thumb_of(raw: bytes) -> str | None:
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        im.load()
        im = im.convert("RGB")
        im.thumbnail((240, 180))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=75)
        return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode("ascii")
    except Exception:  # noqa: BLE001
        return None


class DownloadFile(Tool):
    name = "download_file"
    source = "project"
    sensitive = True
    description = ("Bir web adresindeki herhangi bir dosyayı (görsel, belge, arşiv, vb.) proje klasörüne indirip kaydeder. "
                   "url + göreli hedef yol (path). Var olan dosyanın üzerine yazmaz, 'ad (1).uzantı' olarak kaydeder. "
                   "İçerik uzantıyla uyuşmuyorsa veya uzantı yoksa doğru uzantıyla kaydeder ve gerçek yolu döndürür. "
                   "İndirilen dosyalar asla çalıştırılmaz.")
    parameters = {"type": "object", "properties": {
        "url": {"type": "string", "description": "İndirilecek dosyanın http(s) adresi"},
        "path": {"type": "string", "description": "Proje klasörüne göre göreli hedef yol, ör. gorseller/logo.png"}},
        "required": ["url", "path"]}

    def __init__(self, sb, cid: str = "", backup_root: Any = None):
        self.sb = sb
        self.cid = cid
        self.backup_root = backup_root

    def is_mutating(self, args):
        return True

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        url = str(args.get("url") or "").strip()
        path = str(args.get("path") or "").strip()
        if not url.startswith(("http://", "https://")):
            return ToolResult("Hata: yalnızca http(s) adresleri indirilebilir.", is_error=True)
        if not path:
            name = unquote(os.path.basename(urlsplit(url).path)) or "indirilen"
            path = name
        ext = Path(path.replace("\\", "/")).suffix.lower()
        try:
            target = self.sb.resolve(path, allow_root=False)
            self.sb.check_allowed(target, write=True)
        except Exception as e:  # noqa: BLE001
            return ToolResult(f"Hata: {e}", is_error=True)
        if target.is_dir():
            return ToolResult(f"Hata: '{path}' bir klasör; dosya adı içeren bir yol verin.", is_error=True)
        opts = ctx.config.tools.get("download_file")
        mb = (opts.options.get("max_bytes") if opts else None)
        if mb is None:
            mb = getattr(ctx.config.agent, "download_max_bytes", DEFAULT_MAX)
        max_bytes = int(mb or 0)  # 0 = unlimited
        fetch_cap = (max_bytes + 1) if max_bytes > 0 else (1 << 40)
        sec = ctx.config.security
        try:
            _, ctype, raw = await safe_fetch(
                url, allowed_ports=sec.url_reader_allowed_ports, max_bytes=fetch_cap,
                timeout=max(sec.url_reader_timeout_seconds, 30.0), max_redirects=sec.url_reader_max_redirects,
                resolver=ctx.services.get("resolver"), transport=ctx.services.get("http_transport"),
                allow_networks=sec.url_reader_allow_networks, accept="*/*")
        except Exception as e:  # noqa: BLE001
            return ToolResult(f"Hata: indirilemedi ({str(e)[:200]}).", is_error=True)
        if max_bytes > 0 and len(raw) > max_bytes:
            return ToolResult(f"Hata: dosya boyut sınırını aşıyor ({max_bytes // (1024 * 1024)} MB).", is_error=True)
        ct = (ctype or "").split(";")[0].strip().lower()
        target, fix_note = correct_target(target, raw, ct)
        try:
            self.sb.check_allowed(target, write=True)
        except Exception as e:  # noqa: BLE001
            return ToolResult(f"Hata: {e}", is_error=True)

        def _save() -> Path:
            target.parent.mkdir(parents=True, exist_ok=True)
            cand = target
            while True:
                cand = unique_path(cand)
                try:
                    with open(cand, "xb") as f:  # exclusive create: never overwrites
                        f.write(raw)
                    return cand
                except FileExistsError:
                    continue
        final = await asyncio.to_thread(_save)
        rel = self.sb.rel(final)
        renamed = "" if final == target else f" ('{self.sb.rel(target)}' zaten vardı, üzerine yazılmadı)"
        res = ToolResult(f"İndirildi ve kaydedildi: {rel} ({len(raw)} bayt, {ct or final.suffix}){renamed}.{fix_note}")
        if final.suffix.lower() in EXEC_EXTS or _kind(raw) == "exe":
            record_download(ctx.config, final)
        res.saved_path = rel  # type: ignore[attr-defined]
        if final.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico"):
            th = await asyncio.to_thread(thumb_of, raw)
            if th:
                res.image = {"thumb": th, "label": rel}  # type: ignore[attr-defined]
        return res
