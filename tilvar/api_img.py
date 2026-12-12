"""GET /ui/api/img?u=<url>: local-only image proxy for pictures in answers (SSRF-safe, images only, no SVG)."""
from __future__ import annotations

import logging
from collections import OrderedDict

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from .auth import is_local_address
from .tools.ssrf import SSRFError
from .tools.url_reader import safe_fetch

log = logging.getLogger("tilvar.img")
router = APIRouter(prefix="/ui/api")
MAX_IMG = 8_000_000
_CACHE: "OrderedDict[str, tuple[str, bytes]]" = OrderedDict()
_CACHE_MAX_BYTES = 40_000_000
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0"


def sniff(raw: bytes) -> str | None:
    if raw.startswith(b"\x89PNG"):
        return "image/png"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    if raw[:2] == b"BM":
        return "image/bmp"
    if raw[:4] == b"\x00\x00\x01\x00":
        return "image/x-icon"
    return None


def _put(u: str, ct: str, raw: bytes) -> None:
    _CACHE[u] = (ct, raw)
    _CACHE.move_to_end(u)
    while sum(len(v[1]) for v in _CACHE.values()) > _CACHE_MAX_BYTES and len(_CACHE) > 1:
        _CACHE.popitem(last=False)


@router.get("/img")
async def img(request: Request, u: str = ""):
    st = request.app.state.tilvar
    host = request.client.host if request.client else None
    if not is_local_address(host, st.config.security.local_networks):
        raise HTTPException(403, "Sadece yerel.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Çapraz site isteği reddedildi.")
    if not u.startswith(("http://", "https://")) or len(u) > 4000:
        raise HTTPException(400, "Geçersiz görsel adresi.")
    hit = _CACHE.get(u)
    if hit is None:
        sec = st.config.security
        svc = getattr(st.agent, "services", None) or {}
        try:
            _, ctype, raw = await safe_fetch(u, allowed_ports=[80, 443], max_bytes=MAX_IMG + 1, timeout=12, max_redirects=5,
                                             resolver=svc.get("resolver"), transport=svc.get("http_transport"), allow_networks=sec.url_reader_allow_networks,
                                             accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.5", ua=BROWSER_UA)
        except SSRFError as e:
            raise HTTPException(502, str(e))
        except httpx.HTTPError as e:
            raise HTTPException(502, f"Görsel alınamadı ({type(e).__name__}).")
        if len(raw) > MAX_IMG:
            raise HTTPException(413, "Görsel çok büyük.")
        ct = sniff(raw)  # trust the bytes, never the remote header (SVG/HTML are refused)
        if not ct:
            raise HTTPException(415, f"Görsel değil ({(ctype or '?').split(';')[0]}).")
        hit = (ct, raw)
        _put(u, ct, raw)
    return Response(hit[1], media_type=hit[0], headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff",
                                                        "Content-Security-Policy": "default-src 'none'", "Cross-Origin-Resource-Policy": "same-origin"})
