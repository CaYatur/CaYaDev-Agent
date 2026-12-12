
from pathlib import Path

from tilvar.tools.web_search import (ddg_anomaly, parse_bing, parse_ddg_html, parse_ddg_lite, provider_chain,
                                     strip_question)

FX = Path(__file__).parent / "fixtures"


def _read(name):
    return (FX / name).read_text(encoding="utf-8", errors="replace")


def test_parse_ddg_html_decodes_uddg():
    rows = parse_ddg_html(_read("ddg_html_ok.html"), 5)
    assert len(rows) >= 3
    assert rows[0]["url"] == "https://tr.wikipedia.org/wiki/Python"
    assert all("uddg=" not in r["url"] for r in rows)
    assert rows[0]["snippet"]


def test_ddg_anomaly_page_detected():
    page = _read("ddg_html.html")
    assert ddg_anomaly(page, 202)
    assert parse_ddg_html(page, 5) == []


def test_parse_ddg_lite():
    rows = parse_ddg_lite(_read("ddg_lite.html"), 5)
    assert rows[0]["url"] == "https://cayadev.com/project/cayadev-sound-visualizer"
    assert "OBS" in rows[0]["snippet"]


def test_parse_bing_decodes_redirect():
    rows = parse_bing(_read("bing.html"), 5)
    assert len(rows) >= 3
    assert rows[0]["url"].startswith("https://cayadev.com/")
    assert all("bing.com/ck" not in r["url"] for r in rows)


def test_ads_skipped():
    page = ('<a class="result__a" href="//duckduckgo.com/y.js?ad_provider=x&u=1">Ad</a>'
            '<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2F">Ok</a>')
    rows = parse_ddg_html(page, 5)
    assert [r["url"] for r in rows] == ["https://example.com/"]


def test_chain_order_and_keyed_first():
    assert provider_chain({})[:4] == ["ddgs", "bing", "ddg_html", "ddg_lite"]
    assert provider_chain({"brave_api_key": "k"})[0] == "brave"


def test_strip_question_words():
    assert strip_question("CaYaDev soundvisualizer nedir") == "CaYaDev soundvisualizer"
    assert strip_question("python") == "python"
