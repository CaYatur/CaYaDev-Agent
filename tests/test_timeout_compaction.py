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


def test_tool_result_limit_smaller_than_context(tmp_path):
    agent, _ = make_agent(tmp_path, [{"content": "ok"}])
    lim = agent._result_limit(8192)
    assert lim / 3.0 <= 8192 * 0.2  # one result at most ~20% of an 8K context
    assert lim <= agent.config.agent.max_tool_result_chars


def test_compaction_notices_merged_in_ui():
    js = open("tilvar/static/app.js", encoding="utf-8").read()
    assert "function addCompaction" in js and "kez sıkıştırıldı" in js
    assert 'addNote(el, "Bağlam sıkıştırıldı' not in js
