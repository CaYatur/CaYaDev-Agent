import asyncio

from tilvar.auth import LOCAL_PRINCIPAL
from tilvar.tools import web_search as ws
from tilvar.tools.base import ToolContext
from tilvar.toolselect import clean_query, search_query

MSG = "Cayadev nedir? Neyi amaçlar, ne işe yarar? Kısa ve kaynaklı bilgi ver."


def test_search_query_extracts_subject():
    assert search_query(MSG) == "Cayadev"
    assert search_query("[Yazar botundan mesaj] " + MSG) == "Cayadev"
    assert search_query("CaYaDev SoundVisualizer tüm özellikleri listesi") == "CaYaDev SoundVisualizer tüm özellikleri listesi"
    assert search_query("Rust ownership nasıl çalışır?") == "Rust ownership nasıl çalışır"


def test_clean_query_caps_and_strips_header():
    q = clean_query("[Yazar botundan mesaj] " + " ".join(f"k{i}" for i in range(30)))
    assert not q.startswith("[") and len(q.split()) == 12 and len(q) <= 120


def test_history_has_no_sender_header():
    from tilvar.api_ui import _history_for_model
    rows = [{"id": 1, "role": "user", "content": "Cayadev nedir?", "meta": {"from_name": "Yazar"}, "tool_calls": None}]
    assert _history_for_model(rows)[0]["content"] == "Cayadev nedir?"


def test_off_topic_results_trigger_reformulation_and_site_probe(config, monkeypatch):
    calls = []

    async def chain(q, limit, opts, tr, partial=None):
        calls.append(q)
        if q.lower() in ("cayadev", '"cayadev"'):
            return "bing", [{"title": "CaYaDev - Ana sayfa", "url": "https://cayadev.com/", "snippet": "CaYaDev"}], []
        return "bing", [{"title": "Sprunki oyunu", "url": "https://sprunki.example/", "snippet": "oyun"}], []

    async def probe(term, ctx):
        return {"title": "CaYaDev", "url": "https://cayadev.com/", "snippet": "Olası resmi site."}
    monkeypatch.setattr(ws, "_run_chain", chain)
    monkeypatch.setattr(ws, "probe_site", probe)
    ctx = ToolContext(principal=LOCAL_PRINCIPAL, config=config, services={})
    res = asyncio.run(ws.WebSearchTool().run({"query": "[Yazar botundan mesaj] Cayadev nedir? Neyi amaçlar"}, ctx))
    assert calls[0].startswith("Cayadev nedir") and "Cayadev" in calls[1:]
    assert "cayadev.com" in res.content and "konu dışıydı" in res.content and "[Yazar" not in res.content


def test_on_topic_results_no_retry(config, monkeypatch):
    calls = []

    async def chain(q, limit, opts, tr, partial=None):
        calls.append(q)
        return "ddgs", [{"title": "Rust ownership", "url": "https://doc.rust-lang.org", "snippet": "x"}], []
    monkeypatch.setattr(ws, "_run_chain", chain)
    res = asyncio.run(ws.WebSearchTool().run({"query": "Rust ownership"}, ToolContext(principal=LOCAL_PRINCIPAL, config=config, services={})))
    assert calls == ["Rust ownership"] and "konu dışı" not in res.content


def test_bot_prompt_has_research_rule_and_sender(tmp_path):
    from tilvar.bots import RESEARCH_RULE
    assert "url_reader" in RESEARCH_RULE and "uydurma" in RESEARCH_RULE
