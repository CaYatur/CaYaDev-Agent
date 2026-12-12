import asyncio
import json

import pytest

from tilvar.agent import Agent, AgentRequest, AgentTimeout
from tilvar.auth import LOCAL_PRINCIPAL, Principal
from tilvar.backends.mock import ScriptedBackend
from tilvar.backends.registry import ModelRegistry
from tilvar.tools import Tool, ToolRegistry, ToolResult
from tilvar.types import Source, ToolsNotSupported

from .conftest import make_config

EXT = Principal(kind="api_key", name="dis", key_id="k1", allowed_tools=["*"])


def call(name, args, cid=None):
    return {"id": cid or f"c_{name}", "function": {"name": name, "arguments": json.dumps(args)}}


def make_agent(tmp_path, turns, **agent_kw):
    cfg = make_config(tmp_path)
    for k, v in agent_kw.items():
        setattr(cfg.agent, k, v)
    models = ModelRegistry(lambda: cfg)
    backend = ScriptedBackend(turns)
    models.set_backend("mock", backend)
    return Agent(lambda: cfg, models, ToolRegistry(), services={}), backend


async def collect(agent, req, principal=LOCAL_PRINCIPAL):
    return [ev async for ev in agent.run(req, principal)]


async def test_plain_answer_streams_and_adds_system_prompt(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "Merhaba dünya"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "selam"}]))
    assert "".join(e["text"] for e in evs if e["type"] == "delta") == "Merhaba dünya"
    final = evs[-1]
    assert final["type"] == "final" and final["finish_reason"] == "stop" and final["content"] == "Merhaba dünya"
    sys = be.requests[0]["messages"][0]
    assert sys["role"] == "system" and "bilmiyorum" in sys["content"].lower()


async def test_server_tool_loop(tmp_path):
    agent, be = make_agent(tmp_path, [
        {"tool_calls": [call("calculator", {"expression": "6*7"})]},
        {"content": "Sonuç 42."},
    ])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7?"}]))
    res = [e for e in evs if e["type"] == "tool_result"][0]
    assert res["name"] == "calculator" and "42" in res["content"] and not res["is_error"]
    assert evs[-1]["content"] == "Sonuç 42." and evs[-1]["steps"] == 2
    second = be.requests[1]["messages"]
    assert second[-1]["role"] == "tool" and second[-2]["tool_calls"][0]["function"]["name"] == "calculator"


async def test_step_limit_forces_final_answer_without_tools(tmp_path):
    turns = [{"tool_calls": [call("datetime", {}, f"c{i}")]} for i in range(3)] + [{"content": "Bitti"}]
    agent, be = make_agent(tmp_path, turns, max_steps=3)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert evs[-1]["content"] == "Bitti"
    assert len(be.requests) == 4 and be.requests[3]["tools"] is None
    assert "sınır" in be.requests[3]["messages"][-1]["content"]


async def test_timeout(tmp_path):
    agent, _ = make_agent(tmp_path, [{"sleep": 1, "content": "geç"}], timeout_seconds=0.2)
    # v23: a timeout no longer kills the run with an error; it ends with a (possibly partial) final answer
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert evs[-1]["type"] == "final"


async def test_unknown_tool_and_bad_json_reported_to_model(tmp_path):
    agent, be = make_agent(tmp_path, [
        {"tool_calls": [call("yok_boyle", {}), {"id": "b", "function": {"name": "calculator", "arguments": "{bozuk"}}]},
        {"content": "ok"},
    ])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    errs = [e for e in evs if e["type"] == "tool_result"]
    assert all(e["is_error"] for e in errs) and len(errs) == 2


async def test_client_tool_returned_not_executed(tmp_path):
    ct = {"type": "function", "function": {"name": "get_weather", "parameters": {"type": "object", "properties": {}}}}
    agent, be = make_agent(tmp_path, [{"tool_calls": [call("get_weather", {"city": "İzmir"})]}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "hava?"}], client_tools=[ct]), EXT)
    final = evs[-1]
    assert final["finish_reason"] == "tool_calls" and final["tool_calls"][0]["function"]["name"] == "get_weather"
    assert not [e for e in evs if e["type"] == "tool_result"]
    offered = {t["function"]["name"] for t in be.requests[0]["tools"]}
    assert "get_weather" in offered and "calculator" in offered


async def test_mixed_server_and_client_tools_with_followup(tmp_path):
    ct = {"type": "function", "function": {"name": "crm_lookup", "parameters": {"type": "object", "properties": {}}}}
    agent, be = make_agent(tmp_path, [
        {"tool_calls": [call("calculator", {"expression": "2+3"}, "s1"), call("crm_lookup", {"id": 7}, "k1")]},
        {"content": "Toplam 5, müşteri Ayşe."},
    ])
    msgs = [{"role": "user", "content": "hem hesapla hem müşteri"}]
    evs = await collect(agent, AgentRequest(messages=msgs, client_tools=[ct]), EXT)
    final = evs[-1]
    # server tool executed, only the client call is returned
    assert [e["name"] for e in evs if e["type"] == "tool_result"] == ["calculator"]
    assert [c["id"] for c in final["tool_calls"]] == ["k1"]
    # follow-up from the client: hidden server call/result is re-inserted
    follow = msgs + [{"role": "assistant", "content": None, "tool_calls": final["tool_calls"]},
                     {"role": "tool", "tool_call_id": "k1", "content": "Ayşe"}]
    evs2 = await collect(agent, AgentRequest(messages=follow, client_tools=[ct]), EXT)
    assert evs2[-1]["content"] == "Toplam 5, müşteri Ayşe."
    sent = be.requests[1]["messages"]
    roles = [m["role"] for m in sent]
    assert roles == ["system", "user", "assistant", "tool", "tool"]
    assert {tc["id"] for tc in sent[2]["tool_calls"]} == {"s1", "k1"}
    assert sent[3]["tool_call_id"] == "s1" and "5" in sent[3]["content"]
    # another principal cannot use the cached hidden steps
    other = Principal(kind="api_key", name="baska", key_id="k2", allowed_tools=["*"])
    be.turns.append({"content": "x"})
    await collect(agent, AgentRequest(messages=follow, client_tools=[ct]), other)
    assert [m["role"] for m in be.requests[2]["messages"]] == ["system", "user", "assistant", "tool"]


async def test_client_tool_overrides_server_tool_name(tmp_path):
    ct = {"type": "function", "function": {"name": "calculator", "parameters": {}}}
    agent, be = make_agent(tmp_path, [{"tool_calls": [call("calculator", {"expression": "1"})]}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}], client_tools=[ct]), EXT)
    assert evs[-1]["finish_reason"] == "tool_calls"
    assert [t["function"]["name"] for t in be.requests[0]["tools"]].count("calculator") == 1


async def test_sources_collected_and_deduplicated(tmp_path):
    class FakeSearch(Tool):
        name = "fake_search"
        async def run(self, args, ctx):
            return ToolResult("r", sources=[Source("https://a.tr", "A"), Source("https://a.tr", "A"), Source("https://b.tr", "B")])
    agent, _ = make_agent(tmp_path, [{"tool_calls": [call("fake_search", {})]}, {"content": "cevap"}])
    agent.tools.builtin["fake_search"] = FakeSearch()
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert [s["url"] for s in evs[-1]["sources"]] == ["https://a.tr", "https://b.tr"]


async def test_tools_not_supported_falls_back(tmp_path):
    agent, be = make_agent(tmp_path, [{"raise": ToolsNotSupported("yok")}, {"content": "araçsız cevap"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert evs[-1]["content"] == "araçsız cevap" and be.requests[1]["tools"] is None
    assert any(e["type"] == "notice" for e in evs)


async def test_tool_choice_none_and_server_tools_off(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "a"}, {"content": "b"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}], tool_choice="none"))
    assert be.requests[0]["tools"] is None
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}], server_tools=False))
    assert be.requests[1]["tools"] is None


async def test_tool_timeout(tmp_path):
    class Slow(Tool):
        name = "slow"
        async def run(self, args, ctx):
            await asyncio.sleep(5)
            return ToolResult("x")
    agent, _ = make_agent(tmp_path, [{"tool_calls": [call("slow", {})]}, {"content": "ok"}], tool_timeout_seconds=0.1)
    agent.tools.builtin["slow"] = Slow()
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    r = [e for e in evs if e["type"] == "tool_result"][0]
    assert r["is_error"] and "zaman aşımı" in r["content"]


async def test_tagged_adapter_end_to_end(tmp_path):
    cfg_turns = [{"content": 'Bakayım <tool_call>{"name":"calculator","arguments":{"expression":"2^10"}}</tool_call>'},
                 {"content": "1024"}]
    agent, be = make_agent(tmp_path, cfg_turns)
    agent.config.models[0].adapter = "tagged_json"
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert "".join(e["text"] for e in evs if e["type"] == "delta").startswith("Bakayım")
    assert "<tool_call>" not in "".join(e["text"] for e in evs if e["type"] == "delta")
    assert "1024" in [e for e in evs if e["type"] == "tool_result"][0]["content"]
    assert be.requests[0]["tools"] is None
