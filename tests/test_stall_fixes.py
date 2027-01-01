"""Tests for mid-task stall, empty-after-tool, length-empty, real-context compaction, and warm_up num_ctx fixes."""
import json

import httpx

from tilvar.agent import AgentRequest
from tilvar.backends.ollama import OllamaBackend
from tilvar.config import EndpointConfig

from .test_agent import call, collect, make_agent


def _ollama_with_transport(monkeypatch, handler, **ep):
    kw = dict(id="o", type="ollama", base_url="http://ollama", num_ctx=8192, keep_alive="15m")
    kw.update(ep)
    be = OllamaBackend(EndpointConfig(**kw))
    monkeypatch.setattr(
        be,
        "_client",
        lambda read=None: httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(handler)),
    )
    return be


async def test_length_empty_response_retries_then_succeeds(tmp_path):
    """If a step hits num_predict (finish='length') with no visible text, retry with a nudge instead of silently stopping."""
    turns = [
        {"tool_calls": [call("calculator", {"expression": "6*7"})]},
        {"content": "", "finish": "length", "usage": {"prompt_tokens": 100, "completion_tokens": 8192}},
        {"content": "Sonuç 42.", "usage": {"prompt_tokens": 120, "completion_tokens": 5}},
    ]
    agent, be = make_agent(tmp_path, turns, max_continuations=2)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 kaç?"}]))
    final = evs[-1]
    assert final["content"] == "Sonuç 42."
    assert final["finish_reason"] == "stop"
    assert any(e.get("type") == "notice" and "uzunluk sınırında kesildi" in e.get("text", "") for e in evs)
    assert any("num_predict" in m.get("content", "") for m in be.requests[-1]["messages"] if m.get("role") == "system")


async def test_length_empty_response_exhausted_explains_in_turkish(tmp_path):
    """When all retries still hit length with empty visible text, never return a blank bubble."""
    turns = [
        {"content": "", "finish": "length", "usage": {"prompt_tokens": 100, "completion_tokens": 8192}},
        {"content": "", "finish": "length", "usage": {"prompt_tokens": 100, "completion_tokens": 8192}},
    ]
    agent, _ = make_agent(tmp_path, turns, max_continuations=1)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "büyük dosya yaz"}]))
    final = evs[-1]
    assert final["finish_reason"] == "length"
    assert final["stop_reason"] == "length"
    assert "max_output_tokens" in final["content"]


async def test_empty_after_tool_result_nudges_and_continues(tmp_path):
    """When the model returns empty text after a tool result, nudge it to continue instead of exiting silently."""
    turns = [
        {"tool_calls": [call("calculator", {"expression": "10+5"})]},
        {"content": ""},
        {"content": "Toplam 15."},
    ]
    agent, be = make_agent(tmp_path, turns)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "10+5?"}]))
    final = evs[-1]
    assert final["content"] == "Toplam 15."
    assert any(e.get("type") == "notice" and "boş yanıt" in e.get("text", "") for e in evs)
    assert any("görünür bir yanıt üretmedin" in m.get("content", "") for m in be.requests[-1]["messages"] if m.get("role") == "system")


async def test_empty_after_tool_result_exhausted_explains_in_turkish(tmp_path):
    """If the model keeps returning empty text even after nudges, return a clear Turkish explanation."""
    turns = [
        {"tool_calls": [call("calculator", {"expression": "2+2"})]},
        {"content": ""},
        {"content": ""},
        {"content": ""},
    ]
    agent, _ = make_agent(tmp_path, turns)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "2+2?"}]))
    final = evs[-1]
    assert final["stop_reason"] == "empty"
    assert "görünür bir yanıt üretmeden durdu" in final["content"]


async def test_step_limit_sets_stop_reason_and_notice(tmp_path):
    """Hitting max_steps emits a Turkish notice and sets stop_reason='step_limit'."""
    turns = [
        {"tool_calls": [call("calculator", {"expression": "1+1"})]},
        {"content": "İşte özet."},
    ]
    agent, _ = make_agent(tmp_path, turns, max_steps=1)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "hesapla"}]))
    final = evs[-1]
    assert final["content"] == "İşte özet."
    assert final["stop_reason"] == "step_limit"
    assert any(e.get("type") == "notice" and "Adım sınırına ulaşıldı" in e.get("text", "") for e in evs)


async def test_real_prompt_tokens_near_ctx_triggers_compaction_and_updates_context(tmp_path):
    """When Ollama reports real prompt_tokens >= 92% of num_ctx, warn and force compaction on the next step."""
    turns = [
        {
            "tool_calls": [call("calculator", {"expression": "3*3"})],
            "usage": {"prompt_tokens": 7800, "completion_tokens": 20},
        },
        {
            "content": "9 eder.",
            "usage": {"prompt_tokens": 5000, "completion_tokens": 10},
        },
    ]
    agent, _ = make_agent(tmp_path, turns)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "3*3?"}]))
    final = evs[-1]
    assert final["content"] == "9 eder."
    assert final["context"]["used"] == 5010
    assert any(e.get("type") == "notice" and "Bağlam penceresi dolmak üzere" in e.get("text", "") for e in evs)


async def test_ollama_warmup_sends_num_ctx_and_skips_if_already_loaded(monkeypatch):
    """warm_up() must send options.num_ctx to avoid reloads, and skip /api/chat if already loaded with that num_ctx."""
    seen = []

    def handler_unloaded(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/chat":
            seen.append(json.loads(request.content.decode()))
            return httpx.Response(200, json={"done": True})
        raise AssertionError(request.url.path)

    be = _ollama_with_transport(monkeypatch, handler_unloaded)
    assert await be.warm_up("qwen4", num_ctx=65536) is True
    assert len(seen) == 1
    assert seen[0]["options"] == {"num_ctx": 65536}
    assert seen[0]["keep_alive"] == "15m"

    seen.clear()

    def handler_loaded(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": "qwen4", "context_length": 65536}]})
        if request.url.path == "/api/chat":
            seen.append(json.loads(request.content.decode()))
            return httpx.Response(200, json={"done": True})
        raise AssertionError(request.url.path)

    be2 = _ollama_with_transport(monkeypatch, handler_loaded)
    assert await be2.warm_up("qwen4", num_ctx=65536) is True
    assert seen == []  # already resident at 65536 -> no reload call!


async def test_tilvar_local_warm_up_accepts_num_ctx(tmp_path):
    """Registry.warm_up her arka uca num_ctx geçirir; Tilvar yerel arka ucu da bunu kabul etmeli."""
    import inspect
    from tilvar.backends.tilvar_local import TilvarLocalBackend
    assert "num_ctx" in inspect.signature(TilvarLocalBackend.warm_up).parameters
