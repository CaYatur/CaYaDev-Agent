import json

import httpx
import pytest

from tilvar.backends.ollama import OllamaBackend, to_ollama_messages
from tilvar.backends.openai_compat import OpenAICompatBackend
from tilvar.backends.registry import ModelRegistry
from tilvar.config import EndpointConfig

from .conftest import make_config


def test_to_ollama_messages():
    msgs = [{"role": "assistant", "content": None, "tool_calls": [{"id": "a", "type": "function", "function": {"name": "calculator", "arguments": "{\"expression\": \"1\"}"}}]},
            {"role": "tool", "tool_call_id": "a", "content": "1"}]
    out = to_ollama_messages(msgs)
    assert out[0]["tool_calls"][0]["function"]["arguments"] == {"expression": "1"}
    assert out[1]["tool_name"] == "calculator" and out[0]["content"] == ""


async def test_ollama_stream_parsing(monkeypatch):
    lines = [{"message": {"content": "Mer"}, "done": False},
             {"message": {"content": "", "tool_calls": [{"function": {"name": "datetime", "arguments": {}}}]}, "done": False},
             {"message": {"content": "haba"}, "done": True, "done_reason": "stop", "prompt_eval_count": 3, "eval_count": 2}]
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, text="\n".join(json.dumps(l) for l in lines))
    be = OllamaBackend(EndpointConfig(id="o", type="ollama", base_url="http://ollama"))
    monkeypatch.setattr(be, "_client", lambda read=None: httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(handler)))
    chunks = [c async for c in be.stream_chat("qwen2.5:3b", [{"role": "user", "content": "x"}], [{"type": "function", "function": {"name": "datetime"}}], {"max_tokens": 50, "keep_alive": "5m"})]
    assert "".join(c.text for c in chunks) == "Merhaba"
    assert chunks[-1].tool_calls[0]["function"]["name"] == "datetime" and chunks[-1].usage["completion_tokens"] == 2
    assert seen["body"]["options"]["num_predict"] == 50 and seen["body"]["keep_alive"] == "5m" and seen["body"]["tools"]


async def test_openai_compat_stream_accumulates_tool_calls(monkeypatch):
    events = [{"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "calc", "arguments": "{\"a\""}}]}}]},
              {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": ":1}"}}]}, "finish_reason": "tool_calls"}]},
              {"choices": [], "usage": {"prompt_tokens": 4, "completion_tokens": 2}}]
    body = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"
    be = OpenAICompatBackend(EndpointConfig(id="l", type="openai", base_url="http://llama/v1"))
    monkeypatch.setattr(be, "_client", lambda read=None: httpx.AsyncClient(base_url="http://llama/v1", transport=httpx.MockTransport(lambda r: httpx.Response(200, text=body))))
    chunks = [c async for c in be.stream_chat("m", [], None, {})]
    assert chunks[-1].tool_calls == [{"id": "c1", "function": {"name": "calc", "arguments": "{\"a\":1}"}}]


async def test_registry_discovers_ollama_models(tmp_path):
    cfg = make_config(tmp_path)
    cfg.endpoints.append(EndpointConfig(id="ollama", type="ollama", base_url="http://x", auto_discover=True))

    class FakeBackend:
        async def list_models(self):
            return ["llama3.2:3b", "qwen2.5:3b", "tilvar-mock"]
    reg = ModelRegistry(lambda: cfg)
    reg.set_backend("ollama", FakeBackend())
    ids = [m.id for m in await reg.list_models()]
    assert ids == ["tilvar-mock", "llama3.2:3b", "qwen2.5:3b"]  # manual model wins name clash
    m = await reg.resolve("llama3.2:3b")
    assert m.discovered and m.endpoint_id == "ollama" and m.backend_model == "llama3.2:3b"


async def test_registry_survives_down_endpoint(tmp_path):
    cfg = make_config(tmp_path)
    cfg.endpoints.append(EndpointConfig(id="ollama", type="ollama", base_url="http://127.0.0.1:9", auto_discover=True))
    reg = ModelRegistry(lambda: cfg)
    assert [m.id for m in await reg.list_models()] == ["tilvar-mock"]
    assert "ulaşılamadı" in reg.endpoint_status()["ollama"]
