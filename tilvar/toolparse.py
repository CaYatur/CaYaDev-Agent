"""Tolerant tool-call extraction, JSON repair and tool-name correction.

Small models emit tool calls in many shapes. Lessons applied from CaYaDev AI Hub: recover calls from
<tool_call> tags, fenced blocks, <function=name> tags, bare JSON and Python-style calls; repair single quotes,
unquoted keys, trailing commas and truncated output; correct invented tool names instead of ending the run.
"""
from __future__ import annotations

import ast
import difflib
import json
import re
from typing import Any

NAME_KEYS = ("name", "tool", "tool_name", "function_name", "function", "action")
ARG_KEYS = ("arguments", "parameters", "args", "input", "params", "action_input", "tool_input")


# ---------------- JSON repair ----------------
def _close_truncated(s: str) -> str:
    stack: list[str] = []
    in_str = False
    esc = False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack:
            stack.pop()
    out = s
    if in_str:
        out += '"'
    out = re.sub(r"[,:]\s*$", "", out.rstrip())
    if re.search(r'"\s*$', out) and out.rstrip().endswith('"') and stack and stack[-1] == "}":
        # dangling key without value: {"a": 1, "b"
        if re.search(r'[{,]\s*"[^"]*"\s*$', out):
            out = re.sub(r',?\s*"[^"]*"\s*$', "", out)
    return out + "".join(reversed(stack))


def repair_json(s: str) -> Any | None:
    """Parse JSON that may be slightly broken. Returns None when hopeless."""
    s = (s or "").strip()
    if not s:
        return None
    s = re.sub(r"^```(?:json|JSON)?\s*|\s*```$", "", s).strip()
    candidates = [s]
    s2 = re.sub(r",\s*([}\]])", r"\1", s)
    candidates.append(s2)
    for c in candidates:
        try:
            return json.loads(c)
        except (json.JSONDecodeError, ValueError):
            pass
    try:
        v = ast.literal_eval(s2)
        if isinstance(v, (dict, list)):
            return v
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        pass
    s3 = s2
    if "'" in s3 and s3.count('"') == 0:
        s3 = s3.replace("'", '"')
    s3 = re.sub(r"([{,]\s*)([A-Za-z_][\w\-]*)(\s*:)", r'\1"\2"\3', s3)
    s3 = re.sub(r"\bTrue\b", "true", s3)
    s3 = re.sub(r"\bFalse\b", "false", s3)
    s3 = re.sub(r"\bNone\b", "null", s3)
    for c in (s3, _close_truncated(s3), _close_truncated(s2)):
        c = re.sub(r",\s*([}\]])", r"\1", c)
        try:
            return json.loads(c)
        except (json.JSONDecodeError, ValueError):
            continue
    return None


def find_json_spans(text: str) -> list[tuple[int, int, Any]]:
    """Balanced {...} / [...] spans in free text that parse (after repair)."""
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in "{[":
            depth, in_str, esc, j = 0, False, False, i
            quote = ""
            while j < n:
                c = text[j]
                if in_str:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == quote:
                        in_str = False
                elif c in "\"'" and (c == '"' or text[j - 1 : j] in (":", "[", ",", "{", " ", "(")):
                    in_str, quote = True, c
                elif c in "{[":
                    depth += 1
                elif c in "}]":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            end = j + 1 if depth == 0 else n  # unterminated: take the rest (truncated output)
            obj = repair_json(text[i:end])
            if isinstance(obj, (dict, list)):
                out.append((i, end, obj))
                i = end
                continue
        i += 1
    return out


# ---------------- call shape normalisation ----------------
def _as_call(obj: Any, known: set[str] | None) -> dict | None:
    if not isinstance(obj, dict):
        return None
    fn = obj.get("function")
    if isinstance(fn, dict) and fn.get("name"):
        obj = fn
    name = None
    for k in NAME_KEYS:
        v = obj.get(k)
        if isinstance(v, str) and v.strip():
            name = v.strip()
            break
        if isinstance(v, dict) and isinstance(v.get("name"), str):
            name = v["name"]
            break
    if not name:
        return None
    args_key = next((k for k in ARG_KEYS if k in obj), None)
    if args_key is None and not (known and _norm(name) in {_norm(x) for x in known}):
        return None
    args = obj.get(args_key) if args_key else {}
    if isinstance(args, str):
        parsed = repair_json(args)
        args = parsed if isinstance(parsed, dict) else ({"input": args} if args.strip() else {})
    if args is None:
        args = {}
    if not isinstance(args, dict):
        args = {"input": args}
    return {"name": name, "arguments": args}


def _norm(n: str) -> str:
    return re.sub(r"[^a-z0-9]", "", n.lower())


def _calls_from_obj(obj: Any, known: set[str] | None) -> list[dict]:
    if isinstance(obj, list):
        out = []
        for x in obj:
            c = _as_call(x, known)
            if c:
                out.append(c)
        return out
    if isinstance(obj, dict):
        for k in ("tool_calls", "calls", "tools"):
            if isinstance(obj.get(k), list):
                return _calls_from_obj(obj[k], known)
        c = _as_call(obj, known)
        return [c] if c else []
    return []


_TAG_RE = re.compile(r"<tool_call>(.*?)(?:</tool_call>|$)", re.S | re.I)
_FUNC_RE = re.compile(r"<function(?:=|\s+name=\"?)([\w.\-]+)\"?\s*>(.*?)(?:</function>|$)", re.S | re.I)
_PARAM_RE = re.compile(r"<parameter(?:=|\s+name=\"?)([\w.\-]+)\"?\s*>\s*(.*?)\s*</parameter>", re.S | re.I)
_FENCE_RE = re.compile(r"```[\w\-]*\s*\n?(.*?)```", re.S)


def _coerce_scalar(v: str) -> Any:
    t = v.strip()
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if re.fullmatch(r"-?\d+\.\d+", t):
        return float(t)
    if t[:1] in "[{":
        r = repair_json(t)
        if r is not None:
            return r
    return v.strip()


def _py_calls(text: str, known: set[str]) -> list[tuple[int, int, dict]]:
    out = []
    for name in sorted(known, key=len, reverse=True):
        for m in re.finditer(r"(?<![\w.])" + re.escape(name) + r"\(", text):
            depth, j = 0, m.end() - 1
            in_str, quote = False, ""
            while j < len(text):
                c = text[j]
                if in_str:
                    if c == "\\":
                        j += 1
                    elif c == quote:
                        in_str = False
                elif c in "\"'":
                    in_str, quote = True, c
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth != 0:
                continue
            src = text[m.start() : j + 1]
            try:
                node = ast.parse(src, mode="eval").body
                args = {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords if kw.arg}
                if node.args and len(node.args) == 1 and not args:
                    args = {"input": ast.literal_eval(node.args[0])}
            except (SyntaxError, ValueError):
                continue
            out.append((m.start(), j + 1, {"name": name, "arguments": args}))
    return out


def extract_calls(text: str, known: set[str] | None = None) -> tuple[list[dict], str]:
    """Returns ([{name, arguments(dict)}], remaining_text_without_the_calls)."""
    text = text or ""
    known = set(known or [])
    calls: list[dict] = []
    spans: list[tuple[int, int]] = []

    for m in _TAG_RE.finditer(text):
        body = m.group(1).strip()
        found = _calls_from_obj(repair_json(body), known)
        if not found:
            fm = _FUNC_RE.search(body)
            if fm:
                found = [{"name": fm.group(1), "arguments": {k: _coerce_scalar(v) for k, v in _PARAM_RE.findall(fm.group(2))}}]
        if found:
            calls += found
            spans.append((m.start(), m.end()))
    for m in _FUNC_RE.finditer(text):
        if any(a <= m.start() < b for a, b in spans):
            continue
        body = m.group(2)
        params = {k: _coerce_scalar(v) for k, v in _PARAM_RE.findall(body)}
        if not params and body.strip().startswith(("{", "[")):
            r = repair_json(body.strip())
            params = r if isinstance(r, dict) else {}
        calls.append({"name": m.group(1), "arguments": params})
        spans.append((m.start(), m.end()))
    if not calls:
        for m in _FENCE_RE.finditer(text):
            found = _calls_from_obj(repair_json(m.group(1)), known)
            if found:
                calls += found
                spans.append((m.start(), m.end()))
    if not calls:
        for a, b, obj in find_json_spans(text):
            found = _calls_from_obj(obj, known)
            if found:
                calls += found
                spans.append((a, b))
    if not calls and known:
        for a, b, c in _py_calls(text, known):
            calls.append(c)
            spans.append((a, b))
    if not calls:
        return [], text
    spans.sort()
    rest, pos = [], 0
    for a, b in spans:
        if a >= pos:
            rest.append(text[pos:a])
            pos = max(pos, b)
    rest.append(text[pos:])
    return calls, "".join(rest).strip()


# ---------------- tool names ----------------
def suggest_names(name: str, names: list[str], n: int = 5) -> list[str]:
    key = _norm(name)
    scored = []
    for cand in names:
        ck = _norm(cand)
        r = difflib.SequenceMatcher(None, key, ck).ratio()
        if key and (key in ck or ck in key):
            r = max(r, 0.75)
        tail = _norm(cand.split("__")[-1])
        r = max(r, difflib.SequenceMatcher(None, key, tail).ratio())
        scored.append((r, cand))
    scored.sort(reverse=True)
    return [c for r, c in scored if r >= 0.3][:n]


def resolve_tool_name(name: str, names: list[str]) -> tuple[str | None, list[str]]:
    """(resolved_name | None, suggestions). Fixes case, separators, prefixes and near-miss spellings."""
    if name in names:
        return name, []
    base = name.split(".")[-1] if "." in name and name.split(".")[0] in ("functions", "tools", "tool", "function") else name
    base = re.sub(r"^(functions?|tools?)[:/]", "", base)
    if base in names:
        return base, []
    nk = _norm(base)
    exact = [c for c in names if _norm(c) == nk]
    if len(exact) == 1:
        return exact[0], []
    tails = [c for c in names if _norm(c.split("__")[-1]) == nk]  # MCP: "get_current_time" for "time__get_current_time"
    if len(tails) == 1:
        return tails[0], []
    sugg = suggest_names(base, names)
    if sugg:
        top = difflib.SequenceMatcher(None, nk, _norm(sugg[0])).ratio()
        second = difflib.SequenceMatcher(None, nk, _norm(sugg[1])).ratio() if len(sugg) > 1 else 0
        if top >= 0.8 and top - second >= 0.1:
            return sugg[0], sugg
    return None, sugg
