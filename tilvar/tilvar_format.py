"""Tilvar chat format: OpenAI-style messages -> the exact prompt Tilvar was trained on, and back.

Must match the training serializer (CaYaDev-TR-LM sft_format.py + data/gen_tool_traces.py):

    <|bos|><|system|>...<|end|>
    <|tools|>[{"name", "description", "parameters"}, ...]<|/tools|>
    <|user|>...<|end|>
    <|assistant|><|tool_call|>{"name": ..., "arguments": {...}}<|/tool_call|>     (no <|end|> after a call)
    <|tool_result|><|search|><|source|>[1] title · url\\ntext<|/source|>...<|/search|><|/tool_result|>
    <|assistant|>answer<|cite|>1<|/cite|><|end|>

One newline between turns. Non-search tool results are plain JSON inside <|tool_result|>.
Thinking mode: the prompt ends with <|assistant|><|think|>; the model writes steps and closes with <|/think|>.
Answers may start with <|no_tool|> (no listed tool fits) or <|ask|> (asks the user for missing info).
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import unicodedata
from dataclasses import dataclass

# Token ids in the Tilvar tokenizer (tilvar_48k). The backend checks them against the server at start-up.
SPECIAL_IDS = {"<|endoftext|>": 0, "<|bos|>": 1, "<|system|>": 2, "<|user|>": 3, "<|assistant|>": 4, "<|end|>": 5,
               "<|tool_call|>": 6, "<|tool_result|>": 7, "<|tools|>": 8, "<|think|>": 9, "<|/think|>": 10,
               "<|search|>": 11, "<|/tool_call|>": 15, "<|/tool_result|>": 16, "<|/tools|>": 17, "<|/search|>": 18,
               "<|cite|>": 20, "<|/cite|>": 21, "<|no_tool|>": 22, "<|ask|>": 23, "<|source|>": 24, "<|/source|>": 25}

DEFAULT_SEARCH_TOOLS = frozenset({"web_search", "search_docs", "image_search"})

# One search hit as the agent's web_search tool writes it: "1. title\n   URL: url\n   snippet"
_HIT = re.compile(r"^(\d+)\. (.*)\n   URL: (\S+)(?:\n   (.*))?$", re.M)


def clean(s) -> str:
    """Neutralises fake special markers in user/tool text (same rule as training)."""
    return unicodedata.normalize("NFC", str(s or "")).replace("<|", "‹|").replace("|>", "|›").strip()


def _text(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") in ("text", "input_text"))
    return str(content)


def tool_specs(tools) -> list[dict]:
    out = []
    for t in tools or []:
        fn = t.get("function") if isinstance(t, dict) and "function" in t else t
        if not isinstance(fn, dict) or not fn.get("name"):
            continue
        params = fn.get("parameters") or {"type": "object", "properties": {}}
        params = {"type": params.get("type", "object"), "properties": params.get("properties", {}),
                  "required": params.get("required", [])}
        out.append({"name": fn["name"], "description": fn.get("description", ""), "parameters": params})
    return out


def format_call(name: str, arguments) -> str:
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            arguments = {}
    if not isinstance(arguments, dict):
        arguments = {}
    return "<|tool_call|>" + json.dumps({"name": name, "arguments": arguments}, ensure_ascii=False) + "<|/tool_call|>"


def format_result(name: str, content: str, search_tools=DEFAULT_SEARCH_TOOLS) -> str:
    """Tool output -> the body of <|tool_result|>. Search hits become numbered <|source|> blocks."""
    text = _text(content)
    if name in search_tools:
        hits = list(_HIT.finditer(text))
        if hits:
            srcs = [f"<|source|>[{i}] {clean(m.group(2))} · {m.group(3)}\n{clean(m.group(4) or '')}<|/source|>"
                    for i, m in enumerate(hits, 1)]
            return "<|search|>" + "\n".join(srcs) + "<|/search|>"
        if not text.strip().startswith("Hata"):
            return "<|search|><|/search|>"
    s = text.strip()
    try:
        json.loads(s)
        return clean(s) if s.startswith(("{", "[")) else json.dumps({"result": clean(s)}, ensure_ascii=False)
    except (json.JSONDecodeError, ValueError):
        pass
    key = "error" if s.startswith(("Hata", "Error")) else "result"
    return json.dumps({key: clean(s)}, ensure_ascii=False)


def default_system(today: _dt.date | None = None) -> str:
    today = today or _dt.date.today()
    return f"Sen CaYaDev Tilvar'sın. Bugün: {today.isoformat()}."


def render(messages: list[dict], tools=None, *, think: bool = False, system_mode: str = "short",
           today: _dt.date | None = None, search_tools=DEFAULT_SEARCH_TOOLS) -> str:
    """OpenAI-format messages (system/user/assistant with tool_calls/tool) -> Tilvar prompt ending in <|assistant|>.

    system_mode: "short" = the short system prompt Tilvar was trained with (+ date);
                 "keep"  = the caller's system messages (merged into one);
                 "none"  = no system turn.
    """
    systems = [_text(m.get("content")) for m in messages if m.get("role") == "system" and _text(m.get("content")).strip()]
    parts: list[str] = []
    if system_mode == "short":
        parts.append("<|system|>" + clean(default_system(today)) + "<|end|>")
    elif system_mode == "keep" and systems:
        parts.append("<|system|>" + clean("\n\n".join(systems)) + "<|end|>")
    specs = tool_specs(tools)
    if specs:
        parts.append("<|tools|>" + json.dumps(specs, ensure_ascii=False) + "<|/tools|>")

    results = {m.get("tool_call_id"): m for m in messages if m.get("role") == "tool"}
    used: set = set()
    for m in messages:
        role = m.get("role")
        if role == "user":
            parts.append("<|user|>" + clean(_text(m.get("content"))) + "<|end|>")
        elif role == "assistant":
            calls = m.get("tool_calls") or []
            text = clean(_text(m.get("content")))
            if not calls:
                parts.append("<|assistant|>" + text + "<|end|>")
                continue
            if text:
                parts.append("<|assistant|>" + text + "<|end|>")
            for c in calls:
                fn = c.get("function") or {}
                parts.append("<|assistant|>" + format_call(fn.get("name", ""), fn.get("arguments")))
                r = results.get(c.get("id"))
                if r is not None:
                    used.add(id(r))
                    parts.append("<|tool_result|>" + format_result(r.get("name") or fn.get("name", ""), r.get("content"),
                                                                    search_tools) + "<|/tool_result|>")
        elif role == "tool" and id(m) not in used:
            # result without a matching call (should not happen): still show it to the model
            parts.append("<|tool_result|>" + format_result(m.get("name", ""), m.get("content"), search_tools) + "<|/tool_result|>")
    parts.append("<|assistant|>" + ("<|think|>" if think else ""))
    return "<|bos|>" + "\n".join(parts)


# ---------------------------------------------------------------- output side

_CITE = re.compile(r"<\|cite\|>\s*(\d+)\s*<\|/cite\|>")
_MARK = re.compile(r"<\|[a-z_/]+\|>")


def visible(raw: str) -> str:
    """Model answer text -> what the user sees: <|cite|>2<|/cite|> -> [2], other markers removed."""
    s = _CITE.sub(r" [\1]", raw)
    s = re.sub(r"<\|cite\|>[^<]*$", "", s)  # citation still being written
    return _MARK.sub("", s)


@dataclass
class OutputState:
    """Splits one streamed assistant turn into thinking / answer / tool call (by special token)."""

    thinking_mode: bool = False
    think: str = ""
    answer_raw: str = ""
    call_raw: str = ""
    in_call: bool = False
    call_done: bool = False
    shown: int = 0
    raw: str = ""  # everything generated so far, special tokens included (to continue a cut generation)
    think_tokens: int = 0

    def __post_init__(self):
        self.in_think = self.thinking_mode

    def feed_special(self, tok: str) -> bool:
        """Returns False when generation should stop."""
        self.raw += tok
        if tok == "<|think|>":
            self.in_think = True
        elif tok == "<|/think|>":
            self.in_think = False
        elif tok == "<|tool_call|>":
            self.in_call, self.in_think = True, False
        elif tok == "<|/tool_call|>":
            self.call_done = True
            return False
        elif tok in ("<|end|>", "<|endoftext|>"):
            return False
        elif tok in ("<|user|>", "<|assistant|>", "<|system|>", "<|tool_result|>", "<|bos|>"):
            return False  # the model started a new turn by itself: stop
        elif self.in_call:
            self.call_raw += tok
        elif not self.in_think:
            self.answer_raw += tok
        return True

    def feed_text(self, text: str) -> tuple[str, str]:
        """Returns (new thinking text, new visible answer text)."""
        self.raw += text
        if self.in_call:
            self.call_raw += text
            return "", ""
        if self.in_think:
            self.think += text
            self.think_tokens += 1
            return text, ""
        self.answer_raw += text
        return "", self.new_visible()

    def new_visible(self) -> str:
        v = visible(self.answer_raw)
        out = v[self.shown:]
        self.shown = max(self.shown, len(v))
        return out

    def final_answer(self) -> str:
        return visible(self.answer_raw).strip()

    def tool_call(self) -> dict | None:
        if not self.in_call:
            return None
        blob = self.call_raw.strip()
        try:
            obj = json.loads(blob)
        except json.JSONDecodeError:
            return {"name": "", "arguments": blob}
        if not isinstance(obj, dict):
            return {"name": "", "arguments": blob}
        args = obj.get("arguments", {})
        return {"name": str(obj.get("name") or ""),
                "arguments": args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)}
