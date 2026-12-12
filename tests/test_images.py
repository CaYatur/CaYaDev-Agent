import asyncio

import httpx

from tilvar.api_img import sniff
from tilvar.auth import LOCAL_PRINCIPAL
from tilvar.prompts import build_system_prompt
from tilvar.tools.base import ToolContext
from tilvar.tools.image_search import ImageSearchTool, parse_bing_images
from tilvar.tools.url_reader import UrlReaderTool, page_images
from tilvar.tools.web_search import parse_bing

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64

PAGE = """<html><head><title>Ürün</title><meta property="og:image" content="/img/hero.jpg">
<meta name="twitter:image" content="https://cdn.example.com/tw.png"></head><body>
<img src="/static/logo.svg"><img src="https://cdn.example.com/p1.jpg" alt="Ön görünüm">
<img src="data:image/png;base64,AAA"><img src="/spacer.gif"><img src="/i/tiny.png" width="16" height="16">
<img data-src="/i/p2.webp" alt="Yan"><p>Metin</p></body></html>"""


def test_page_images_og_first_and_filtered():
    imgs = page_images(PAGE, "https://shop.example.com/urun/1")
    urls = [u for u, _ in imgs]
    assert urls[0] == "https://shop.example.com/img/hero.jpg" and urls[1] == "https://cdn.example.com/tw.png"
    assert "https://cdn.example.com/p1.jpg" in urls and "https://shop.example.com/i/p2.webp" in urls
    assert not any(("logo" in u or "spacer" in u or "tiny" in u or u.startswith("data:")) for u in urls)
    assert ("https://cdn.example.com/p1.jpg", "Ön görünüm") in imgs


def _ctx(cfg, handler):
    async def resolver(host):
        return ["93.184.216.34"]
    return ToolContext(principal=LOCAL_PRINCIPAL, config=cfg, services={"resolver": resolver, "http_transport": httpx.MockTransport(handler)})


def test_url_reader_lists_images(config, monkeypatch):
    from tilvar.tools import imgcheck

    async def ok(urls, services, cfg, cap=8):
        return {u: True for u in urls}
    monkeypatch.setattr(imgcheck, "validate_images", ok)
    ctx = _ctx(config, lambda r: httpx.Response(200, text=PAGE, headers={"content-type": "text/html; charset=utf-8"}))
    res = asyncio.run(UrlReaderTool().run({"url": "https://shop.example.com/urun/1"}, ctx))
    assert "Sayfadaki görseller" in res.content and "https://shop.example.com/img/hero.jpg" in res.content


def test_parse_bing_images_and_thumbs():
    page = '<a class="iusc" m="{&quot;murl&quot;:&quot;https://x.com/a.jpg&quot;,&quot;turl&quot;:&quot;https://tse1.mm.bing.net/th?id=1&quot;,&quot;purl&quot;:&quot;https://x.com/p&quot;,&quot;t&quot;:&quot;Başlık&quot;}">'
    rows = parse_bing_images(page * 2, 5)
    assert rows == [{"title": "Başlık", "image": "https://x.com/a.jpg", "thumb": "https://tse1.mm.bing.net/th?id=1", "page": "https://x.com/p"}]
    algo = '<li class="b_algo"><h2><a href="https://e.com/x">E</a></h2><img class="rms_img" src="https://www.bing.com/th?id=OIP.1&amp;w=80"><p>snip</p></li>'
    assert parse_bing(algo, 3)[0]["image"] == "https://www.bing.com/th?id=OIP.1&w=80"


def test_image_search_tool_output(config, monkeypatch):
    from tilvar.tools import image_search as m

    async def fake(q, limit, opts, tr):
        return [{"title": "Kulaklık", "image": "https://x.com/k.jpg", "thumb": "", "page": "https://x.com/urun"}]
    monkeypatch.setattr(m, "img_ddgs", fake)
    from tilvar.tools import imgcheck

    async def ok(urls, services, cfg, cap=8):
        return {u: True for u in urls}
    monkeypatch.setattr(imgcheck, "validate_images", ok)
    res = asyncio.run(ImageSearchTool().run({"query": "kulaklık"}, ToolContext(principal=LOCAL_PRINCIPAL, config=config, services={})))
    assert "Görsel: https://x.com/k.jpg" in res.content and "![açıklama](Görsel URL)" in res.content


def test_prompt_image_rule():
    p = build_system_prompt("X", [("image_search", "Görsel arar.", "builtin")])
    assert "URL uydurma" in p


def test_sniff():
    assert sniff(PNG) == "image/png" and sniff(b"<svg xmlns=") is None and sniff(b"<html>") is None


def test_img_proxy(client, monkeypatch):
    from tilvar import api_img

    async def fake_fetch(url, **kw):
        if "svg" in url:
            return url, "image/svg+xml", b"<svg onload=alert(1)>"
        return url, "image/png", PNG
    monkeypatch.setattr(api_img, "safe_fetch", fake_fetch)
    r = client.get("/ui/api/img", params={"u": "https://cdn.example.com/a.png"})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and "default-src 'none'" in r.headers["content-security-policy"]
    assert client.get("/ui/api/img", params={"u": "https://cdn.example.com/a.svg"}).status_code == 415
    assert client.get("/ui/api/img", params={"u": "file:///etc/passwd"}).status_code == 400
    assert client.get("/ui/api/img", params={"u": "https://cdn.example.com/a.png"}, headers={"sec-fetch-site": "cross-site"}).status_code == 403


def test_img_proxy_remote_refused(remote_client):
    assert remote_client.get("/ui/api/img", params={"u": "https://cdn.example.com/a.png"}).status_code == 403
