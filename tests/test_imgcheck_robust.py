import asyncio

import httpx

from tilvar.tools import imgcheck

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def run(cfg, handler, url):
    imgcheck._CACHE.clear()

    async def resolver(host):
        import socket
        if host == "nx.invalid":
            raise socket.gaierror("nodename nor servname provided")
        return ["93.184.216.34"]
    return asyncio.run(imgcheck.check_image_status(url, {"resolver": resolver, "http_transport": httpx.MockTransport(handler)}, cfg))


def test_head_rejecting_and_odd_content_type(config):
    def h(req):
        if req.method == "HEAD":
            return httpx.Response(405)
        assert "Chrome" in req.headers.get("user-agent", "") and req.headers.get("referer")
        return httpx.Response(206, content=PNG, headers={"content-type": "application/octet-stream"})
    assert run(config, h, "https://cdn.example.com/a.png") == "ok"

    def h2(req):
        return httpx.Response(200, content=PNG, headers={"content-type": "text/plain"})
    assert run(config, h2, "https://cdn.example.com/b.png") == "ok"


def test_403_is_uncertain_404_is_bad(config):
    assert run(config, lambda r: httpx.Response(403, text="forbidden"), "https://cdn.example.com/c.jpg") == "uncertain"
    assert run(config, lambda r: httpx.Response(404), "https://cdn.example.com/d.jpg") == "bad"
    assert run(config, lambda r: httpx.Response(200, text="<!doctype html><html>nope</html>", headers={"content-type": "text/html"}),
               "https://cdn.example.com/e.jpg") == "bad"


def test_timeout_retry_then_uncertain(config):
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
    assert run(config, h, "https://cdn.example.com/f.png") == "ok" and calls["n"] == 2

    def h2(req):
        raise httpx.ReadTimeout("slow")
    assert run(config, h2, "https://cdn.example.com/g.png") == "uncertain"


def test_dns_failure_is_bad(config):
    assert run(config, lambda r: httpx.Response(200, content=PNG), "https://nx.invalid/a.png") == "bad"
