"""URL reader: fetches a public web page and converts it to plain text (SSRF protected)."""
from __future__ import annotations

import ipaddress
import re
from html import unescape as html_unescape
from html.parser import HTMLParser
from urllib.parse import urljoin

import httpx

from ..types import Source
from .base import Tool, ToolContext, ToolResult, register_tool
from .ssrf import SSRFError, check_url_syntax, resolve_public

UA = "Mozilla/5.0 (compatible; TilvarBot/0.1; +https://github.com/CaYatur)"
_SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "head"}
_BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "header",
          "footer", "table", "ul", "ol", "pre", "blockquote"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False
        self.og: list[str] = []
        self._in_picture = False
        self.imgs: list[tuple[str, str]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "picture":
            self._in_picture = True
        if tag == "meta":
            a = dict(attrs)
            if (a.get("property") or a.get("name") or "").lower() in ("og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src") and a.get("content"):
                self.og.append(a["content"].strip())
        elif tag == "source" and not self._skip and self._in_picture:
            a = dict(attrs)
            best = _largest_srcset(a.get("srcset") or a.get("data-srcset") or "")
            if best and "svg" not in best and "avif" not in (a.get("type") or "") and ".avif" not in best:
                self.imgs.append((best, ""))
        elif tag == "img" and not self._skip:
            a = dict(attrs)
            src = a.get("src") or a.get("data-src") or a.get("data-original") or a.get("data-lazy-src") or ""
            best = _largest_srcset(a.get("srcset") or a.get("data-srcset") or "")
            if best and (not src or src.startswith("data:")):
                src = best
            elif best and _srcset_width(a.get("srcset") or "") > 0:
                src = best  # the largest candidate
            if "/_next/image" in src:  # Next.js wrapper: use the original URL
                from urllib.parse import parse_qs, urlsplit
                q = parse_qs(urlsplit(src).query).get("url")
                if q:
                    src = q[0]
            try:
                small = any(int(re.sub(r"\D", "", a.get(k) or "") or 999) < 80 for k in ("width", "height"))
            except ValueError:
                small = False
            if src and not small:
                self.imgs.append((src.strip(), (a.get("alt") or "").strip()))
        if tag in _SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "picture":
            self._in_picture = False
        if tag in _SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


_BAD_IMG = re.compile(r"(sprite|pixel|spacer|blank|favicon|icon|logo|avatar|badge|tracking|1x1|emoji|\.svg(\?|$)|\.gif(\?|$))", re.I)


_SRCSET_SPLIT = re.compile(r",\s+(?=\S)")


def _srcset_items(srcset: str) -> list[tuple[str, float]]:
    out = []
    for part in _SRCSET_SPLIT.split(html_unescape(srcset or "").strip()):
        bits = part.strip().split()
        if not bits:
            continue
        url, score = bits[0], 1.0
        if len(bits) > 1:
            d = bits[1].lower()
            try:
                score = float(d[:-1]) if d.endswith(("w", "x")) else 1.0
            except ValueError:
                score = 1.0
        out.append((url, score))
    return out


def _largest_srcset(srcset: str) -> str:
    items = _srcset_items(srcset)
    return max(items, key=lambda x: x[1])[0] if items else ""


def _srcset_width(srcset: str) -> float:
    items = _srcset_items(srcset)
    return max((s for _, s in items), default=0.0)


def page_images(page: str, base: str, limit: int = 6) -> list[tuple[str, str]]:
    """og:image / twitter:image first, then content <img> (absolute http(s), no icons/svg/tiny)."""
    p = _TextExtractor()
    try:
        p.feed(page)
    except Exception:  # noqa: BLE001
        return []
    out, seen = [], set()
    for src, alt, og in [(u, "", True) for u in p.og] + [(s, a, False) for s, a in p.imgs]:
        if src.startswith("data:"):
            continue
        u = urljoin(base, html_unescape(src))
        if not u.startswith(("http://", "https://")) or u in seen or (not og and _BAD_IMG.search(u)):
            continue
        seen.add(u)
        out.append((u, alt[:80]))
        if len(out) >= limit:
            break
    return out


def html_to_text(page: str) -> tuple[str, str]:
    p = _TextExtractor()
    p.feed(page)
    text = "".join(p.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return p.title.strip(), text.strip()


async def safe_fetch(url: str, *, allowed_ports, max_bytes: int, timeout: float, max_redirects: int,
                     resolver=None, transport=None, allow_networks=None,
                     accept: str = "text/html,text/plain,application/json;q=0.9,*/*;q=0.5", ua: str = "",
                     extra_headers: dict | None = None) -> tuple[str, str, bytes]:
    """GET url following redirects manually; every hop is re-validated. Connects to the
    validated IP (Host header + TLS SNI keep the real name) so DNS rebinding cannot swap it."""
    current = url
    for _ in range(max_redirects + 1):
        scheme, host, port = check_url_syntax(current, allowed_ports)
        ips = await resolve_public(host, port, resolver, allow_networks)
        ip = ips[0]
        ip_host = f"[{ip}]" if isinstance(ipaddress.ip_address(ip), ipaddress.IPv6Address) else ip
        from urllib.parse import urlsplit, urlunsplit
        parts = urlsplit(current)
        pinned = urlunsplit((scheme, f"{ip_host}:{port}", parts.path or "/", parts.query, ""))
        default_port = 443 if scheme == "https" else 80
        headers = {"Host": host if port == default_port else f"{host}:{port}", "User-Agent": ua or UA, "Accept": accept}
        if extra_headers:
            headers.update(extra_headers)
        ext = {"sni_hostname": host} if scheme == "https" else {}
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, transport=transport) as c:
            async with c.stream("GET", pinned, headers=headers, extensions=ext) as r:
                if r.status_code in (301, 302, 303, 307, 308):
                    loc = r.headers.get("location")
                    if not loc:
                        raise SSRFError("Yönlendirme adresi yok.")
                    current = urljoin(current, loc)
                    continue
                if r.status_code >= 400:
                    raise SSRFError(f"Sayfa alınamadı (HTTP {r.status_code}).")
                buf = bytearray()
                async for chunk in r.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        break
                return current, r.headers.get("content-type", ""), bytes(buf[:max_bytes])
    raise SSRFError("Çok fazla yönlendirme.")


@register_tool
class UrlReaderTool(Tool):
    name = "url_reader"
    description = "Verilen web sayfasını indirir ve düz metne çevirir. Sadece herkese açık internet adresleri okunabilir."
    parameters = {"type": "object", "properties": {"url": {"type": "string", "description": "http(s) adresi"}},
                  "required": ["url"]}

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        url = str(args.get("url") or "").strip()
        sec = ctx.config.security
        max_chars = int(ctx.options.get("max_chars", 12000))
        try:
            final_url, ctype, body = await safe_fetch(
                url, allowed_ports=sec.url_reader_allowed_ports, max_bytes=sec.url_reader_max_bytes,
                timeout=sec.url_reader_timeout_seconds, max_redirects=sec.url_reader_max_redirects,
                resolver=ctx.services.get("resolver"), transport=ctx.services.get("http_transport"),
                allow_networks=sec.url_reader_allow_networks)
        except SSRFError as e:
            return ToolResult(content=f"Hata: {e}", is_error=True)
        except httpx.HTTPError as e:
            return ToolResult(content=f"Hata: sayfa alınamadı ({type(e).__name__}).", is_error=True)
        charset = "utf-8"
        m = re.search(r"charset=([\w\-]+)", ctype)
        if m:
            charset = m.group(1)
        try:
            raw = body.decode(charset, errors="replace")
        except LookupError:
            raw = body.decode("utf-8", errors="replace")
        ct = ctype.split(";")[0].strip().lower()
        imgs: list[tuple[str, str]] = []
        if ct in ("text/html", "application/xhtml+xml") or (not ct and "<html" in raw[:500].lower()):
            title, text = html_to_text(raw)
            imgs = page_images(raw, final_url, 12)
            if imgs:
                from .imgcheck import validate_images
                ok = await validate_images([u for u, _ in imgs], ctx.services, ctx.config, cap=8)
                imgs = [(u, a) for u, a in imgs if ok.get(u)][:6]
        elif ct.startswith("text/") or ct in ("application/json", "application/xml"):
            title, text = "", raw
        else:
            if ct.startswith("image/") or ct == "application/pdf":
                what = "görsel" if ct.startswith("image/") else "PDF belgesi"
                return ToolResult(content=f"Bu bir {what} ({ct}); url_reader yalnızca metin sayfalarını okur. Proje klasörüne "
                                  "kaydetmek için download_file (url + hedef yol), görseli incelemek için view_image kullan.",
                                  is_error=True)
            return ToolResult(content=f"Hata: desteklenmeyen içerik türü ({ct or 'bilinmiyor'}).", is_error=True)
        if len(text) > max_chars:
            text = text[:max_chars] + "\n…(kısaltıldı)"
        if imgs:
            text += "\n\nSayfadaki görseller (yanıtta ![açıklama](URL) ile gösterilebilir):\n" + "\n".join(f"- {u}" + (f"  ({a})" if a else "") for u, a in imgs)
        return ToolResult(content=f"Başlık: {title or '-'}\nURL: {final_url}\n\n{text}",
                          sources=[Source(url=final_url, title=title or final_url, tool=self.name)])
