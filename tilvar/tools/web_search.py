"""Web search with an automatic fallback chain.

Order (provider: auto, default):
  1. keyed providers that have a key configured: brave, tavily, google (CSE), searxng (URL)
  2. keyless chain: DuckDuckGo HTML (direct scrape), DuckDuckGo Lite, Bing HTML, ddgs package, mojeek (HTML),
     wikipedia (tr, then en; search + opensearch API)
A provider that answered with a bot check / block gets a short cooldown. Results are merged and deduplicated.
The next provider is tried on error, empty result or bot-check pages. The tool result names the provider that answered.
Set provider to one of the names to try that one first (the fallback chain still follows).
"""
from __future__ import annotations

import asyncio
import html
import logging
import re
from typing import Any, Awaitable, Callable
from urllib.parse import parse_qs, quote, unquote, urlsplit

import httpx

from ..types import Source
from .base import Tool, ToolContext, ToolResult, register_tool

log = logging.getLogger("tilvar.search")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0"
BROWSER_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}
BING_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "same-origin", "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
    "sec-ch-ua": '"Microsoft Edge";v="142", "Chromium";v="142", "Not_A Brand";v="99"', "sec-ch-ua-mobile": "?0", "sec-ch-ua-platform": '"Windows"',
}
_bing_warm: set = set()
WIKI_UA = "CaYaDevAgent/0.1 (https://cayadev.com)"
_TAG = re.compile(r"<[^>]+>")
_BOT_MARKERS = ("anomaly", "captcha", "unusual traffic", "are you a robot", "verify you are human",
                "cf-challenge", "challenge-platform", "access denied", "blocked your request")


class SearchError(Exception):
    pass


class BotCheck(SearchError):
    pass


def _clean(s: str) -> str:
    return html.unescape(_TAG.sub("", s or "")).strip()


def looks_like_bot_check(text: str, status: int = 200) -> bool:
    if status in (403, 429, 503):
        return True
    low = (text or "")[:6000].lower()
    return any(m in low for m in _BOT_MARKERS)


# ---------------- DuckDuckGo HTML parser (kept for tests / optional use) ----------------
_RESULT_RE = re.compile(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=<a[^>]+class="result__a"|$)', re.S)
_SNIPPET_RE = re.compile(r'class="result__snippet"[^>]*>(.*?)</a>', re.S)


def _ddg_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    q = parse_qs(urlsplit(href).query)
    return unquote(q["uddg"][0]) if "uddg" in q else href


def parse_ddg_html(page: str, limit: int) -> list[dict]:
    out = []
    for m in _RESULT_RE.finditer(page):
        url = _ddg_url(html.unescape(m.group(1)))
        if _is_ad(url, m.group(3)[:1500]) or "result--ad" in m.group(0)[:600]:
            continue
        sn = _SNIPPET_RE.search(m.group(3))
        out.append({"title": _clean(m.group(2)), "url": url, "snippet": _clean(sn.group(1)) if sn else ""})
        if len(out) >= limit:
            break
    return out


# ---------------- providers ----------------
Provider = Callable[[str, int, dict, Any], Awaitable[list[dict]]]


_shared: dict[int, httpx.AsyncClient] = {}


def _client(transport, headers=None, timeout: float = 10) -> httpx.AsyncClient:
    """One shared client per transport (cookies kept, HTTP/2 off, 10 s timeout)."""
    key = id(transport)
    c = _shared.get(key)
    if c is None or c.is_closed:
        c = httpx.AsyncClient(timeout=10, headers=BROWSER_HEADERS, follow_redirects=True, transport=transport, http2=False)
        _shared[key] = c
    return _shared_proxy(c, headers)


class _shared_proxy:
    """Context manager that yields the shared client without closing it; per-request headers are merged by callers."""

    def __init__(self, c, headers):
        self.c, self.headers = c, headers or {}

    async def __aenter__(self):
        return _HeaderClient(self.c, self.headers)

    async def __aexit__(self, *exc):
        return False


class _HeaderClient:
    def __init__(self, c, headers):
        self.c, self.headers = c, headers

    async def get(self, url, **kw):
        kw["headers"] = {**self.headers, **(kw.get("headers") or {})}
        return await self.c.get(url, **kw)

    async def post(self, url, **kw):
        kw["headers"] = {**self.headers, **(kw.get("headers") or {})}
        return await self.c.post(url, **kw)


def _ddgs_sync(query: str, limit: int, region: str) -> list[dict]:
    from ddgs import DDGS
    return DDGS(timeout=6).text(query, region=region, max_results=limit, backend="auto")


async def p_ddgs(query, limit, opts, transport):
    region = opts.get("region", "tr-tr")
    regions = [region] + (["wt-wt"] if region != "wt-wt" else [])
    rows = None
    for i, reg in enumerate(regions):
        try:
            rows = await asyncio.wait_for(asyncio.to_thread(_ddgs_sync, query, limit, reg), timeout=9)
        except ImportError as e:
            raise SearchError("ddgs paketi kurulu değil (pip install ddgs)") from e
        except Exception:  # noqa: BLE001  (no results in this region: try the worldwide one)
            if i == len(regions) - 1:
                break
            continue
        if rows:
            break
    if rows:
        return [{"title": r.get("title", ""), "url": r.get("href") or r.get("url", ""), "snippet": r.get("body", "")} for r in rows]
    try:
        rows = await asyncio.wait_for(asyncio.to_thread(_ddgs_sync, query, limit, regions[-1]), timeout=9)
    except ImportError as e:
        raise SearchError("ddgs paketi kurulu değil (pip install ddgs)") from e
    except asyncio.TimeoutError as e:
        raise SearchError("zaman aşımı") from e
    except Exception as e:
        name = type(e).__name__
        if "ratelimit" in name.lower() or "429" in str(e):
            raise BotCheck(name) from e
        raise SearchError(name) from e
    return [{"title": r.get("title", ""), "url": r.get("href") or r.get("url", ""), "snippet": r.get("body", "")} for r in rows or []]


_MOJEEK_RE = re.compile(r'<a[^>]*class="title"[^>]*href="([^"]+)"[^>]*>(.*?)</a>|<a[^>]*href="([^"]+)"[^>]*class="title"[^>]*>(.*?)</a>', re.S)
_MOJEEK_SN = re.compile(r'<p class="s">(.*?)</p>', re.S)


def parse_mojeek(page: str, limit: int) -> list[dict]:
    out = []
    items = re.split(r"<li[^>]*>", page)[1:]
    for it in items:
        m = _MOJEEK_RE.search(it)
        if not m:
            continue
        url = html.unescape(m.group(1) or m.group(3))
        title = _clean(m.group(2) or m.group(4))
        sn = _MOJEEK_SN.search(it)
        if url.startswith("http") and title:
            out.append({"title": title, "url": url, "snippet": _clean(sn.group(1)) if sn else ""})
        if len(out) >= limit:
            break
    return out


async def p_mojeek(query, limit, opts, transport):
    async with _client(transport, {"Accept-Language": "tr-TR,tr;q=0.9,en;q=0.6"}) as c:
        r = await c.get("https://www.mojeek.com/search", params={"q": query, "lb": "tr"})
    rows = parse_mojeek(r.text, limit)
    if not rows and r.status_code in (403, 429, 503):
        raise BotCheck(f"HTTP {r.status_code}")
    if not rows and r.status_code == 200 and looks_like_bot_check(r.text, r.status_code):
        raise SearchError("sonuç ayrıştırılamadı (HTTP 200; olası doğrulama sayfası)")
    r.raise_for_status()
    return parse_mojeek(r.text, limit)


async def _wiki(lang, query, limit, transport):
    async with _client(transport, {"User-Agent": WIKI_UA, "Accept": "application/json"}) as c:
        r = await c.get(f"https://{lang}.wikipedia.org/w/api.php",
                        params={"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": limit, "utf8": 1})
    r.raise_for_status()
    rows = r.json().get("query", {}).get("search", [])
    return [{"title": f"{x['title']} - Vikipedi" if lang == "tr" else f"{x['title']} - Wikipedia",
             "url": f"https://{lang}.wikipedia.org/wiki/{quote(x['title'].replace(' ', '_'))}", "snippet": _clean(x.get("snippet", ""))} for x in rows]


async def p_wikipedia(query, limit, opts, transport):
    for lang in ("tr", "en"):
        rows = await _wiki(lang, query, limit, transport)
        if rows:
            return rows
        rows = await _wiki_open(lang, query, limit, transport)
        if rows:
            return rows
    return []


async def p_brave(query, limit, opts, transport):
    async with _client(transport) as c:
        r = await c.get("https://api.search.brave.com/res/v1/web/search",
                        params={"q": query, "count": limit, "country": "TR", "search_lang": "tr"},
                        headers={"X-Subscription-Token": opts.get("brave_api_key", ""), "Accept": "application/json"})
    if r.status_code in (401, 403, 429):
        raise SearchError(f"Brave HTTP {r.status_code} (anahtarı/kotayı kontrol edin)")
    r.raise_for_status()
    return [{"title": x.get("title", ""), "url": x.get("url", ""), "snippet": _clean(x.get("description", ""))}
            for x in r.json().get("web", {}).get("results", [])[:limit]]


async def p_tavily(query, limit, opts, transport):
    async with _client(transport) as c:
        r = await c.post("https://api.tavily.com/search", json={"query": query, "max_results": limit},
                         headers={"Authorization": "Bearer " + opts.get("tavily_api_key", "")})
    if r.status_code in (401, 403, 429, 432):
        raise SearchError(f"Tavily HTTP {r.status_code} (anahtarı/kotayı kontrol edin)")
    r.raise_for_status()
    return [{"title": x.get("title", ""), "url": x.get("url", ""), "snippet": x.get("content", "")[:400]}
            for x in r.json().get("results", [])[:limit]]


async def p_google(query, limit, opts, transport):
    async with _client(transport) as c:
        r = await c.get("https://www.googleapis.com/customsearch/v1",
                        params={"key": opts.get("google_api_key", ""), "cx": opts.get("google_cx", ""), "q": query,
                                "num": min(limit, 10), "lr": "lang_tr", "gl": "tr"})
    if r.status_code in (400, 401, 403, 429):
        raise SearchError(f"Google HTTP {r.status_code} (anahtar/cx/kotayı kontrol edin)")
    r.raise_for_status()
    return [{"title": x.get("title", ""), "url": x.get("link", ""), "snippet": x.get("snippet", "")}
            for x in r.json().get("items", [])[:limit]]


async def p_searxng(query, limit, opts, transport):
    async with _client(transport) as c:
        r = await c.get(opts["searxng_url"].rstrip("/") + "/search", params={"q": query, "format": "json", "language": "tr-TR"})
    r.raise_for_status()
    return [{"title": x.get("title", ""), "url": x.get("url", ""), "snippet": x.get("content", "")} for x in r.json().get("results", [])[:limit]]



# ---------------- DuckDuckGo HTML / Lite (direct scrape) ----------------
def _is_ad(url: str, chunk: str = "") -> bool:
    return "duckduckgo.com/y.js" in url or "ad_provider" in url or "ad_provider" in chunk or "ad_domain" in chunk


def ddg_anomaly(page: str, status: int) -> bool:
    low = page[:20000].lower()
    if status == 202 or "anomaly-modal" in low or "anomaly.js" in low or "challenge-form" in low:
        return True
    return looks_like_bot_check(page, status) and "result__a" not in page and "result-link" not in page


_LITE_LINK = re.compile(r"<a[^>]*class=['\"]result-link['\"][^>]*>(.*?)</a>|<a[^>]*href=['\"]([^'\"]+)['\"][^>]*class=['\"]result-link['\"]", re.S)
_LITE_A = re.compile(r"<a\b([^>]*)class=['\"]result-link['\"][^>]*>(.*?)</a>", re.S)


def parse_ddg_lite(page: str, limit: int) -> list[dict]:
    out = []
    ms = list(_LITE_A.finditer(page))
    for i, m in enumerate(ms):
        href = re.search(r"href=['\"]([^'\"]+)['\"]", m.group(1))
        if not href:
            continue
        url = _ddg_url(html.unescape(href.group(1)))
        end = ms[i + 1].start() if i + 1 < len(ms) else len(page)
        chunk = page[m.end():end]
        if _is_ad(url, chunk) or not url.startswith("http"):
            continue
        sn = re.search(r"class=['\"]result-snippet['\"][^>]*>(.*?)</td>", chunk, re.S)
        out.append({"title": _clean(m.group(2)), "url": url, "snippet": _clean(sn.group(1)) if sn else ""})
        if len(out) >= limit:
            break
    return out


async def _ddg(url_post: str, url_get: str, query: str, limit: int, opts: dict, transport, lite: bool):
    region = opts.get("region", "tr-tr") or "tr-tr"
    hdr = {"Referer": "https://lite.duckduckgo.com/" if lite else "https://html.duckduckgo.com/",
           "Origin": "https://lite.duckduckgo.com" if lite else "https://html.duckduckgo.com",
           "Content-Type": "application/x-www-form-urlencoded"}
    parse = parse_ddg_lite if lite else parse_ddg_html
    async with _client(transport) as c:
        key = ("ddg", id(transport), lite)
        if key not in _bing_warm:  # cookie warm-up once (non-blocking on failure)
            _bing_warm.add(key)
            try:
                await c.get(hdr["Referer"], headers={"Sec-Fetch-Site": "none"}, timeout=5)
            except Exception:  # noqa: BLE001
                pass
        r = await c.post(url_post, data={"q": query, "kl": region, "b": ""}, headers=hdr)
        rows = [] if ddg_anomaly(r.text, r.status_code) else parse(r.text, limit)
        if not rows:
            # POST is sometimes answered with the anomaly page (HTTP 202) while GET still returns results
            g = await c.get(url_get, params={"q": query, "kl": region}, headers={"Referer": hdr["Referer"]})
            if ddg_anomaly(g.text, g.status_code):
                if not rows and ddg_anomaly(r.text, r.status_code):
                    raise BotCheck(f"HTTP {r.status_code}/{g.status_code}")
            else:
                rows = parse(g.text, limit)
    return rows


async def p_ddg_html(query, limit, opts, transport):
    return await _ddg("https://html.duckduckgo.com/html/", "https://html.duckduckgo.com/html/", query, limit, opts, transport, False)


async def p_ddg_lite(query, limit, opts, transport):
    return await _ddg("https://lite.duckduckgo.com/lite/", "https://lite.duckduckgo.com/lite/", query, limit, opts, transport, True)


# ---------------- Bing HTML ----------------
def _bing_url(href: str) -> str:
    href = html.unescape(href)
    q = parse_qs(urlsplit(href).query)
    u = (q.get("u") or [""])[0]
    if u.startswith("a1"):
        import base64
        b = u[2:]
        try:
            return base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "replace")
        except Exception:
            return href
    return href


def parse_bing(page: str, limit: int) -> list[dict]:
    out = []
    for chunk in re.split(r'<li class="b_algo\b', page)[1:]:
        chunk = chunk.split('<li class="b_', 1)[0]
        if 'class="b_adSlug' in chunk or "b_ad " in chunk[:200]:
            continue
        m = re.search(r"<h2[^>]*>\s*<a[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", chunk, re.S)
        if not m:
            continue
        url = _bing_url(m.group(1))
        cap = (re.search(r'class="b_lineclamp[^"]*"[^>]*>(.*?)</(?:p|div)>', chunk, re.S)
               or re.search(r'class="b_caption"[^>]*>.*?<p[^>]*>(.*?)</p>', chunk, re.S) or re.search(r"<p[^>]*>(.*?)</p>", chunk, re.S))
        if url.startswith("http") and "bing.com/aclick" not in url and "bing.com/ck/" not in url:
            row = {"title": _clean(m.group(2)), "url": url, "snippet": _clean(cap.group(1)) if cap else ""}
            im = re.search(r'<img[^>]+(?:data-src|src)="(https://[^"]+)"', chunk)
            if im and "bing.com/th" in im.group(1):
                row["image"] = html.unescape(im.group(1))
            out.append(row)
        if len(out) >= limit:
            break
    return out


_EN_WORDS = {"what", "is", "the", "how", "who", "why", "does", "of", "and", "best", "vs", "when", "where", "which"}


def _looks_english(q: str) -> bool:
    if re.search(r"[çğıöşüÇĞİÖŞÜ]", q or ""):
        return False
    words = re.findall(r"[a-zA-Z]+", (q or "").lower())
    return sum(1 for w in words if w in _EN_WORDS) >= 1 and not any(w in _QUESTION_WORDS - _EN_WORDS for w in words)


async def p_bing(query, limit, opts, transport):
    async with _client(transport, BING_HEADERS) as c:
        key = id(transport)
        if key not in _bing_warm:
            try:
                await c.get("https://www.bing.com/?setlang=tr&cc=TR", headers={"Sec-Fetch-Site": "none"})
            except Exception:  # noqa: BLE001
                pass
            _bing_warm.add(key)
        en = _looks_english(query)
        r = await c.get("https://www.bing.com/search", params={"q": query, "setlang": "en" if en else "tr", "cc": "US" if en else "TR",
                                                               "mkt": "en-US" if en else "tr-TR", "form": "QBLH"},
                        headers={"Referer": "https://www.bing.com/"},
                        cookies={"SRCHHPGUSR": "SRCHLANG=tr&ADLT=DEMOTE", "_EDGE_CD": "m=tr-tr&u=tr-tr"})
    if looks_like_bot_check(r.text, r.status_code) and "b_algo" not in r.text:
        raise BotCheck(f"HTTP {r.status_code}")
    r.raise_for_status()
    return parse_bing(r.text, limit)


async def _wiki_open(lang, query, limit, transport):
    async with _client(transport, {"User-Agent": WIKI_UA, "Accept": "application/json"}) as c:
        r = await c.get(f"https://{lang}.wikipedia.org/w/api.php",
                        params={"action": "opensearch", "search": query, "limit": limit, "namespace": 0, "format": "json"})
    r.raise_for_status()
    d = r.json()
    titles, descs, urls = (d + [[], [], []])[1:4] if isinstance(d, list) else ([], [], [])
    return [{"title": t, "url": u, "snippet": ds or ""} for t, ds, u in zip(titles, descs, urls)]


PROVIDERS: dict[str, Provider] = {"brave": p_brave, "tavily": p_tavily, "google": p_google, "searxng": p_searxng,
                                  "ddg_html": p_ddg_html, "ddg_lite": p_ddg_lite, "bing": p_bing,
                                  "ddgs": p_ddgs, "mojeek": p_mojeek, "wikipedia": p_wikipedia}
KEY_FIELDS = {"brave": ["brave_api_key"], "tavily": ["tavily_api_key"], "google": ["google_api_key", "google_cx"], "searxng": ["searxng_url"]}
KEYLESS = ["ddgs", "bing", "ddg_html", "ddg_lite", "mojeek", "wikipedia"]  # ddgs (browser TLS impersonation) first: plain DDG HTML often answers HTTP 202 anomaly
DISPLAY = {"brave": "Brave Search", "tavily": "Tavily", "google": "Google (CSE)", "searxng": "SearXNG", "ddg_html": "DuckDuckGo (HTML)", "ddg_lite": "DuckDuckGo Lite", "bing": "Bing",
           "ddgs": "ddgs (DuckDuckGo ve diğerleri)", "mojeek": "Mojeek", "wikipedia": "Vikipedi"}


def provider_chain(opts: dict) -> list[str]:
    chosen = str(opts.get("provider", "auto") or "auto").lower()
    if chosen == "duckduckgo":  # legacy config value
        chosen = "ddgs"
    chain: list[str] = []
    if chosen in PROVIDERS:
        chain.append(chosen)
    for name, fields in KEY_FIELDS.items():
        if all(opts.get(f) for f in fields):
            chain.append(name)
    chain.extend(KEYLESS)
    seen, out = set(), []
    for n in chain:
        if n in seen:
            continue
        seen.add(n)
        if n in KEY_FIELDS and not all(opts.get(f) for f in KEY_FIELDS[n]):
            continue  # keyed provider without its key: skip
        out.append(n)
    return out


COOLDOWN_SECONDS = 600
_cooldown: dict[str, float] = {}

_QUESTION_WORDS = {"nedir", "nelerdir", "ne", "demek", "kimdir", "nasıl", "nasil", "neden", "niçin", "nicin", "hangi",
                   "mi", "mı", "mu", "mü", "midir", "mıdır", "kaç", "nerede", "what", "is", "who", "how", "why", "does", "do"}


def strip_question(query: str) -> str:
    words = re.findall(r"[\wçğıöşüÇĞİÖŞÜ.+#-]+", query)
    kept = [w for w in words if w.lower() not in _QUESTION_WORDS]
    return " ".join(kept).strip()


_STOP = {"nedir", "neler", "nelerdir", "kimdir", "nasıl", "nasil", "ne", "mi", "mı", "mu", "mü", "hakkında", "hakkinda", "bilgi", "ver",
         "nerede", "nereden", "hangi", "niçin", "neden", "zaman", "kaç", "ile", "ve", "veya", "bir", "bu", "şu", "da", "de", "için",
         "what", "is", "are", "the", "a", "an", "of", "how", "who", "why", "when", "where", "about", "to", "in", "on", "for", "and", "does", "do"}
def _dedupe_key(url: str) -> str:
    p = urlsplit(url)
    return (p.netloc.lower().removeprefix("www.") + p.path.rstrip("/") + ("?" + p.query if p.query else "")).lower()


PROVIDER_TIMEOUT = 12.0  # each provider gets its own short budget


async def _run_chain(query: str, limit: int, opts: dict, transport, partial: dict | None = None) -> tuple[str, list[dict], list[str]]:
    import time
    failures: list[str] = []
    merged: list[dict] = []
    seen: set[str] = set()
    answered: list[str] = []
    now = time.monotonic()
    for name in provider_chain(opts):
        if _cooldown.get(name, 0) > now:
            failures.append(f"{DISPLAY[name]}: beklemede (önceki engel)")
            continue
        try:
            _pt = float(opts.get("provider_timeout", PROVIDER_TIMEOUT))
            rows = await asyncio.wait_for(PROVIDERS[name](query, limit, opts, transport), timeout=_pt)
        except BotCheck as e:
            _cooldown[name] = time.monotonic() + COOLDOWN_SECONDS
            failures.append(f"{DISPLAY[name]}: bot doğrulaması/limit ({e})")
            log.warning("web_search provider=%s bot_check", name)
            continue
        except asyncio.TimeoutError:
            failures.append(f"{DISPLAY[name]}: zaman aşımı ({int(_pt)} sn)")
            log.warning("web_search provider=%s timeout", name)
            continue
        except Exception as e:  # network, parse, quota...
            failures.append(f"{DISPLAY[name]}: {type(e).__name__}" + (f" ({e})" if isinstance(e, SearchError) else ""))
            log.warning("web_search provider=%s error=%s", name, type(e).__name__)
            continue
        rows = [r for r in rows if r.get("url", "").startswith("http")]
        if not rows:
            failures.append(f"{DISPLAY[name]}: sonuç yok")
            continue
        answered.append(name)
        if partial is not None:
            partial["rows"] = list(merged) + [r for r in rows if _dedupe_key(r["url"]) not in seen]
            partial["answered"] = list(answered)
            partial["failures"] = list(failures)
        for r in rows:
            k = _dedupe_key(r["url"])
            if k not in seen:
                seen.add(k)
                merged.append(r)
        # the first provider that returns parsed results answers; the model judges relevance
        if merged:
            break
    if merged:
        label = " + ".join(DISPLAY[n] for n in answered)
        log.info("web_search answered_by=%s query=%r results=%d", ",".join(answered), query, len(merged))
        return label, merged[:limit], failures
    raise SearchError("; ".join(failures) or "sağlayıcı yok")


async def search_with_fallback(query: str, limit: int, opts: dict, transport=None, partial: dict | None = None) -> tuple[str, list[dict], list[str]]:
    """Returns (provider_label, results, failures). Raises SearchError if every provider failed."""
    try:
        return await _run_chain(query, limit, opts, transport, partial)
    except SearchError as first:
        terms = [w for w in re.findall(r"[\wçğıöşüÇĞİÖŞÜ.+#-]+", query) if w.lower() not in _STOP and w.lower() not in _QUESTION_WORDS]
        stripped = " ".join(terms).strip()
        if stripped and len(terms) >= 2 and '"' not in query:
            stripped = '"' + stripped + '"' if len(terms) <= 3 else stripped
        if stripped and stripped.lower() != query.lower() and len(stripped) >= 2:
            try:
                name, rows, failures = await _run_chain(stripped, limit, opts, transport, partial)
                return name, rows, failures + [f"ilk sorgu: {first}"]
            except SearchError as second:
                raise SearchError(f"{first}; sadeleştirilmiş sorgu '{stripped}': {second}") from None
        raise


def _fold(s: str) -> str:
    return re.sub(r"[^a-z0-9çğıöşü]", "", (s or "").casefold().replace("i̇", "i"))


def key_term(query: str) -> str:
    words = [w for w in re.findall(r"[\wçğıöşüÇĞİÖŞÜ.+#-]+", query) if w.lower() not in _STOP and w.lower() not in _QUESTION_WORDS and len(w) >= 3]
    caps = [w for w in words if w[:1].isupper() or any(c.isupper() for c in w[1:])]
    return (caps or words or [""])[0].strip(".")


def _on_topic(rows: list[dict], term: str) -> bool:
    t = _fold(term)
    return bool(t) and sum(1 for x in rows if t in _fold(x.get("title", "") + x.get("url", "") + x.get("snippet", ""))) >= 1


def reformulations(query: str, term: str) -> list[str]:
    out = [term, f'"{term}"', f"{term} nedir", f"{term.lower()}.com", f"what is {term}"]
    return [q for q in out if q.strip() and q.lower() != query.lower()][:4]


async def probe_site(term: str, ctx) -> dict | None:
    """Brand-like single word -> read https://<term>.com (SSRF-safe) and return it as a candidate official site."""
    t = term.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,30}", t):
        return None
    from .url_reader import html_to_text, safe_fetch
    sec = ctx.config.security
    for url in (f"https://{t}.com", f"https://www.{t}.com"):
        try:
            final, ctype, body = await asyncio.wait_for(safe_fetch(
                url, allowed_ports=[443, 80], max_bytes=600_000, timeout=6, max_redirects=4,
                resolver=ctx.services.get("resolver"), transport=ctx.services.get("http_transport"),
                allow_networks=sec.url_reader_allow_networks), timeout=8)
        except Exception:  # noqa: BLE001
            continue
        if "html" not in (ctype or "").lower():
            continue
        title, text = html_to_text(body.decode("utf-8", "replace"))
        if _fold(t) in _fold(title + final + text[:3000]):
            return {"title": (title or final)[:120], "url": final, "snippet": "Olası resmi site. " + " ".join(text.split())[:300]}
    return None


@register_tool
class WebSearchTool(Tool):
    name = "web_search"
    timeout = 75.0  # larger than the sum of per-provider budgets
    description = "İnternette arama yapar; başlık, URL ve kısa özet döndürür. Güncel bilgi gerekince kullan."
    parameters = {"type": "object", "properties": {
        "query": {"type": "string", "description": "Arama sorgusu"},
        "max_results": {"type": "integer", "description": "En fazla sonuç (1-10)"},
    }, "required": ["query"]}
    options_schema = [
        {"name": "provider", "label": "Sağlayıcı", "type": "select", "default": "auto",
         "choices": [["auto", "Otomatik (anahtarlı olanlar, sonra anahtarsız zincir)"], ["ddgs", "ddgs"], ["mojeek", "Mojeek"], ["wikipedia", "Vikipedi"],
                     ["brave", "Brave Search"], ["tavily", "Tavily"], ["google", "Google CSE"], ["searxng", "SearXNG"]]},
        {"name": "brave_api_key", "label": "Brave Search API anahtarı", "type": "secret"},
        {"name": "tavily_api_key", "label": "Tavily API anahtarı", "type": "secret"},
        {"name": "google_api_key", "label": "Google API anahtarı", "type": "secret"},
        {"name": "google_cx", "label": "Google arama motoru kimliği (cx)", "type": "text"},
        {"name": "searxng_url", "label": "SearXNG adresi", "type": "text"},
        {"name": "region", "label": "Bölge (ddgs)", "type": "text", "default": "tr-tr"},
        {"name": "max_results", "label": "En fazla sonuç", "type": "text", "default": "5"},
    ]

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        from ..toolselect import clean_query
        raw_q = str(args.get("query") or "").strip()
        query = clean_query(raw_q)
        if not query:
            return ToolResult(content="Hata: sorgu boş.", is_error=True)
        from ..toolselect import is_vague_query
        if is_vague_query(query):
            return ToolResult(content="Hata: Sorgu çok belirsiz; görseldeki/konudaki anahtar kelimeleri kullan (ör. görünen ürün, uygulama ya da marka adı).", is_error=True)
        try:
            limit = max(1, min(int(args.get("max_results") or ctx.options.get("max_results", 5)), 10))
        except (TypeError, ValueError):
            limit = 5
        partial: dict = {}
        budget = float((ctx.options or {}).get("budget_seconds", 60))
        try:
            name, rows, failures = await asyncio.wait_for(
                search_with_fallback(query, limit, ctx.options or {}, ctx.services.get("http_transport"), partial), timeout=budget)
        except (asyncio.TimeoutError, asyncio.CancelledError) as e:
            rows = partial.get("rows") or []
            fails = "; ".join(partial.get("failures") or []) or "sağlayıcılar süre içinde yanıt vermedi"
            if isinstance(e, asyncio.CancelledError) and not rows:
                raise
            if rows:
                lines = [f"Arama sağlayıcısı: {', '.join(DISPLAY.get(n, n) for n in partial.get('answered') or []) or '-'}",
                         f"Not: arama süre sınırına ({int(budget)} sn) ulaştı; kısmi sonuçlar gösteriliyor. Başarısız/atlanan sağlayıcılar: {fails}"]
                lines += [f"{i}. {x['title']}\n   URL: {x['url']}\n   {x.get('snippet', '')}" for i, x in enumerate(rows, 1)]
                return ToolResult(content="\n".join(lines), sources=[Source(url=x["url"], title=x["title"], tool=self.name) for x in rows])
            return ToolResult(content=f"Hata: arama süre sınırına ({int(budget)} sn) ulaştı ve sonuç alınamadı. Başarısız sağlayıcılar: {fails}",
                              is_error=True)
        except SearchError as e:
            return ToolResult(content=f"Hata: hiçbir arama sağlayıcısı sonuç veremedi. {e}", is_error=True)
        tried, note = [query], ""
        term = key_term(query)
        if term and not _on_topic(rows, term):
            for q2 in reformulations(query, term):
                if q2 in tried:
                    continue
                tried.append(q2)
                try:
                    n2, r2, _ = await _run_chain(q2, limit, ctx.options or {}, ctx.services.get("http_transport"))
                except SearchError:
                    continue
                if _on_topic(r2, term):
                    name, rows = n2 + f" (sorgu: {q2})", r2
                    break
            site = await probe_site(term, ctx)
            if site and site["url"] not in {x["url"] for x in rows}:
                rows = [site] + rows
            note = "İlk sonuçlar konu dışıydı; denenen sorgular: " + ", ".join(tried) + (f"; resmi site adayı okundu: {site['url']}" if site else "")
        if any(x.get("image") for x in rows):
            from .imgcheck import validate_images
            ok = await validate_images([x["image"] for x in rows if x.get("image")], ctx.services, ctx.config, cap=8)
            for x in rows:
                if x.get("image") and not ok.get(x["image"]):
                    x.pop("image", None)
        lines = [f"Arama sağlayıcısı: {name}"] + ([f"Sorgu: {query}"] if query != raw_q else []) + ([note] if note else [])
        if failures:
            lines.append("Atlanan sağlayıcılar: " + "; ".join(f[:90] for f in failures[:6]))
        lines += [f"{i}. {x['title']}\n   URL: {x['url']}\n   {x['snippet']}" + (f"\n   Görsel: {x['image']}" if x.get("image") else "")
                  for i, x in enumerate(rows, 1)]
        return ToolResult(content="\n".join(lines), sources=[Source(url=x["url"], title=x["title"], tool=self.name) for x in rows])
