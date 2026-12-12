"""Image search: image URLs (full + thumbnail + source page) for answers that should show pictures."""
from __future__ import annotations

import asyncio
import html
import json
import re

from ..types import Source
from .base import Tool, ToolContext, ToolResult, register_tool
from .web_search import BING_HEADERS, BotCheck, SearchError, _client, looks_like_bot_check


def _ddgs_images_sync(query: str, limit: int, region: str) -> list[dict]:
    from ddgs import DDGS
    return DDGS(timeout=10).images(query, region=region, max_results=limit)


async def img_ddgs(query: str, limit: int, opts: dict, transport) -> list[dict]:
    if transport is not None:
        raise SearchError("test modunda ddgs kullanılmaz")
    try:
        rows = await asyncio.wait_for(asyncio.to_thread(_ddgs_images_sync, query, limit, opts.get("region", "tr-tr")), timeout=25)
    except ImportError as e:
        raise SearchError("ddgs paketi kurulu değil") from e
    except asyncio.TimeoutError as e:
        raise SearchError("zaman aşımı") from e
    except Exception as e:  # noqa: BLE001
        raise SearchError(type(e).__name__) from e
    return [{"title": r.get("title") or "", "image": r.get("image") or "", "thumb": r.get("thumbnail") or "",
             "page": r.get("url") or "", "w": r.get("width"), "h": r.get("height")} for r in rows or []]


_M_ATTR = re.compile(r'\bm="(\{[^"]*?murl[^"]*\})"')


def parse_bing_images(page: str, limit: int) -> list[dict]:
    out, seen = [], set()
    for m in _M_ATTR.finditer(page):
        try:
            d = json.loads(html.unescape(m.group(1)))
        except ValueError:
            continue
        u = d.get("murl") or ""
        if not u.startswith("http") or u in seen:
            continue
        seen.add(u)
        out.append({"title": html.unescape(d.get("t") or ""), "image": u, "thumb": d.get("turl") or "", "page": d.get("purl") or ""})
        if len(out) >= limit:
            break
    return out


async def img_bing(query: str, limit: int, opts: dict, transport) -> list[dict]:
    async with _client(transport, BING_HEADERS) as c:
        r = await c.get("https://www.bing.com/images/search", params={"q": query, "form": "HDRSC2", "first": "1", "setlang": "tr", "cc": "TR"})
    rows = parse_bing_images(r.text, limit)
    if not rows and (r.status_code in (403, 429, 503) or looks_like_bot_check(r.text, r.status_code)):
        raise BotCheck(f"HTTP {r.status_code}")
    return rows


@register_tool
class ImageSearchTool(Tool):
    name = "image_search"
    description = "Görsel arar; resim URL'si, küçük resim ve kaynak sayfa döndürür. Kullanıcı resim/fotoğraf/görünüm isterse kullan."
    parameters = {"type": "object", "properties": {
        "query": {"type": "string", "description": "Görsel arama sorgusu"},
        "max_results": {"type": "integer", "description": "En fazla görsel (1-8)"},
    }, "required": ["query"]}

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        query = str(args.get("query") or "").strip()
        if not query:
            return ToolResult(content="Hata: sorgu boş.", is_error=True)
        try:
            limit = max(1, min(int(args.get("max_results") or 6), 8))
        except (TypeError, ValueError):
            limit = 6
        opts, tr = ctx.options or {}, ctx.services.get("http_transport")
        fails, rows, name = [], [], ""
        for name, fn in (("ddgs", img_ddgs), ("bing", img_bing)):
            try:
                rows = await fn(query, limit, opts, tr)
            except (SearchError, BotCheck) as e:
                fails.append(f"{name}: {e}")
                continue
            except Exception as e:  # noqa: BLE001
                fails.append(f"{name}: {type(e).__name__}")
                continue
            if rows:
                break
            fails.append(f"{name}: sonuç yok")
        if not rows:
            return ToolResult(content="Hata: görsel bulunamadı. " + "; ".join(fails), is_error=True)
        from .imgcheck import validate_images
        ok = await validate_images([x["image"] for x in rows], ctx.services, ctx.config, cap=8)
        rows = [x for x in rows if ok.get(x["image"])]
        if not rows:
            return ToolResult(content="Hata: bulunan görsellerin hiçbiri açılamadı (doğrulama başarısız).", is_error=True)
        lines = [f"Görsel arama sağlayıcısı: {name}. Yanıtta göstermek için ![açıklama](Görsel URL) biçimini kullan."]
        for i, x in enumerate(rows, 1):
            lines.append(f"{i}. {x['title'] or '-'}\n   Görsel: {x['image']}\n   Sayfa: {x['page'] or '-'}")
        return ToolResult(content="\n".join(lines),
                          sources=[Source(url=x["page"], title=x["title"] or x["page"], tool=self.name) for x in rows if x["page"]])
