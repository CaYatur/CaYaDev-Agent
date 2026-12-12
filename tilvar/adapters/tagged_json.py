"""Generic text-based adapter: tool calls written in the text between markers.

Use this for models WITHOUT native tool support in their chat template. All
markers/templates come from adapter_options, nothing is hard-coded to one model:

  adapter: tagged_json
  adapter_options:
    call_start: "<tool_call>"
    call_end: "</tool_call>"
    result_start: "<tool_response>"
    result_end: "</tool_response>"
    result_role: "user"          # role used to feed tool results back
    tools_prompt: "...{tools}..." # optional custom instruction text

Inside the markers the model writes JSON: {"name": "...", "arguments": {...}}.
For Tilvar's own special tokens, either configure the markers here or copy
tilvar_template.py and implement a dedicated adapter.
"""
from __future__ import annotations

import json
import re

from ..toolparse import extract_calls
from ..types import ToolCall
from .base import ParsedTurn, StreamParser, ToolCallAdapter, new_call_id, normalize_arguments, register_adapter

DEFAULT_TOOLS_PROMPT = (
    "Aşağıdaki araçları kullanabilirsin. Bir araç gerekiyorsa SADECE şu biçimde, başka hiçbir metin eklemeden yaz:\n"
    "{call_start}{{\"name\": \"araç_adı\", \"arguments\": {{...}}}}{call_end}\n"
    "Araç adı aşağıdaki listedeki adlardan BİRİ olmalı (uydurma). Argümanlar şemaya uymalı. "
    "Araç sonucu {result_start}...{result_end} içinde gelir; sonucu aldıktan sonra normal metinle cevap ver. "
    "Araç gerekmiyorsa araç çağırmadan normal cevap ver. Araçlar:\n{tools}"
)


class _MarkerParser(StreamParser):
    def __init__(self, start: str):
        self.start = start
        self.buf = ""
        self.holding = False

    def feed(self, text: str) -> str:
        if self.holding:
            self.buf += text
            return ""
        self.buf += text
        idx = self.buf.find(self.start)
        if idx >= 0:
            out = self.buf[:idx]
            self.buf = self.buf[idx:]
            self.holding = True
            return out
        # keep a tail that could be the beginning of the start marker
        keep = 0
        for k in range(1, len(self.start)):
            if self.buf.endswith(self.start[:k]):
                keep = k
        out = self.buf[: len(self.buf) - keep] if keep else self.buf
        self.buf = self.buf[len(out):]
        return out

    def finish(self) -> str:
        if self.holding:
            return ""
        out, self.buf = self.buf, ""
        return out


@register_adapter("tagged_json")
class TaggedJsonAdapter(ToolCallAdapter):
    @property
    def native_tools(self) -> bool:
        return False

    @property
    def cs(self) -> str:
        return self.options.get("call_start", "<tool_call>")

    @property
    def ce(self) -> str:
        return self.options.get("call_end", "</tool_call>")

    def prepare(self, messages, tools):
        rs = self.options.get("result_start", "<tool_response>")
        re_ = self.options.get("result_end", "</tool_response>")
        role = self.options.get("result_role", "user")
        out: list[dict] = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                parts = [m.get("content") or ""]
                for tc in m["tool_calls"]:
                    fn = tc["function"]
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except json.JSONDecodeError:
                        args = fn.get("arguments")
                    parts.append(self.cs + json.dumps({"name": fn["name"], "arguments": args}, ensure_ascii=False) + self.ce)
                out.append({"role": "assistant", "content": "".join(parts)})
            elif m["role"] == "tool":
                out.append({"role": role, "content": f"{rs}{m.get('content') or ''}{re_}"})
            else:
                out.append({k: v for k, v in m.items() if k in ("role", "content")})
        if tools:
            spec = "\n".join(json.dumps(t["function"], ensure_ascii=False) for t in tools)
            tpl = self.options.get("tools_prompt", DEFAULT_TOOLS_PROMPT)
            instr = tpl.format(tools=spec, call_start=self.cs, call_end=self.ce, result_start=rs, result_end=re_)
            if out and out[0]["role"] == "system":
                out[0] = {"role": "system", "content": out[0]["content"] + "\n\n" + instr}
            else:
                out.insert(0, {"role": "system", "content": instr})
        return out, None

    def stream_parser(self) -> StreamParser:
        return _MarkerParser(self.cs)

    def parse(self, text, native_tool_calls):
        pattern = re.compile(re.escape(self.cs) + r"(.*?)(?:" + re.escape(self.ce) + r"|$)", re.S)
        calls = []
        for m in pattern.finditer(text or ""):
            blob = m.group(1).strip()
            try:
                obj = json.loads(blob)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj.get("name"):
                calls.append(ToolCall(id=new_call_id(), name=str(obj["name"]),
                                      arguments=normalize_arguments(obj.get("arguments", {}))))
        content = pattern.sub("", text or "").strip() if calls else (text or "")
        if not calls:  # tolerant fallback: bare JSON, fenced JSON, <function=...>, python style (with JSON repair)
            found, rest = extract_calls(text or "", self.known)
            if found:
                calls = [ToolCall(id=new_call_id(), name=c["name"], arguments=normalize_arguments(c["arguments"])) for c in found]
                content = rest
        return ParsedTurn(content=content, tool_calls=calls)
