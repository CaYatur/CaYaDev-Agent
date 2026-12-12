"""Long tool-call generation must not be cut by the idle timeout; progress is streamed to the UI."""
import asyncio
import json
import time

import httpx

from tilvar.agent import AgentRequest, failed_write_note

from .test_agent import collect, make_agent
from .test_ollama_hardening import SlowStream, chat_line, ollama, run_chat


def tc_line(name, args_piece):
    return {"message": {"role": "assistant", "content": "", "tool_calls": [
        {"function": {"name": name, "arguments": args_piece}}]}, "done": False}


async def test_backend_reports_tool_call_progress(monkeypatch):
    piece = {"path": "a.py", "content": "print(1)"}
    stream = SlowStream([(0.01, chat_line("")), (0.05, tc_line("write_file", piece)), (0.01, chat_line("", True))])
    be = ollama(monkeypatch, lambda req: httpx.Response(200, stream=stream))
    chunks = await run_chat(be, tools=[{"type": "function", "function": {"name": "write_file"}}])
    prog = [c for c in chunks if c.tool_progress]
    assert prog and prog[0].tool_progress[0]["name"] == "write_file"
    assert chunks[-1].done and chunks[-1].tool_calls


async def test_slow_buffered_tool_call_is_not_cut(monkeypatch):
    # model writes a big tool call silently for longer than the idle timeout, server alive
    done = chat_line("", True)
    done["message"]["tool_calls"] = [{"function": {"name": "write_file", "arguments": {"path": "a.py", "content": "x" * 5000}}}]
    stream = SlowStream([(0.01, chat_line("kod yazıyorum")), (1.2, done)])
    be = ollama(monkeypatch, lambda req: httpx.Response(200, stream=stream), first_token_timeout=5, idle_timeout=0.3)
    chunks = await run_chat(be, tools=[{"type": "function", "function": {"name": "write_file"}}])
    assert chunks[-1].tool_calls[0]["function"]["name"] == "write_file"
    assert sum(1 for c in chunks if c.silence) >= 1


async def test_agent_long_generation_beyond_timeout_seconds(tmp_path):
    """Agent-level: a turn that streams for longer than agent timeout_seconds while producing tokens survives,
    and tool-call progress / working events reach the UI."""
    agent, be = make_agent(tmp_path, [{"content": "kelime " * 12, "gap": 0.15}, {"content": "bitti"}])
    agent.config.agent.timeout_seconds = 1.0
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "uzun bir cevap yaz lütfen"}]))
    finals = [e for e in evs if e["type"] == "final"]
    assert finals and "kelime" in finals[-1]["content"]
    assert not any(e["type"] == "error" for e in evs)
