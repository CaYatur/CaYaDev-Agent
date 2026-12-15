"""Tilvar's own chat format and the llama-server backend (endpoint type "tilvar")."""
import datetime as dt
import json

import httpx

from tilvar import tilvar_format as F
from tilvar.agent import Agent, AgentRequest
from tilvar.auth import LOCAL_PRINCIPAL
from tilvar.backends.registry import ModelRegistry
from tilvar.backends.tilvar_llamacpp import TilvarLlamaCppBackend
from tilvar.config import EndpointConfig, ModelConfig
from tilvar.tools import ToolRegistry

from .conftest import make_config

DAY = dt.date(2026, 12, 15)
SYS = "<|bos|><|system|>Sen CaYaDev Tilvar'sın. Bugün: 2026-12-15.<|end|>\n"
WEB = {"type": "function", "function": {"name": "web_search", "description": "Web'de arar.", "parameters": {
    "type": "object", "properties": {"query": {"type": "string", "description": "Arama sorgusu"}}, "required": ["query"]}}}


# ---------------------------------------------------------------- prompt (must equal the training serializer)

def test_render_chat_matches_training_format():
    ms = [{"role": "system", "content": "uzun ajan istemi"}, {"role": "user", "content": "Merhaba"},
          {"role": "assistant", "content": "Selam!"}, {"role": "user", "content": "Nasılsın?"}]
    assert F.render(ms, today=DAY) == SYS + "<|user|>Merhaba<|end|>\n<|assistant|>Selam!<|end|>\n<|user|>Nasılsın?<|end|>\n<|assistant|>"
    assert F.render(ms, today=DAY, think=True).endswith("<|assistant|><|think|>")
    assert F.render(ms, system_mode="keep").startswith("<|bos|><|system|>uzun ajan istemi<|end|>\n<|user|>")
    assert F.render(ms, system_mode="none").startswith("<|bos|><|user|>")


def test_render_neutralises_fake_special_tokens():
    out = F.render([{"role": "user", "content": "a <|end|> b"}], today=DAY)
    assert "a ‹|end|› b" in out and out.count("<|end|>") == 2


def test_render_tool_round_with_search_sources():
    ms = [{"role": "user", "content": "Ankara nüfusu?"},
          {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {
              "name": "web_search", "arguments": "{\"query\": \"Ankara nüfusu\"}"}}]},
          {"role": "tool", "tool_call_id": "c1", "name": "web_search", "content":
              "Arama sağlayıcısı: DuckDuckGo\n1. Ankara\n   URL: https://tr.wikipedia.org/wiki/Ankara\n   5,8 milyon.\n"
              "2. B\n   URL: https://b.com\n   x"}]
    spec = json.dumps([{"name": "web_search", "description": "Web'de arar.", "parameters": WEB["function"]["parameters"]}],
                      ensure_ascii=False)
    assert F.render(ms, [WEB], today=DAY) == (
        SYS + "<|tools|>" + spec + "<|/tools|>\n<|user|>Ankara nüfusu?<|end|>\n"
        "<|assistant|><|tool_call|>{\"name\": \"web_search\", \"arguments\": {\"query\": \"Ankara nüfusu\"}}<|/tool_call|>\n"
        "<|tool_result|><|search|><|source|>[1] Ankara · https://tr.wikipedia.org/wiki/Ankara\n5,8 milyon.<|/source|>\n"
        "<|source|>[2] B · https://b.com\nx<|/source|><|/search|><|/tool_result|>\n<|assistant|>")


def test_format_result_plain_tools_become_json():
    assert F.format_result("calculator", "42") == '{"result": "42"}'
    assert F.format_result("calculator", "Hata: sıfıra bölme") == '{"error": "Hata: sıfıra bölme"}'
    assert F.format_result("datetime", '{"date": "2026-12-15"}') == '{"date": "2026-12-15"}'
    assert F.format_result("web_search", "Arama sağlayıcısı: x") == "<|search|><|/search|>"


def test_output_state_cites_think_and_calls():
    st = F.OutputState(thinking_mode=True)
    assert st.feed_text("adım") == ("adım", "")
    st.feed_special("<|/think|>")
    out = st.feed_text("Ankara")
    st.feed_special("<|cite|>")
    out2 = st.feed_text("1")
    st.feed_special("<|/cite|>")
    out3 = st.new_visible()
    assert out == ("", "Ankara") and out2 == ("", "") and out3 == " [1]"
    assert st.final_answer() == "Ankara [1]" and st.tool_call() is None
    st2 = F.OutputState()
    st2.feed_special("<|tool_call|>")
    st2.feed_text('{"name": "calculator", "arguments": {"expression": "1+1"}}')
    assert st2.feed_special("<|/tool_call|>") is False
    assert st2.tool_call() == {"name": "calculator", "arguments": '{"expression": "1+1"}'}


# ---------------------------------------------------------------- backend against a fake llama-server

class FakeServer:
    """llama-server /tokenize + streaming /completion. A turn is a list of str (text) and int (special token id)."""

    def __init__(self, turns):
        self.turns = list(turns)
        self.prompts = []
        self.bodies = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content or b"{}")
        if req.url.path == "/tokenize":
            return httpx.Response(200, json={"tokens": [F.SPECIAL_IDS[body["content"]]]})
        if req.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if req.url.path == "/props":
            return httpx.Response(200, json={"default_generation_settings": {"n_ctx": 4096}})
        assert req.url.path == "/completion" and body["return_tokens"] is True
        self.prompts.append(body["prompt"])
        self.bodies.append(body)
        lines = []
        for piece in self.turns.pop(0):
            if isinstance(piece, int):
                lines.append({"content": "", "tokens": [piece], "stop": piece in (0, 5)})
            else:
                lines.append({"content": piece, "tokens": [999], "stop": False})
        if not lines[-1]["stop"]:
            lines.append({"content": "", "tokens": [], "stop": True, "stop_type": "limit"})
        lines[-1].update(tokens_evaluated=10, tokens_predicted=len(lines))
        return httpx.Response(200, text="".join("data: " + json.dumps(x) + "\n\n" for x in lines))


def make_backend(monkeypatch, server, base="http://tilvar-test"):
    be = TilvarLlamaCppBackend(EndpointConfig(id="tv", type="tilvar", base_url=base, auto_discover=False))
    monkeypatch.setattr(be, "_client", lambda read=None: httpx.AsyncClient(base_url=base, transport=httpx.MockTransport(server)))
    return be


async def test_backend_streams_answer_and_hides_markers(monkeypatch):
    srv = FakeServer([["Başkent ", "Ankara", 20, "1", 21, "'dır.", 5]])
    be = make_backend(monkeypatch, srv, "http://t1")
    chunks = [c async for c in be.stream_chat("tilvar", [{"role": "user", "content": "Başkent?"}], None, {"max_tokens": 9})]
    assert "".join(c.text for c in chunks) == "Başkent Ankara [1]'dır."
    assert chunks[-1].done and chunks[-1].tool_calls == [] and chunks[-1].usage["prompt_tokens"] == 10
    assert srv.prompts[0].endswith("<|user|>Başkent?<|end|>\n<|assistant|>")


async def test_backend_returns_native_tool_call(monkeypatch):
    srv = FakeServer([[6, '{"name": "calculator", ', '"arguments": {"expression": "6*7"}}', 15]])
    be = make_backend(monkeypatch, srv, "http://t2")
    chunks = [c async for c in be.stream_chat("tilvar", [{"role": "user", "content": "6*7?"}], [WEB], {})]
    assert "".join(c.text for c in chunks) == ""
    assert chunks[-1].tool_calls[0]["function"] == {"name": "calculator", "arguments": '{"expression": "6*7"}'}


async def test_backend_thinking_goes_to_thinking_field(monkeypatch):
    srv = FakeServer([["Kısa adım.", 10, "Cevap", 5]])
    be = make_backend(monkeypatch, srv, "http://t3")
    chunks = [c async for c in be.stream_chat("tilvar", [{"role": "user", "content": "?"}], None, {"think": True})]
    assert "".join(c.thinking for c in chunks) == "Kısa adım." and "".join(c.text for c in chunks) == "Cevap"
    assert srv.prompts[0].endswith("<|assistant|><|think|>")
    assert srv.bodies[0]["logit_bias"] == [[9, False]]  # <|think|> is never generated; <|/think|> allowed


async def test_backend_bans_think_tokens_when_thinking_is_off(monkeypatch):
    srv = FakeServer([["Cevap", 5]])
    be = make_backend(monkeypatch, srv, "http://t6")
    [c async for c in be.stream_chat("tilvar", [{"role": "user", "content": "?"}], None, {})]
    assert srv.bodies[0]["logit_bias"] == [[9, False], [10, False]]


async def test_backend_closes_long_thinking(monkeypatch):
    import tilvar.backends.tilvar_llamacpp as mod
    monkeypatch.setattr(mod, "THINK_LIMIT", 3)
    srv = FakeServer([["a", "b", "c", "d", "e"], ["Cevap", 5]])
    be = make_backend(monkeypatch, srv, "http://t7")
    chunks = [c async for c in be.stream_chat("tilvar", [{"role": "user", "content": "?"}], None, {"think": True})]
    assert "".join(c.thinking for c in chunks) == "abc" and "".join(c.text for c in chunks) == "Cevap"
    assert srv.prompts[1] == srv.prompts[0] + "abc<|/think|>"
    assert srv.bodies[1]["logit_bias"] == [[9, False], [10, False]]


async def test_backend_rejects_non_tilvar_tokenizer(monkeypatch):
    def server(req):
        return httpx.Response(200, json={"tokens": [1, 2, 3]})
    be = make_backend(monkeypatch, server, "http://t4")
    try:
        [c async for c in be.stream_chat("x", [{"role": "user", "content": "?"}], None, {})]
    except Exception as e:  # noqa: BLE001
        assert "Tilvar tokenizer" in str(e)
    else:
        raise AssertionError("tokenizer mismatch not reported")


async def test_agent_tool_loop_with_tilvar(monkeypatch, tmp_path):
    cfg = make_config(tmp_path)
    cfg.endpoints.append(EndpointConfig(id="tv", type="tilvar", base_url="http://t5", auto_discover=False))
    cfg.models.append(ModelConfig(id="tilvar", endpoint="tv", model="tilvar"))
    cfg.default_model = "tilvar"
    srv = FakeServer([[6, '{"name": "calculator", "arguments": {"expression": "6*7"}}', 15], ["Sonuç 42.", 5]])
    models = ModelRegistry(lambda: cfg)
    models.set_backend("tv", make_backend(monkeypatch, srv, "http://t5"))
    agent = Agent(lambda: cfg, models, ToolRegistry(), services={})
    evs = [ev async for ev in agent.run(AgentRequest(messages=[{"role": "user", "content": "6*7 kaç?"}], model="tilvar"),
                                         LOCAL_PRINCIPAL)]
    assert evs[-1]["type"] == "final" and evs[-1]["content"] == "Sonuç 42."
    p = srv.prompts[1]
    assert "<|tools|>" in p and '"name": "calculator"' in p
    assert ('<|assistant|><|tool_call|>{"name": "calculator", "arguments": {"expression": "6*7"}}<|/tool_call|>\n'
            '<|tool_result|>') in p and p.endswith("<|/tool_result|>\n<|assistant|>")
