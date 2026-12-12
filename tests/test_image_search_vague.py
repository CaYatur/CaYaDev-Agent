import asyncio

from tilvar.auth import LOCAL_PRINCIPAL
from tilvar.prompts import build_system_prompt
from tilvar.tools.base import ToolContext
from tilvar.tools.web_search import WebSearchTool
from tilvar.toolselect import is_vague_query, needs_search

from .test_agent import collect, make_agent
from tilvar.agent import AgentRequest

IMG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAAAABJRU5ErkJggg=="


def test_vague_and_image_questions_do_not_force_search():
    assert needs_search("bu ne mesela? bu uygulamalara nereden erişim") is None
    assert needs_search("bu nedir") is None and needs_search("what is this?") is None
    assert needs_search("CaYaDev nedir") == "force"
    assert is_vague_query("bu ne mesela") and not is_vague_query("SoundVisualizer nedir")


def test_web_search_vague_query_returns_hint(config):
    res = asyncio.run(WebSearchTool().run({"query": "bu ne mesela"}, ToolContext(principal=LOCAL_PRINCIPAL, config=config, services={})))
    assert res.is_error and "Sorgu çok belirsiz" in res.content


def test_no_auto_search_when_image_attached(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "Bu SoundVisualizer."}])
    agent.config.agent.auto_search = "force"
    msg = {"role": "user", "content": [{"type": "text", "text": "bu ne mesela? bu uygulamalara nereden erişim"},
                                       {"type": "image_url", "image_url": {"url": IMG}}]}
    evs = asyncio.run(collect(agent, AgentRequest(messages=[msg], project_local=True)))
    assert not [e for e in evs if e["type"] == "tool_call" and str(e["id"]).startswith("auto_")]


def test_vision_prompt_image_rule():
    assert "'bu ne'" in build_system_prompt("X", [("web_search", "Arar.", "builtin")], vision=True)
