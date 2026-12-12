"""view_image: lets a vision model look at a web image or an image in the chat's project folder.
Offered by the agent only when the active model supports vision."""
from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path
from typing import Any

from .base import Tool, ToolContext, ToolResult, register_tool
from .url_reader import safe_fetch

MAX_BYTES = 8 * 1024 * 1024
MAX_SIDE = 1024
THUMB_SIDE = 240
EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def _is_image(raw: bytes) -> bool:
    return (raw.startswith(b"\x89PNG") or raw[:3] == b"\xff\xd8\xff" or raw[:6] in (b"GIF87a", b"GIF89a")
            or (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"))


def prepare_image(raw: bytes) -> tuple[str, str, tuple[int, int]]:
    """Decode, downscale to MAX_SIDE, return (model data url, thumbnail data url, original size)."""
    from PIL import Image
    im = Image.open(io.BytesIO(raw))
    im.load()
    size = im.size
    if getattr(im, "is_animated", False):
        im.seek(0)
    im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
    big = im.copy()
    big.thumbnail((MAX_SIDE, MAX_SIDE))
    if big.mode == "RGBA":
        bg = Image.new("RGB", big.size, (255, 255, 255))
        bg.paste(big, mask=big.split()[-1])
        big = bg
    b1 = io.BytesIO()
    big.save(b1, "JPEG", quality=85)
    th = im.copy()
    th.thumbnail((THUMB_SIDE, THUMB_SIDE))
    if th.mode == "RGBA":
        bg = Image.new("RGB", th.size, (255, 255, 255))
        bg.paste(th, mask=th.split()[-1])
        th = bg
    b2 = io.BytesIO()
    th.save(b2, "JPEG", quality=75)
    enc = lambda b: "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii")
    return enc(b1.getvalue()), enc(b2.getvalue()), size


@register_tool
class ViewImageTool(Tool):
    name = "view_image"
    description = ("Bir resmi gerçekten görmek için açar: http(s) resim adresi (url) ya da sohbetin proje klasöründeki "
                   "bir resim dosyası (path; png/jpg/jpeg/webp/gif). Resim bir sonraki adımda sana görsel olarak gösterilir.")
    parameters = {"type": "object", "properties": {
        "url": {"type": "string", "description": "Resmin http(s) adresi"},
        "path": {"type": "string", "description": "Proje klasörüne göre göreli resim dosyası yolu"}},
    }

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        url = str(args.get("url") or "").strip()
        path = str(args.get("path") or "").strip()
        if not url and path.startswith(("http://", "https://")):
            url, path = path, ""
        if not url and not path:
            return ToolResult("Hata: 'url' ya da 'path' verilmeli.", is_error=True)
        label = url or path
        try:
            if url:
                if not url.startswith(("http://", "https://")):
                    return ToolResult("Hata: yalnızca http(s) resim adresleri açılabilir.", is_error=True)
                sec = ctx.config.security
                _, ctype, raw = await safe_fetch(
                    url, allowed_ports=sec.url_reader_allowed_ports, max_bytes=MAX_BYTES + 1,
                    timeout=sec.url_reader_timeout_seconds, max_redirects=sec.url_reader_max_redirects,
                    resolver=ctx.services.get("resolver"), transport=ctx.services.get("http_transport"),
                    allow_networks=sec.url_reader_allow_networks, accept="image/png,image/jpeg,image/webp,image/gif,*/*;q=0.3")
                ct = (ctype or "").split(";")[0].strip().lower()
                if ct and not ct.startswith("image/") and ct not in ("application/octet-stream", "binary/octet-stream"):
                    return ToolResult(f"Hata: adres bir resim döndürmedi (tür: {ct}).", is_error=True)
            else:
                pdir = ctx.services.get("project_dir")
                if not pdir:
                    return ToolResult("Hata: bu sohbette seçili bir proje klasörü yok; dosya yolu kullanılamaz. "
                                      "Bir web adresi verin.", is_error=True)
                from ..project_fs import Sandbox
                sb = Sandbox(pdir, ctx.services.get("config_path"), ctx.config.data_path())
                real = sb.resolve(path, must_exist=True, allow_root=False)
                sb.check_allowed(real)
                if real.suffix.lower() not in EXTS or not real.is_file():
                    return ToolResult("Hata: yalnızca png, jpg, jpeg, webp veya gif resim dosyaları açılabilir.", is_error=True)
                if real.stat().st_size > MAX_BYTES:
                    return ToolResult("Hata: resim 8 MB'tan büyük.", is_error=True)
                raw = await asyncio.to_thread(real.read_bytes)
            if len(raw) > MAX_BYTES:
                return ToolResult("Hata: resim 8 MB'tan büyük.", is_error=True)
            if not _is_image(raw):
                return ToolResult("Hata: içerik desteklenen bir resim değil (png/jpeg/webp/gif).", is_error=True)
            data_url, thumb, size = await asyncio.to_thread(prepare_image, raw)
        except Exception as e:  # noqa: BLE001 - SSRF guard, sandbox, decode errors -> tool error
            msg = str(e) or type(e).__name__
            return ToolResult(f"Hata: resim açılamadı ({msg[:200]}).", is_error=True)
        res = ToolResult(f"Resim açıldı: {label} ({size[0]}x{size[1]}). Görsel bir sonraki adımda gösteriliyor; ne gördüğünü açıkla.")
        res.image = {"data_url": data_url, "thumb": thumb, "label": label}  # type: ignore[attr-defined]
        return res
