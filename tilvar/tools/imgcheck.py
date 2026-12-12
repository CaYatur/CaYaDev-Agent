"""Validate image URLs (HTTP 200 + image bytes) before they are shown to the model or rendered."""
from __future__ import annotations

import asyncio
import re

from .url_reader import safe_fetch

_CACHE: dict[str, bool] = {}
_IMG_EXT = re.compile(r"\.(png|jpe?g|webp|gif|avif|bmp)(\?|$)", re.I)


def _is_image(raw: bytes) -> bool:
    return (raw.startswith(b"\x89PNG") or raw[:3] == b"\xff\xd8\xff" or raw[:6] in (b"GIF87a", b"GIF89a")
            or (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP") or raw[4:12] in (b"ftypavif", b"ftypavis") or raw[:2] == b"BM")


async def check_image(url: str, ctx_services: dict, config, timeout: float = 5.0) -> bool:
    if url in _CACHE:
        return _CACHE[url]
    ok = False
    try:
        sec = config.security
        _, ctype, raw = await asyncio.wait_for(safe_fetch(
            url, allowed_ports=[80, 443], max_bytes=65536, timeout=timeout, max_redirects=4,
            resolver=ctx_services.get("resolver"), transport=ctx_services.get("http_transport"),
            allow_networks=sec.url_reader_allow_networks, accept="image/*,*/*;q=0.5"), timeout=timeout + 2)
        ct = (ctype or "").split(";")[0].strip().lower()
        ok = _is_image(raw) and (ct.startswith("image/") or ct in ("", "application/octet-stream", "binary/octet-stream"))
    except Exception:  # noqa: BLE001
        ok = False
    if len(_CACHE) > 2000:
        _CACHE.clear()
    _CACHE[url] = ok
    return ok


async def validate_images(urls: list[str], services: dict, config, cap: int = 8) -> dict[str, bool]:
    urls = list(dict.fromkeys(u for u in urls if u.startswith(("http://", "https://"))))
    head, tail = urls[:cap], urls[cap:]
    res = await asyncio.gather(*(check_image(u, services, config) for u in head)) if head else []
    out = dict(zip(head, res))
    for u in tail:  # beyond the cap: keep only if it looks like an image file (not fetched)
        out[u] = bool(_IMG_EXT.search(u))
    return out


_LINE_URL = re.compile(r"https?://[^\s)\]>\"']+")


def image_urls_in_result(tool: str, content: str) -> list[str]:
    """Image URLs a tool result offers to the model."""
    out = []
    lines = (content or "").split("\n")
    in_list = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("Sayfadaki görseller"):
            in_list = True
            continue
        if in_list and s.startswith("- "):
            m = _LINE_URL.search(s)
            if m:
                out.append(m.group(0))
            continue
        in_list = False
        if "Görsel:" in s:
            m = _LINE_URL.search(s.split("Görsel:", 1)[1])
            if m:
                out.append(m.group(0))
    return out


def drop_urls(content: str, bad: set[str]) -> str:
    """Remove lines listing invalid images; for numbered entries ("N. title" + "Görsel:" + "Sayfa:") drop the whole entry."""
    if not bad:
        return content
    lines = content.split("\n")
    drop = set()
    for i, ln in enumerate(lines):
        if not any(b in ln for b in bad):
            continue
        drop.add(i)
        if ln.strip().startswith("Görsel:"):
            j = i - 1
            while j >= 0 and not re.match(r"\s*\d+\.\s", lines[j]) and lines[j].strip():
                j -= 1
            if j >= 0 and re.match(r"\s*\d+\.\s", lines[j]):
                drop.add(j)
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("Sayfa:"):
                drop.add(i + 1)
    return "\n".join(ln for i, ln in enumerate(lines) if i not in drop)


_MD_IMG = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def _key(u: str) -> str:
    return u.split("#")[0].rstrip("/").lower()


def fix_answer_images(text: str, valid: list[str]) -> str:
    """Keep only image URLs that appear verbatim in validated tool results; repair truncated ones by prefix match,
    otherwise drop the image (keep nothing broken)."""
    if "![" not in (text or ""):
        return text
    vset = {_key(v): v for v in valid}

    def rep(m):
        alt, url = m.group(1), m.group(2)
        if _key(url) in vset:
            return f"![{alt}]({vset[_key(url)]})"
        cands = [v for v in valid if _key(v).startswith(_key(url)) or _key(url).startswith(_key(v))]
        if len(cands) >= 1 and len(url) > 20:
            best = max(cands, key=lambda v: len(v))
            return f"![{alt}]({best})"
        return ""
    out = _MD_IMG.sub(rep, text)
    return re.sub(r"\n{3,}", "\n\n", out)
