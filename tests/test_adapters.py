import json

import pytest

from tilvar.adapters import get_adapter, list_adapters


def test_registry_lists_builtins():
    assert {"openai_tools", "tagged_json"} <= set(list_adapters())
    with pytest.raises(KeyError):
        get_adapter("yok")


def test_openai_native_calls_normalized():
    a = get_adapter("openai_tools")
    # Ollama style: dict arguments, no id
    t = a.parse("", [{"function": {"name": "calculator", "arguments": {"expression": "2+2"}}}])
    assert len(t.tool_calls) == 1
    c = t.tool_calls[0]
    assert c.name == "calculator" and json.loads(c.arguments) == {"expression": "2+2"} and c.id.startswith("call_")
    # OpenAI style: string args with id
    t = a.parse("x", [{"id": "abc", "type": "function", "function": {"name": "f", "arguments": "{\"a\":1}"}}])
    assert t.tool_calls[0].id == "abc" and t.content == "x"


def test_openai_json_in_content_fallback():
    a = get_adapter("openai_tools")
    t = a.parse('{"name": "web_search", "arguments": {"query": "ankara"}}', [])
    assert t.tool_calls[0].name == "web_search" and t.content == ""
    t = a.parse('Bakıyorum <tool_call>{"name":"datetime","arguments":{}}</tool_call>', [])
    assert t.tool_calls[0].name == "datetime" and t.content == "Bakıyorum"
    t = a.parse("Normal cevap {değil json", [])
    assert t.tool_calls == [] and t.content == "Normal cevap {değil json"
    off = get_adapter("openai_tools", {"parse_json_in_content": False})
    assert off.parse('{"name": "x", "arguments": {}}', []).tool_calls == []


def test_openai_stream_parser_holds_json_only():
    p = get_adapter("openai_tools").stream_parser()
    assert p.feed("Merhaba") == "Merhaba"
    p = get_adapter("openai_tools").stream_parser()
    assert p.feed('  {"name"') == "" and p.feed(': "x"}') == ""


def test_tagged_json_roundtrip_and_custom_markers():
    a = get_adapter("tagged_json", {"call_start": "[[ARAC]]", "call_end": "[[/ARAC]]"})
    assert a.native_tools is False
    tools = [{"type": "function", "function": {"name": "calculator", "parameters": {}}}]
    msgs, sent_tools = a.prepare([{"role": "system", "content": "S"}, {"role": "user", "content": "u"}], tools)
    assert sent_tools is None and "[[ARAC]]" in msgs[0]["content"] and "calculator" in msgs[0]["content"]
    t = a.parse('Hesaplıyorum [[ARAC]]{"name":"calculator","arguments":{"expression":"1+1"}}[[/ARAC]]', [])
    assert t.tool_calls[0].name == "calculator" and t.content == "Hesaplıyorum"
    # history conversion: assistant tool_calls + tool results become text
    hist = [{"role": "assistant", "content": None, "tool_calls": [t.tool_calls[0].to_openai()]},
            {"role": "tool", "tool_call_id": t.tool_calls[0].id, "content": "2"}]
    msgs, _ = a.prepare(hist, [])
    assert "[[ARAC]]" in msgs[0]["content"] and msgs[1]["role"] == "user" and "2" in msgs[1]["content"]


def test_tagged_stream_parser_hides_markup():
    p = get_adapter("tagged_json").stream_parser()
    out = p.feed("Tamam <tool") + p.feed('_call>{"name":"x"}') + p.feed("</tool_call>") + p.finish()
    assert out == "Tamam "
    p = get_adapter("tagged_json").stream_parser()
    assert p.feed("a <to") + p.feed("p") + p.finish() == "a <top"
