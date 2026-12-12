import asyncio

from tilvar.tools import web_search as ws
from tilvar.tools.base import ToolContext

from .conftest import make_config


async def test_slow_provider_times_out_individually_and_next_answers(monkeypatch):
    async def slow(q, limit, opts, tr):
        await asyncio.sleep(5)
        return []

    async def good(q, limit, opts, tr):
        return [{"title": "CaYaDev SoundVisualizer", "url": "https://cayadev.com/x", "snippet": "s"}]
    monkeypatch.setattr(ws, "provider_chain", lambda opts: ["ddgs", "bing"])
    monkeypatch.setitem(ws.PROVIDERS, "ddgs", slow)
    monkeypatch.setitem(ws.PROVIDERS, "bing", good)
    monkeypatch.setattr(ws, "PROVIDER_TIMEOUT", 0.2)
    t0 = asyncio.get_running_loop().time()
    name, rows, failures = await ws._run_chain("CaYaDev SoundVisualizer", 5, {}, None)
    assert rows and asyncio.get_running_loop().time() - t0 < 3
    assert any("zaman aşımı" in f for f in failures)


async def test_budget_returns_partial_results_not_bare_timeout(tmp_path, monkeypatch):
    async def chain(q, limit, opts, tr, partial=None):
        partial["rows"] = [{"title": "Kısmi", "url": "https://cayadev.com/p", "snippet": ""}]
        partial["answered"] = ["bing"]
        partial["failures"] = ["DuckDuckGo: zaman aşımı"]
        await asyncio.sleep(5)
    monkeypatch.setattr(ws, "search_with_fallback", chain)
    cfg = make_config(tmp_path)
    res = await ws.WebSearchTool().run({"query": "CaYaDev SoundVisualizer"}, ToolContext(principal=None, config=cfg, options={"budget_seconds": 0.3}))
    assert not res.is_error and "Kısmi" in res.content and "kısmi sonuçlar" in res.content and "zaman aşımı" in res.content
    assert ws.WebSearchTool.timeout > 60


def test_custom_select_replaces_native():
    js = open("tilvar/static/app.js", encoding="utf-8").read()
    assert "cselEnhance" in js and "Ayarlardaki varsayılanı kullan" in js and "Her komuttan önce sor" in js
