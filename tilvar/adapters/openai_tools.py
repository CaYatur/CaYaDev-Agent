"""Default adapter: OpenAI / Ollama native "tools" + "tool_calls".

Small models sometimes print the call as JSON text instead of a native call;
with option parse_json_in_content (default true) such output is recovered:
  {"name": "calculator", "arguments": {...}}   or   <tool_call>{...}</tool_call>
"""
from __future__ import annotations

from ..toolparse import extract_calls

from ..types import ToolCall
from .base import ParsedTurn, StreamParser, ToolCallAdapter, new_call_id, normalize_arguments, register_adapter

_HOLD_PREFIXES = ("{", "[{", "<tool_call>", "<function", "<|tool_call", "```json", "```tool")


class _HoldJsonParser(StreamParser):
    """Holds back output that starts like a JSON/tagged tool call until the step ends."""

    def __init__(self):
        self.buf = ""
        self.mode = "undecided"  # undecided | pass | hold

    def feed(self, text: str) -> str:
        if self.mode == "pass":
            return text
        self.buf += text
        if self.mode == "hold":
            return ""
        stripped = self.buf.lstrip()
        if not stripped:
            return ""
        if stripped.startswith(_HOLD_PREFIXES):
            self.mode = "hold"
            return ""
        if any(p.startswith(stripped) for p in _HOLD_PREFIXES):
            return ""  # might still become a tag / fence
        self.mode = "pass"
        out, self.buf = self.buf, ""
        return out

    def finish(self) -> str:
        return ""  # held text is handled by parse()


@register_adapter("openai_tools")
class OpenAIToolsAdapter(ToolCallAdapter):
    def stream_parser(self) -> StreamParser:
        if self.options.get("parse_json_in_content", True):
            return _HoldJsonParser()
        return StreamParser()

    def parse(self, text: str, native_tool_calls: list[dict]) -> ParsedTurn:
        calls: list[ToolCall] = []
        for raw in native_tool_calls or []:
            fn = raw.get("function") or raw
            name = fn.get("name")
            if not name:
                continue
            calls.append(ToolCall(id=raw.get("id") or new_call_id(), name=name,
                                  arguments=normalize_arguments(fn.get("arguments"))))
        if calls or not self.options.get("parse_json_in_content", True):
            return ParsedTurn(content=text or "", tool_calls=calls)
        return self._parse_text_calls(text or "")

    def _parse_text_calls(self, text: str) -> ParsedTurn:
        found, rest = extract_calls(text, self.known)
        if not found:
            return ParsedTurn(content=text)
        return ParsedTurn(content=rest, tool_calls=[ToolCall(id=new_call_id(), name=c["name"], arguments=normalize_arguments(c["arguments"]))
                                                   for c in found])
