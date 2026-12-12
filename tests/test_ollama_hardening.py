"""Ollama hardening: idle timeouts, retries, error classification, continuation, compaction, tolerant parsing,
name correction, validation, loop detection, think stripping, tool trimming, keepalive/cancel."""
import asyncio
import json

import httpx
import pytest

from tilvar.agent import Agent, AgentRequest, ThinkSplitter, _overlap_trim
from tilvar.auth import LOCAL_PRINCIPAL
from tilvar.backends.mock import ScriptedBackend
from tilvar.backends.ollama import OllamaBackend, context_length_from_show
from tilvar.backends.registry import ModelRegistry
from tilvar.config import EndpointConfig
from tilvar.context import clean_binary, compact_view, messages_tokens, smart_truncate
from tilvar.streaming import with_keepalive
from tilvar.toolparse import extract_calls, repair_json, resolve_tool_name
from tilvar.toolselect import is_chitchat, select_tools
from tilvar.tools import Tool, ToolRegistry, ToolResult
from tilvar.tools.validate import coerce_and_validate
from tilvar.types import (BackendError, ContextOverflow, ModelNotFound, OutOfMemory, StreamStalled,
                          ToolCallParseError)

from .conftest import make_config
from .test_agent import call, collect, make_agent


# ============ backend: idle-based timeouts ============
class SlowStream(httpx.AsyncByteStream):
    """Ollama-like NDJSON stream with delays between lines."""

    def __init__(self, items):
        self.items = items  # [(delay_seconds, dict | Exception)]

    async def __aiter__(self):
        for delay, obj in self.items:
            await asyncio.sleep(delay)
            if isinstance(obj, Exception):
                raise obj
            yield (json.dumps(obj) + "\n").encode()


def chat_line(text="", done=False, **extra):
    d = {"message": {"role": "assistant", "content": text}, "done": done}
    if done:
        d.update(done_reason="stop", eval_count=5, eval_duration=500_000_000, prompt_eval_count=20)
    d.update(extra)
    return d


def ollama(monkeypatch, handler, **ep):
    kw = dict(id="o", type="ollama", base_url="http://ollama", max_retries=3, retry_backoff=0.01)
    kw.update(ep)
    be = OllamaBackend(EndpointConfig(**kw))
    monkeypatch.setattr(be, "_client", lambda read=None: httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(handler)))

    async def alive():
        return True
    monkeypatch.setattr(be, "_alive", alive)
    return be


async def run_chat(be, tools=None, opts=None):
    return [c async for c in be.stream_chat("m", [{"role": "user", "content": "x"}], tools, opts or {})]


async def test_slow_prefill_is_not_a_timeout(monkeypatch):
    """Nothing for 0.6 s (prefill / cold load) is fine: first-token budget is generous, idle budget is tight."""
    stream = SlowStream([(0.6, chat_line("Mer")), (0.05, chat_line("haba")), (0.05, chat_line("", True))])
    be = ollama(monkeypatch, lambda req: httpx.Response(200, stream=stream), first_token_timeout=5, idle_timeout=0.3)
    chunks = await run_chat(be)
    assert "".join(c.text for c in chunks) == "Merhaba" and chunks[-1].done
    assert chunks[-1].usage["eval_duration_ns"] == 500_000_000


async def test_idle_timeout_cuts_a_stalled_stream(monkeypatch):
    stream = SlowStream([(0.01, chat_line("a")), (1.0, chat_line("b")), (0.01, chat_line("", True))])
    be = ollama(monkeypatch, lambda req: httpx.Response(200, stream=stream), first_token_timeout=5, idle_timeout=0.2)
    # server still answers: an open, silent stream is not a stall (model may be buffering a tool call)
    chunks = await run_chat(be)
    assert "".join(c.text for c in chunks) == "ab"
    assert any(c.silence for c in chunks)

    async def dead():
        return False
    monkeypatch.setattr(be, "_alive", dead)
    stream2 = SlowStream([(0.01, chat_line("a")), (1.0, chat_line("b")), (0.01, chat_line("", True))])
    be2 = ollama(monkeypatch, lambda req: httpx.Response(200, stream=stream2), first_token_timeout=5, idle_timeout=0.2)
    monkeypatch.setattr(be2, "_alive", dead)
    with pytest.raises(StreamStalled) as e:
        await run_chat(be2)
    assert "yanıt göndermedi" in str(e.value)


async def test_first_token_timeout_message(monkeypatch):
    stream = SlowStream([(1.0, chat_line("a"))])
    be = ollama(monkeypatch, lambda req: httpx.Response(200, stream=stream), first_token_timeout=0.2, idle_timeout=5)
    with pytest.raises(StreamStalled) as e:
        await run_chat(be)
    assert "ilk cevabı vermedi" in str(e.value)


# ============ backend: retries and error classification ============
async def test_retries_503_then_succeeds_with_notice(monkeypatch):
    n = {"calls": 0}

    def handler(req):
        n["calls"] += 1
        if n["calls"] < 3:
            return httpx.Response(503, json={"error": "server busy, please try again"})
        return httpx.Response(200, stream=SlowStream([(0, chat_line("ok")), (0, chat_line("", True))]))
    chunks = await run_chat(ollama(monkeypatch, handler))
    assert n["calls"] == 3
    assert [c.notice for c in chunks if c.notice] and "Yeniden deneniyor" in [c.notice for c in chunks if c.notice][0]
    assert "".join(c.text for c in chunks) == "ok"


async def test_connect_error_retries_then_clear_turkish_error(monkeypatch):
    n = {"calls": 0}

    def handler(req):
        n["calls"] += 1
        raise httpx.ConnectError("refused")
    with pytest.raises(BackendError) as e:
        await run_chat(ollama(monkeypatch, handler, max_retries=2))
    assert n["calls"] == 3 and "ollama serve" in str(e.value)


async def test_no_retry_after_output_was_delivered(monkeypatch):
    """Resume-safe: a drop mid-stream must not replay (and duplicate) what the caller already got."""
    n = {"calls": 0}

    def handler(req):
        n["calls"] += 1
        return httpx.Response(200, stream=SlowStream([(0, chat_line("yarım")), (0, httpx.ReadError("kopt"))]))
    be = ollama(monkeypatch, handler)
    got = []
    with pytest.raises(BackendError):
        async for c in be.stream_chat("m", [{"role": "user", "content": "x"}], None, {}):
            got.append(c)
    assert n["calls"] == 1 and "".join(c.text for c in got) == "yarım"


@pytest.mark.parametrize("status,body,exc,retried", [
    (404, {"error": "model 'zzz' not found, try pulling it first"}, ModelNotFound, False),
    (500, {"error": "model requires more system memory (12.0 GiB) than is available (4.0 GiB)"}, OutOfMemory, False),
    (500, {"error": "CUDA error: out of memory"}, OutOfMemory, False),
    (500, {"error": "no user query found in messages"}, ContextOverflow, False),
    (500, {"error": "error parsing tool call: invalid character '}' looking for beginning of value"}, ToolCallParseError, False),
])
async def test_error_classification(monkeypatch, status, body, exc, retried):
    n = {"calls": 0}

    def handler(req):
        n["calls"] += 1
        return httpx.Response(status, json=body)
    with pytest.raises(exc) as e:
        await run_chat(ollama(monkeypatch, handler))
    assert n["calls"] == 1  # none of these is retried
    msg = str(e.value)
    assert any(w in msg for w in ("bulunamadı", "belleğe sığmadı", "bağlam", "araç çağrısı"))
    if exc is ModelNotFound:
        assert "ollama pull" in msg


async def test_payload_has_keep_alive_think_ctx_and_thinking_is_separate(monkeypatch):
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, stream=SlowStream([
            (0, {"message": {"role": "assistant", "content": "", "thinking": "düşünüyorum"}, "done": False}),
            (0, chat_line("Cevap")), (0, chat_line("", True))]))
    chunks = await run_chat(ollama(monkeypatch, handler, keep_alive="30m"), opts={"num_ctx": 4096, "think": False, "max_tokens": 99})
    b = seen["body"]
    assert b["keep_alive"] == "30m" and b["think"] is False and b["options"]["num_ctx"] == 4096 and b["options"]["num_predict"] == 99
    assert "".join(c.thinking for c in chunks) == "düşünüyorum" and "".join(c.text for c in chunks) == "Cevap"


def test_context_length_from_show():
    assert context_length_from_show({"model_info": {"general.architecture": "qwen2", "qwen2.context_length": 32768}}) == 32768
    assert context_length_from_show({"model_info": {}}) is None


# ============ agent: length continuation ============
async def test_length_truncation_is_continued_and_stitched(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "Birinci kısım ", "finish": "length"}, {"content": "ikinci kısım.", "finish": "stop"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "uzun anlat"}]))
    final = evs[-1]
    assert final["content"] == "Birinci kısım ikinci kısım." and final["finish_reason"] == "stop"
    assert "".join(e["text"] for e in evs if e["type"] == "delta") == "Birinci kısım ikinci kısım."
    second = be.requests[1]["messages"]
    assert second[-2] == {"role": "assistant", "content": "Birinci kısım "} and "devam et" in second[-1]["content"]
    assert be.requests[1]["tools"] is None
    assert final["new_messages"][-1]["content"] == "Birinci kısım ikinci kısım."  # persisted once, stitched


async def test_continuations_are_bounded(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": f"p{i} ", "finish": "length"} for i in range(10)], max_continuations=2)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert len(be.requests) == 3 and evs[-1]["finish_reason"] == "length"


def test_overlap_trim_removes_repeated_tail():
    assert _overlap_trim("... bu cümlenin sonu burada", "bu cümlenin sonu burada ve devamı") == " ve devamı"
    assert _overlap_trim("abc", "xyz") == "xyz"


# ============ agent: context management ============
def _long(n, word="lorem "):
    return word * n


async def test_auto_compaction_summarises_older_turns_with_the_model(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "- Kullanıcı eski konuları konuştu."}, {"content": "Tamam."}])
    agent.config.endpoints[0].num_ctx = 1000
    hist = []
    for i in range(3):
        hist += [{"role": "user", "content": f"soru{i} " + _long(120)}, {"role": "assistant", "content": f"cevap{i} " + _long(120)}]
    evs = await collect(agent, AgentRequest(messages=hist + [{"role": "user", "content": "son soru"}]))
    summ = [e for e in evs if e["type"] == "summary"]
    assert summ and "eski konuları" in summ[0]["text"] and summ[0]["covered"] == 6
    sys_prompt = be.requests[1]["messages"][0]["content"]
    assert "[Önceki konuşmanın özeti]" in sys_prompt and "eski konuları" in sys_prompt
    assert [m["role"] for m in be.requests[1]["messages"]] == ["system", "user"] and be.requests[1]["messages"][1]["content"] == "son soru"
    assert evs[-1]["summary"]["covered"] == 6
    assert evs[-1]["content"] == "Tamam."
    assert any(e["type"] == "context" for e in evs) and evs[-1]["context"]["total"] == 1000


async def test_no_compaction_when_it_fits(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "Merhaba"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "kısa"}]))
    assert not [e for e in evs if e["type"] in ("summary", "compaction")] and len(be.requests) == 1


async def test_old_tool_steps_are_folded_before_summarising(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "Bitti"}])
    agent.config.endpoints[0].num_ctx = 2400
    from tilvar.config import ToolSettings
    agent.config.tools["image_search"] = ToolSettings(enabled=False)
    msgs = [{"role": "user", "content": "başla"}]
    for i in range(4):
        msgs += [{"role": "assistant", "content": None, "tool_calls": [call("datetime", {}, f"x{i}")]},
                 {"role": "tool", "tool_call_id": f"x{i}", "name": "datetime", "content": "sonuç " + _long(150, "uzun ")}]
    msgs.append({"role": "user", "content": "devam"})
    agent.config.agent.summarize = False
    evs = await collect(agent, AgentRequest(messages=msgs))
    sent = be.requests[0]["messages"]
    assert [e for e in evs if e["type"] == "compaction"][0]["folded"] >= 1
    assert any("[Önceki araç adımı]" in (m.get("content") or "") for m in sent)
    assert sent[-1]["content"] == "devam"


def test_smart_truncate_keeps_head_and_tail_with_note():
    t = smart_truncate("A" * 1000 + "B" * 1000, 400)
    assert t.startswith("A") and t.endswith("B") and "karakter atlandı" in t and len(t) < 500


def test_clean_binary_replaces_data_uris():
    out = clean_binary("resim data:image/png;base64," + "QUJD" * 500 + " son")
    assert "image/png" in out and "QUJD" * 20 not in out and out.endswith("son")


def test_compact_view_never_drops_system_or_current_instruction():
    msgs = [{"role": "system", "content": "SİSTEM"}] + [{"role": "user" if i % 2 == 0 else "assistant", "content": _long(300)} for i in range(10)]
    msgs.append({"role": "user", "content": "ŞİMDİKİ İSTEK"})
    view, st = compact_view(msgs, 800)
    assert view[0]["content"] == "SİSTEM" and view[-1]["content"] == "ŞİMDİKİ İSTEK" and messages_tokens(view) <= 900


# ============ tolerant parsing ============
@pytest.mark.parametrize("text", [
    '<tool_call>{"name": "calculator", "arguments": {"expression": "1+2"}}</tool_call>',
    '<tool_call>{"name": "calculator", "arguments": {"expression": "1+2"}}',  # unclosed
    'Hesaplıyorum.\n```json\n{"name": "calculator", "arguments": {"expression": "1+2"}}\n```',
    'Önce şunu yapayım: {"name": "calculator", "arguments": {"expression": "1+2"}} bitti',
    "{'name': 'calculator', 'arguments': {'expression': '1+2'},}",  # single quotes + trailing comma
    "{name: 'calculator', arguments: {expression: '1+2'}}",  # unquoted keys
    '{"name": "calculator", "arguments": {"expression": "1+2"',  # truncated
    '{"tool": "calculator", "parameters": {"expression": "1+2"}}',
    '{"function": {"name": "calculator", "arguments": "{\\"expression\\": \\"1+2\\"}"}}',
    '[{"name": "calculator", "arguments": {"expression": "1+2"}}]',
    '<function=calculator>\n<parameter=expression>\n1+2\n</parameter>\n</function>',
    'calculator(expression="1+2")',
])
def test_tolerant_extraction_formats(text):
    calls, rest = extract_calls(text, {"calculator"})
    assert len(calls) == 1, text
    assert calls[0]["name"] == "calculator" and calls[0]["arguments"] == {"expression": "1+2"}


def test_plain_json_answer_is_not_a_tool_call():
    assert extract_calls('{"isim": "Ali", "yaş": 3}', {"calculator"})[0] == []
    assert extract_calls("Merhaba, nasılsın?", {"calculator"})[0] == []


def test_repair_json_variants():
    assert repair_json("{'a': True, b: None,}") == {"a": True, "b": None}
    assert repair_json('{"a": [1, 2') == {"a": [1, 2]}
    assert repair_json("tamamen bozuk") is None


# ============ tool name correction / validation ============
def test_resolve_tool_name():
    names = ["calculator", "web_search", "url_reader", "datetime", "time__get_current_time"]
    assert resolve_tool_name("Calculator", names)[0] == "calculator"
    assert resolve_tool_name("web-search", names)[0] == "web_search"
    assert resolve_tool_name("functions.calculator", names)[0] == "calculator"
    assert resolve_tool_name("calculater", names)[0] == "calculator"
    assert resolve_tool_name("get_current_time", names)[0] == "time__get_current_time"
    better, sugg = resolve_tool_name("tamamen_alakasiz", names)
    assert better is None


async def test_invented_tool_name_is_corrected_not_fatal(tmp_path):
    agent, be = make_agent(tmp_path, [{"tool_calls": [call("calculater", {"expression": "6*7"})]}, {"content": "42"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 kaç?"}]))
    tc = [e for e in evs if e["type"] == "tool_call"][0]
    assert tc["name"] == "calculator"
    assert [e for e in evs if e["type"] == "tool_result"][0]["content"].strip().endswith("42") and evs[-1]["content"] == "42"


async def test_unknown_tool_error_lists_valid_tools(tmp_path):
    agent, be = make_agent(tmp_path, [{"tool_calls": [call("uçak_bileti_al", {})]}, {"content": "olmadı"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    res = [e for e in evs if e["type"] == "tool_result"][0]
    assert res["is_error"] and "araç yok" in res["content"] and ("calculator" in res["content"] or "datetime" in res["content"])


def test_argument_coercion_and_errors():
    schema = {"type": "object", "properties": {"n": {"type": "integer"}, "flag": {"type": "boolean"}, "tags": {"type": "array"},
                                               "mode": {"type": "string", "enum": ["a", "b"]}, "s": {"type": "string"}}, "required": ["n"]}
    args, err = coerce_and_validate("t", schema, {"n": "5", "flag": "true", "tags": "x", "junk": 1, "s": 7})
    assert err is None and args == {"n": 5, "flag": True, "tags": ["x"], "s": "7"}
    _, err = coerce_and_validate("t", schema, {"flag": True})
    assert "'n' zorunlu" in err and "t(n: integer*" in err
    _, err = coerce_and_validate("t", schema, {"n": 1, "mode": "z"})
    assert "izin verilen" in err
    _, err = coerce_and_validate("t", schema, {"n": "abc"})
    assert "tam sayı" in err


class IntTool(Tool):
    name = "topla"
    description = "iki sayıyı toplar"
    parameters = {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"]}

    async def run(self, args, ctx):
        return ToolResult(content=str(args["a"] + args["b"]))


async def test_agent_coerces_harmless_slips_and_reports_real_errors(tmp_path):
    agent, be = make_agent(tmp_path, [
        {"tool_calls": [call("topla", {"a": "2", "b": "3"}, "c1")]},
        {"tool_calls": [call("topla", {"a": 1}, "c2")]},
        {"content": "bitti"}])
    agent.tools.builtin["topla"] = IntTool()
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "topla"}]))
    r = [e for e in evs if e["type"] == "tool_result"]
    assert r[0]["content"] == "5" and not r[0]["is_error"]
    assert r[1]["is_error"] and "'b' zorunlu" in r[1]["content"] and "topla(a: integer*, b: integer*)" in r[1]["content"]


# ============ loop detection ============
class ReadTool(Tool):
    name = "oku"
    description = "okur"
    parameters = {"type": "object", "properties": {"x": {"type": "string"}}}

    async def run(self, args, ctx):
        return ToolResult(content="aynı sonuç")


class WriteTool(Tool):
    name = "yaz"
    description = "yazar"
    parameters = {"type": "object", "properties": {"x": {"type": "string"}}}

    def is_mutating(self, args):
        return True

    async def run(self, args, ctx):
        return ToolResult(content="yazıldı")


async def test_identical_calls_are_nudged_then_stopped(tmp_path):
    turns = [{"tool_calls": [call("oku", {"x": "1"}, f"c{i}")]} for i in range(3)] + [{"content": "Eldeki sonuçla cevap"}]
    agent, be = make_agent(tmp_path, turns)
    agent.tools.builtin["oku"] = ReadTool()
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "oku"}]))
    results = [e["content"] for e in evs if e["type"] == "tool_result"]
    assert "Uyarı" not in results[0] and "Uyarı" in results[1]
    last = be.requests[3]
    assert last["tools"] is None and "tekrar sınırı" in last["messages"][-1]["content"]
    assert evs[-1]["content"] == "Eldeki sonuçla cevap"


async def test_repeating_after_a_change_is_repair_not_a_loop(tmp_path):
    seq = []
    for i in range(3):
        seq += [{"tool_calls": [call("oku", {"x": "1"}, f"r{i}")]}, {"tool_calls": [call("yaz", {"x": str(i)}, f"w{i}")]}]
    agent, be = make_agent(tmp_path, seq + [{"content": "bitti"}], max_steps=20)
    agent.tools.builtin["oku"], agent.tools.builtin["yaz"] = ReadTool(), WriteTool()
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "oku yaz"}]))
    assert evs[-1]["content"] == "bitti" and all(r["tools"] is not None for r in be.requests)


# ============ thinking ============
def test_think_splitter_across_chunk_boundaries():
    s = ThinkSplitter()
    parts = []
    for piece in ["<th", "ink>gizli ", "düşünce</th", "ink>\nCevap ", "burada"]:
        parts += s.feed(piece)
    parts += s.finish()
    assert "".join(t for k, t in parts if k == "think") == "gizli düşünce"
    assert "".join(t for k, t in parts if k == "text") == "Cevap burada"


def test_think_splitter_closing_tag_only():
    s = ThinkSplitter()
    parts = s.feed("hep düşünce</think>Gerçek cevap") + s.finish()
    assert "".join(t for k, t in parts if k == "think") == "hep düşünce" and "".join(t for k, t in parts if k == "text") == "Gerçek cevap"


async def test_thinking_is_never_part_of_the_answer(tmp_path):
    agent, be = make_agent(tmp_path, [{"thinking": "önce düşüneyim", "chunks": ["<think>iç ses</think>", "Net ", "cevap"]}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "soru"}]))
    assert "".join(e["text"] for e in evs if e["type"] == "delta") == "Net cevap"
    assert "".join(e["text"] for e in evs if e["type"] == "thinking") == "önce düşüneyimiç ses"
    assert all(e["step"] == 0 for e in evs if e["type"] == "thinking")
    assert evs[-1]["content"] == "Net cevap"
    msgs = evs[-1]["new_messages"]
    assert all("düşün" not in (m.get("content") or "") for m in msgs)  # never part of the answer ...
    assert msgs[-1]["_thinking"] == "önce düşüneyimiç ses"  # ... but carried (internal key) so the UI can persist it


# ============ tools offered ============
def test_is_chitchat():
    for t in ("merhaba", "Selam!", "nasılsın?", "teşekkürler", "neler yapabilirsin?", "sağ ol", "günaydın nasılsın"):
        assert is_chitchat(t), t
    for t in ("istanbul hava durumu", "6*7 kaç?", "merhaba bugün saat kaç", "https://x.com oku", "x", "dolar ne kadar", ""):
        assert not is_chitchat(t), t


async def test_no_tools_for_greeting_but_tools_for_work(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "Merhaba!"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "merhaba"}]))
    assert be.requests[0]["tools"] is None
    agent, be = make_agent(tmp_path, [{"content": "x"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 kaç eder?"}]))
    assert be.requests[0]["tools"]


def _schema(name, desc=""):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {"type": "object", "properties": {}}}}


def test_select_tools_trims_to_relevant_keeps_core():
    schemas = [_schema("calculator", "hesap"), _schema("web_search", "ara"), _schema("datetime", "saat"), _schema("url_reader", "oku")]
    schemas += [_schema(f"srv__tool{i}", f"genel araç {i}") for i in range(30)] + [_schema("srv__weather_forecast", "hava durumu tahmini")]
    offered, hidden = select_tools(schemas, "yarın istanbul hava durumu nasıl", 10)
    names = [s["function"]["name"] for s in offered]
    assert len(names) == 10 and hidden == len(schemas) - 10
    assert "srv__weather_forecast" in names and "calculator" in names and "web_search" in names


async def test_hidden_tool_is_still_callable_by_name(tmp_path):
    agent, be = make_agent(tmp_path, [{"tool_calls": [call("gizli_arac", {})]}, {"content": "tamam"}], max_offered_tools=5)
    for i in range(12):
        class T(Tool):
            name = f"arac_{i:02d}"
            description = "diğer"
            async def run(self, args, ctx):
                return ToolResult(content="x")
        agent.tools.builtin[T.name] = T()

    class Hidden(Tool):
        name = "gizli_arac"
        description = "zzz"
        async def run(self, args, ctx):
            return ToolResult(content="GİZLİ ÇALIŞTI")
    agent.tools.builtin["gizli_arac"] = Hidden()
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "bir iş yap"}]))
    assert len(be.requests[0]["tools"]) <= 5
    assert [e for e in evs if e["type"] == "tool_result"][0]["content"] == "GİZLİ ÇALIŞTI"


# ============ model capability driven behaviour ============
class OllamaLikeScripted(ScriptedBackend):
    def __init__(self, turns, caps, ctx=None):
        super().__init__(turns, EndpointConfig(id="oll", type="ollama", base_url="http://x"))
        self.caps, self.ctx = caps, ctx

    async def model_info(self, model):
        return {"capabilities": self.caps, "context_length": self.ctx}


def make_ollama_agent(tmp_path, turns, caps, ctx=None, **ep):
    cfg = make_config(tmp_path)
    cfg.endpoints = [EndpointConfig(id="oll", type="ollama", base_url="http://x", auto_discover=False, **ep)]
    cfg.models[0].endpoint = "oll"
    models = ModelRegistry(lambda: cfg)
    be = OllamaLikeScripted(turns, caps, ctx)
    models.set_backend("oll", be)
    return Agent(lambda: cfg, models, ToolRegistry(), services={}), be


async def test_auto_adapter_native_tools_when_model_has_tools_capability(tmp_path):
    agent, be = make_ollama_agent(tmp_path, [{"content": "x"}], ["completion", "tools"])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 hesapla"}]))
    assert be.requests[0]["tools"] and evs[0]["adapter"] == "openai_tools"


async def test_auto_adapter_strict_json_prompt_for_models_without_tools(tmp_path):
    agent, be = make_ollama_agent(tmp_path, [
        {"content": '{"name": "calculator", "arguments": {"expression": "6*7"}}'}, {"content": "42"}], ["completion"])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 hesapla"}]))
    assert evs[0]["adapter"] == "tagged_json" and be.requests[0]["tools"] is None
    assert '"name": "araç_adı"' in be.requests[0]["messages"][0]["content"] and "calculator" in be.requests[0]["messages"][0]["content"]
    assert [e for e in evs if e["type"] == "tool_result"][0]["content"].strip().endswith("42")


async def test_num_ctx_is_explicit_and_capped_by_model_limit_and_think_off(tmp_path):
    agent, be = make_ollama_agent(tmp_path, [{"content": "x"}], ["completion", "tools", "thinking"], ctx=4096, num_ctx=16384)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "soru"}]))
    o = be.requests[0]["options"]
    assert o["num_ctx"] == 4096 and o["think"] is False and o["max_tokens"] == 8192
    assert evs[0]["context"] == 4096


async def test_think_can_be_enabled_per_request(tmp_path):
    agent, be = make_ollama_agent(tmp_path, [{"content": "x"}], ["completion", "thinking"])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "soru"}], options={"think": True}))
    assert be.requests[0]["options"]["think"] is True


# ============ recoverable errors inside the loop ============
async def test_context_overflow_triggers_compaction_and_retry(tmp_path):
    agent, be = make_agent(tmp_path, [{"raise": ContextOverflow("sığmadı")}, {"content": "tamam"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert evs[-1]["content"] == "tamam" and any(e["type"] == "reset" for e in evs) and len(be.requests) == 2


async def test_tool_call_parse_error_retries_cooler_then_text_mode(tmp_path):
    agent, be = make_agent(tmp_path, [{"raise": ToolCallParseError("bozuk")}, {"raise": ToolCallParseError("bozuk")},
                                      {"content": "<tool_call>{\"name\": \"datetime\", \"arguments\": {}}</tool_call>"}, {"content": "bitti"}])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "saat kaç?"}]))
    assert be.requests[1]["options"]["temperature"] <= 0.2
    assert be.requests[1]["tools"] is not None and be.requests[2]["tools"] is None  # third attempt: strict JSON in the prompt
    assert evs[-1]["content"] == "bitti"


async def test_model_without_native_tools_is_remembered(tmp_path):
    from tilvar.types import ToolsNotSupported
    agent, be = make_agent(tmp_path, [{"raise": ToolsNotSupported("yok")}, {"content": "cevap"}, {"content": "yine cevap"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 hesapla"}]))
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 hesapla"}]))
    assert be.requests[1]["tools"] is None and be.requests[2]["tools"] is None


# ============ keepalive + cancellation ============
async def test_keepalive_events_during_long_silence():
    async def slow():
        await asyncio.sleep(0.35)
        yield {"type": "x"}
    kinds = [k async for k, _ in with_keepalive(slow(), 0.1)]
    assert kinds.count("keepalive") >= 2 and kinds[-1] == "ev"


async def test_cancelling_the_consumer_closes_the_backend_stream(tmp_path):
    agent, be = make_agent(tmp_path, [{"chunks": ["a "] * 200, "gap": 0.02}])

    async def consume():
        async for _ in with_keepalive(agent.run(AgentRequest(messages=[{"role": "user", "content": "soru"}]), LOCAL_PRINCIPAL), 5):
            pass
    t = asyncio.create_task(consume())
    await asyncio.sleep(0.25)
    t.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t
    await asyncio.sleep(0.05)
    assert be.closed == 1  # the backend generator (= HTTP request to Ollama) was closed mid-stream


async def test_agent_deadline_timeout_ends_gracefully(tmp_path):
    from tilvar.agent import AgentTimeout
    agent, be = make_agent(tmp_path, [{"sleep": 0.5, "content": "geç"}], timeout_seconds=0.1)
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "x"}]))
    assert evs[-1]["type"] == "final"  # v23: timeout ends gracefully with a final answer
