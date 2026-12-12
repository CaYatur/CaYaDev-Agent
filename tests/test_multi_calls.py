from tilvar.agent import AgentRequest

from .test_agent import call, collect, make_agent


async def test_multiple_calls_without_ids_all_get_results(tmp_path):
    calls = [call("calculator", {"expression": f"{i}+1"}) for i in range(4)]
    for c in calls:
        c["id"] = ""
    agent, be = make_agent(tmp_path, [{"tool_calls": calls}, {"content": "Bitti"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "hesapla"}]))
    tc = [e for e in evs if e["type"] == "tool_call"]
    tr = [e for e in evs if e["type"] == "tool_result"]
    assert len(tc) == 4 and len({e["id"] for e in tc}) == 4 and all(e["id"] for e in tc)
    assert sorted(e["id"] for e in tr) == sorted(e["id"] for e in tc)
    final = [e for e in evs if e["type"] == "final"][0]
    tools = [m for m in final["new_messages"] if m["role"] == "tool"]
    assert len(tools) == 4 and {m["tool_call_id"] for m in tools} == {e["id"] for e in tc}
    # the answer is generated only after all 4 results: the 2nd model request contains all of them
    sent = be.requests[1]["messages"]
    assert sum(1 for m in sent if m.get("role") == "tool") == 4


async def test_duplicate_ids_are_made_unique(tmp_path):
    calls = [call("calculator", {"expression": "1+1"}, "same"), call("calculator", {"expression": "2+2"}, "same")]
    agent, be = make_agent(tmp_path, [{"tool_calls": calls}, {"content": "ok"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    ids = [e["id"] for e in evs if e["type"] == "tool_result"]
    assert len(ids) == 2 and len(set(ids)) == 2
