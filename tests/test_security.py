import ipaddress

import pytest

from tilvar.agent import Agent
from tilvar.auth import LOCAL_PRINCIPAL, Principal, RateLimiter, can_use_tool, is_local_address
from tilvar.backends.registry import ModelRegistry
from tilvar.logging_setup import redact, register_secrets
from tilvar.tools import ToolContext, ToolRegistry
from tilvar.tools.calculator import CalcError, safe_eval
from tilvar.tools.ssrf import SSRFError, check_url_syntax, ip_is_public, resolve_public
from tilvar.tools.url_reader import UrlReaderTool

from .conftest import make_config


# ---------- permissions ----------
def test_can_use_tool_rules():
    star = Principal(kind="api_key", name="a", allowed_tools=["*"])
    only = Principal(kind="api_key", name="b", allowed_tools=["calculator"])
    sens = Principal(kind="api_key", name="c", allowed_tools=["personal_notes"])
    assert can_use_tool(LOCAL_PRINCIPAL, "personal_notes", True)
    assert can_use_tool(star, "web_search", False)
    assert not can_use_tool(star, "personal_notes", True)          # * never grants sensitive tools
    assert can_use_tool(only, "calculator", False) and not can_use_tool(only, "web_search", False)
    assert not can_use_tool(sens, "personal_notes", True)          # global switch off
    assert can_use_tool(sens, "personal_notes", True, allow_sensitive_for_keys=True)


def test_agent_tool_filtering(tmp_path):
    cfg = make_config(tmp_path)
    agent = Agent(lambda: cfg, ModelRegistry(lambda: cfg), ToolRegistry())
    ext = Principal(kind="api_key", name="x", allowed_tools=["*"])
    assert "personal_notes" in agent.server_tools_for(LOCAL_PRINCIPAL)
    assert "personal_notes" not in agent.server_tools_for(ext)
    assert "calculator" in agent.server_tools_for(ext)
    cfg.tools["calculator"] = cfg.tool_settings("calculator").model_copy(update={"enabled": False})
    assert "calculator" not in agent.server_tools_for(LOCAL_PRINCIPAL)
    assert set(agent.server_tools_for(ext, ["web_search"])) == {"web_search"}


def test_is_local_address():
    nets = ["127.0.0.1/32", "::1/128"]
    assert is_local_address("127.0.0.1", nets) and is_local_address("::1", nets)
    assert is_local_address("::ffff:127.0.0.1", nets)
    assert not is_local_address("192.168.1.5", nets) and not is_local_address("testclient", nets)


# ---------- rate limiting ----------
def test_rate_limiter_window():
    t = [0.0]
    rl = RateLimiter(60, clock=lambda: t[0])
    assert all(rl.check("k", 3)[0] for _ in range(3))
    ok, retry = rl.check("k", 3)
    assert not ok and 59 <= retry <= 60
    assert rl.check("other", 3)[0]  # per key
    t[0] = 61
    assert rl.check("k", 3)[0]
    assert rl.check("k", 0)[0]  # 0 = unlimited


# ---------- SSRF ----------
@pytest.mark.parametrize("ip", ["127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.0.10", "169.254.169.254", "0.0.0.0",
                                "100.64.0.1", "224.0.0.1", "255.255.255.255", "::1", "fe80::1", "fc00::1", "::",
                                "::ffff:10.0.0.1", "::ffff:127.0.0.1", "2002:7f00:1::", "64:ff9b::a00:1", "ff02::1", "198.18.0.1"])
def test_private_ips_blocked(ip):
    assert not ip_is_public(ipaddress.ip_address(ip))


@pytest.mark.parametrize("ip", ["8.8.8.8", "1.1.1.1", "2606:4700:4700::1111"])
def test_public_ips_allowed(ip):
    assert ip_is_public(ipaddress.ip_address(ip))


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x.com", "http://localhost/", "http://foo.local/",
                                 "http://user:pw@example.com/", "http://example.com:22/", "gopher://x"])
def test_bad_urls(url):
    with pytest.raises(SSRFError):
        check_url_syntax(url, [80, 443])


async def test_dns_resolution_checked():
    async def evil(host):
        return ["93.184.216.34", "10.0.0.5"]  # one private answer is enough to block
    with pytest.raises(SSRFError):
        await resolve_public("evil.example", 80, evil)
    async def good(host):
        return ["93.184.216.34"]
    assert await resolve_public("ok.example", 80, good) == ["93.184.216.34"]
    with pytest.raises(SSRFError):
        await resolve_public("[::1]", 80)
    with pytest.raises(SSRFError):
        await resolve_public("127.0.0.1", 80)


async def test_url_reader_redirect_to_internal_blocked(tmp_path):
    import httpx
    seen = []

    def handler(request: httpx.Request):
        seen.append(str(request.url))
        if request.headers["host"] == "public.example":
            return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data"})
        return httpx.Response(200, text="SECRET")

    async def resolver(host):
        return {"public.example": ["93.184.216.34"], "ok.example": ["93.184.216.35"]}.get(host, ["10.0.0.1"])

    cfg = make_config(tmp_path)
    ctx = ToolContext(principal=LOCAL_PRINCIPAL, config=cfg, services={"resolver": resolver,
                                                                       "http_transport": httpx.MockTransport(handler)})
    res = await UrlReaderTool().run({"url": "http://public.example/a"}, ctx)
    assert res.is_error and "engellendi" in res.content
    assert len(seen) == 1 and "93.184.216.34" in seen[0]  # connected to the pinned, validated IP

    def html_handler(request):
        return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"},
                              text="<html><head><title>Başlık</title><script>x=1</" "script></head><body><p>Merhaba</p></body></html>")
    ctx.services["http_transport"] = httpx.MockTransport(html_handler)
    res = await UrlReaderTool().run({"url": "http://ok.example/"}, ctx)
    assert not res.is_error and "Merhaba" in res.content and "x=1" not in res.content
    assert res.sources[0].title == "Başlık" and res.sources[0].url == "http://ok.example/"


# ---------- calculator & redaction ----------
def test_calculator_safe():
    assert safe_eval("2^10") == 1024 and safe_eval("3 x 4") == 12 and abs(safe_eval("sqrt(16)+pi") - 7.14159) < 1e-4
    for bad in ["__import__('os')", "().__class__", "open('x')", "9**99999", "factorial(10000)", "1/0", "a+1"]:
        with pytest.raises(CalcError):
            safe_eval(bad)


def test_redaction():
    register_secrets(["supersecretmcpvalue"])
    s = redact("key=tlv_abcdefghijklmnop Authorization: Bearer sk-12345678abcd env=supersecretmcpvalue api_key: hunter22")
    assert "tlv_abcdefghijklmnop" not in s and "sk-12345678abcd" not in s and "supersecretmcpvalue" not in s
    assert "hunter22" not in s
