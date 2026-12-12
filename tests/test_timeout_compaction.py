import time

from tilvar.agent import AgentRequest, Deadline

from .test_agent import call, collect, make_agent


def test_deadline_is_idle_and_extends_on_progress():
    d = Deadline(10)
    first = d.at
    time.sleep(0.05)
    d.touch()
    assert d.at > first
    assert d.hard >= d.start + 60 - 0.01
    assert (d - time.monotonic()) > 9


async def test_timeout_after_tools_answers_from_gathered_results(tmp_path):
    agent, be = make_agent(tmp_path, [
        {"tool_calls": [call("calculator", {"expression": "6*7"})]},
        {"sleep": 1.0, "content": "geç"},
        {"sleep": 1.0, "content": "geç"},
    ], timeout_seconds=0.3)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "hesapla"}]))
    assert evs[-1]["type"] == "final"
    assert evs[-1]["content"].strip()


def test_tool_result_limit_smaller_than_context():
    pass
