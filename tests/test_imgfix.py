import asyncio

from tilvar.tools import imgcheck
from tilvar.tools.imgcheck import drop_urls, fix_answer_images, image_urls_in_result
from tilvar.tools.url_reader import _largest_srcset, page_images

FULL = "https://cayadev.com/product-assets/cayadev-soundvisualizer/efd325e36db1/assets/img/g-pathviz-480.webp"


def test_srcset_largest_and_picture():
    assert _largest_srcset("/a-480.webp 480w, /a-800.webp 800w") == "/a-800.webp"
    html = ('<picture><source type="image/avif" srcset="/p-1280.avif 1280w"><source srcset="/p-640.webp 640w, /p-1280.webp 1280w">'
            '<img src="/p-640.webp" alt="Poster"></picture><img data-src="/rel/lazy.jpg" alt="L">'
            '<img src="/_next/image?url=%2Fphotos%2Fa.jpg&w=640&q=75" alt="N">')
    urls = [u for u, _ in page_images(html, "https://x.com/product/en", 10)]
    assert "https://x.com/p-1280.webp" in urls and "https://x.com/rel/lazy.jpg" in urls and "https://x.com/photos/a.jpg" in urls
    assert not any(u.endswith(".avif") for u in urls)


def test_image_urls_in_result():
    txt = "Başlık: x\n\nSayfadaki görseller (yanıtta ![açıklama](URL) ile gösterilebilir):\n- " + FULL + "  (Drawn Path)\n- https://a.com/b.png"
    assert image_urls_in_result("url_reader", txt) == [FULL, "https://a.com/b.png"]
    assert image_urls_in_result("image_search", "1. T\n   Görsel: https://a.com/i.jpg\n   Sayfa: https://a.com/p") == ["https://a.com/i.jpg"]
    d = drop_urls("1. T\n   Görsel: https://a.com/bad.jpg\n   Sayfa: https://a.com/p\n2. U\n   Görsel: https://a.com/ok.jpg", {"https://a.com/bad.jpg"})
    assert "bad" not in d and "ok.jpg" in d and "https://a.com/p" not in d


def test_fix_answer_images_never_removes_or_replaces():
    ans = "Bak:\n![Drawn Path](https://cayadev.com/product-assets/cayadev-soundvisualizer/efd325e36db1/assets)\n![ok](" + FULL + ")\n![uydurma](https://evil.example/x.png)"
    assert fix_answer_images(ans, [FULL]) == ans  # truncated / unknown links stay exactly as written


def test_relative_image_resolved_only_with_known_page():
    ans = "![a](img/logo.png) ![b](https://x.com/b.png)"
    assert fix_answer_images(ans, []) == ans
    out = fix_answer_images(ans, ["https://cayadev.com/product/x/en"])
    assert "https://cayadev.com/product/x/img/logo.png" in out and "https://x.com/b.png" in out


def test_validate_images(config, monkeypatch):
    async def fake(url, services, cfg, timeout=5.0):
        return "good" in url
    monkeypatch.setattr(imgcheck, "check_image", fake)
    res = asyncio.run(imgcheck.validate_images(["https://a.com/good.png", "https://a.com/bad.png"], {}, config))
    assert res == {"https://a.com/good.png": True, "https://a.com/bad.png": False}
