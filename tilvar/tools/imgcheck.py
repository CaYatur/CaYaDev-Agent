"""Validate image URLs (HTTP 200 + image bytes) before they are shown to the model or rendered."""
from __future__ import annotations

import asyncio
import re

from .url_reader import safe_fetch

# status per URL: "ok" | "bad" (definitely broken) | "uncertain" (keep; client fallback handles it)
_CACHE: dict[str, str] = {}
_IMG_EXT = re.compile(r"\.(png|jpe?g|webp|gif|avif|bmp|svg)(\?|$)", re.I)
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36")


def _is_image(raw: bytes) -> bool:
    head = raw[:1024].lstrip().lower()
    return (raw.startswith(b"\x89PNG") or raw[:3] == b"\xff\xd8\xff" or raw[:6] in (b"GIF87a", b"GIF89a")
            or (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP") or raw[4:12] in (b"ftypavif", b"ftypavis") or raw[:2] == b"BM"
            or head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in raw[:4096].lower()))


def _looks_html(raw: bytes) -> bool:
    h = raw[:512].lstrip().lower()
    return h.startswith((b"<!doctype html", b"<html", b"<head", b"<body"))


def _referer(url: str) -> str:
    from urllib.parse import urlsplit
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}/"


async def check_image_status(url: str, ctx_services: dict, config, timeout: float = 10.0) -> str:
    if url in _CACHE:
        return _CACHE[url]
    from .ssrf import SSRFError
    status = "uncertain"
    sec = config.security
    for attempt in range(2):
        try:
            _, ctype, raw = await asyncio.wait_for(safe_fetch(
                url, allowed_ports=sec.url_reader_allowed_ports, max_bytes=65536, timeout=timeout, max_redirects=4,
                resolver=ctx_services.get("resolver"), transport=ctx_services.get("http_transport"),
                allow_networks=sec.url_reader_allow_networks, accept="image/avif,image/webp,image/*,*/*;q=0.8",
                ua=BROWSER_UA, extra_headers={"Referer": _referer(url), "Range": "bytes=0-65535"}), timeout=timeout + 3)
            if _is_image(raw):
                status = "ok"  # magic bytes win over a missing or odd content-type
            elif _looks_html(raw) or not raw:
                status = "bad"  # an HTML page / empty body instead of an image
            else:
                status = "uncertain"
            break
        except SSRFError as e:
            msg = str(e)
            m = re.search(r"HTTP (\d{3})", msg)
            if m:
                code = int(m.group(1))
                status = "bad" if code in (404, 410) else "uncertain"  # 403/429/5xx etc: CDN may block server fetches
                break
            low = msg.lower()
            if any(k in low for k in ("çözümlenemedi", "dns", "getaddrinfo", "name or service", "nodename")):
                status = "bad" if attempt else "uncertain"
                if attempt:
                    break
                continue
            if any(k in low for k in ("özel", "yerel", "private", "izin verilmeyen", "engellendi", "port")):
                status = "bad"
                break
            status = "uncertain"
        except Exception as e:  # noqa: BLE001 - timeouts, connection resets, resolver errors
            import socket
            low = str(e).lower()
            if isinstance(e, socket.gaierror) or any(k in low for k in ("nodename", "name or service", "çözümlenemedi")):
                status = "bad" if attempt else "uncertain"
                if attempt:
                    break
                continue
            status = "uncertain"
    if len(_CACHE) > 2000:
        _CACHE.clear()
    if status != "uncertain" or url in _CACHE:
        _CACHE[url] = status
    return status


async def check_image(url: str, ctx_services: dict, config, timeout: float = 10.0) -> bool:
    return (await check_image_status(url, ctx_services, config, timeout)) != "bad"


async def validate_images(urls: list[str], services: dict, config, cap: int = 8) -> dict[str, bool]:
    """True = keep (valid or uncertain); False = definitely broken."""
    urls = list(dict.fromkeys(u for u in urls if u.startswith(("http://", "https://"))))
    head, tail = urls[:cap], urls[cap:]
    res = await asyncio.gather(*(check_image(u, services, config) for u in head)) if head else []
    out = dict(zip(head, res))
    for u in tail:
        out[u] = True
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


def fix_answer_images(text: str, base_urls: list[str] | None = None) -> str:
    """Never removes or replaces an image the model wrote. Only resolves relative image URLs to absolute ones
    when the source page is known (a page read by url_reader)."""
    if "![" not in (text or ""):
        return text
    from urllib.parse import urljoin
    bases = [u for u in (base_urls or []) if u.startswith(("http://", "https://"))]

    def rep(m):
        alt, url = m.group(1), m.group(2)
        if url.startswith(("http://", "https://", "data:")) or not bases:
            return m.group(0)
        if url.startswith("//"):
            return f"![{alt}](https:{url})"
        return f"![{alt}]({urljoin(bases[0], url)})"
    return _MD_IMG.sub(rep, text)


def image_urls_in_text(text: str) -> list[str]:
    return [m.group(2) for m in _MD_IMG.finditer(text or "") if m.group(2).startswith(("http://", "https://"))]
