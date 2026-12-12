"""Context-window management: token estimates, smart truncation, folding of old tool steps, compaction."""
from __future__ import annotations

import json
import re
from typing import Any

from .backends.base import content_text

CHARS_PER_TOKEN = 3.0  # conservative for Turkish text and JSON


def estimate_tokens(text: str) -> int:
    return int(len(text or "") / CHARS_PER_TOKEN) + 1


def message_tokens(m: dict) -> int:
    n = 4 + estimate_tokens(content_text(m.get("content")))
    if m.get("tool_calls"):
        n += estimate_tokens(json.dumps(m["tool_calls"], ensure_ascii=False))
    if m.get("content") and isinstance(m["content"], list):
        n += 600 * sum(1 for p in m["content"] if isinstance(p, dict) and p.get("type") == "image_url")
    return n


def messages_tokens(messages: list[dict], tools: list[dict] | None = None) -> int:
    n = sum(message_tokens(m) for m in messages)
    if tools:
        n += estimate_tokens(json.dumps(tools, ensure_ascii=False))
    return n


def smart_truncate(text: str, max_chars: int) -> str:
    """Keep head and tail with an explicit note about what was left out."""
    if len(text) <= max_chars:
        return text
    head = int(max_chars * 0.65)
    tail = max_chars - head
    cut = len(text) - head - tail
    return f"{text[:head]}\n[... {cut} karakter atlandı ...]\n{text[-tail:]}"


def _one_line(s: str, n: int = 160) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def step_indexes(messages: list[dict]) -> list[int]:
    """Indexes of assistant messages that carry tool calls (one per agent step)."""
    return [i for i, m in enumerate(messages) if m.get("role") == "assistant" and m.get("tool_calls")]


def fold_old_steps(messages: list[dict], keep_recent: int = 2) -> tuple[list[dict], int]:
    """Replace each older tool step (assistant tool_calls + tool results) by ONE short assistant line."""
    idx = step_indexes(messages)
    old = idx[: max(0, len(idx) - keep_recent)]
    if not old:
        return messages, 0
    out: list[dict] = []
    skip: set[int] = set()
    folded = 0
    for i in old:
        m = messages[i]
        ids = {tc.get("id") for tc in m["tool_calls"]}
        lines = []
        j = i + 1
        results: dict[str, str] = {}
        while j < len(messages) and messages[j].get("role") == "tool":
            if messages[j].get("tool_call_id") in ids or True:
                results[messages[j].get("tool_call_id")] = content_text(messages[j].get("content"))
                skip.add(j)
            j += 1
        for tc in m["tool_calls"]:
            fn = tc["function"]
            lines.append(f"{fn['name']}({_one_line(fn.get('arguments', ''), 80)}) -> {_one_line(results.get(tc.get('id'), '?'), 140)}")
        messages[i] = {"role": "assistant", "content": "[Önceki araç adımı] " + " | ".join(lines)}
        folded += 1
    out = [m for k, m in enumerate(messages) if k not in skip]
    return out, folded


def shorten_longest(messages: list[dict], budget: int, tools_tokens: int, pinned: set[int]) -> int:
    """Shorten the longest non-pinned messages (head+tail, with a note) until under budget. Returns count."""
    n = 0
    while messages_tokens(messages) + tools_tokens > budget:
        cands = [(message_tokens(m), i) for i, m in enumerate(messages) if i not in pinned and len(content_text(m.get("content"))) > 600]
        if not cands:
            break
        _, i = max(cands)
        text = content_text(messages[i].get("content"))
        messages[i] = {**messages[i], "content": smart_truncate(text, max(400, len(text) // 2))}
        n += 1
        if n > 50:
            break
    return n


def drop_middle(messages: list[dict], budget: int, tools_tokens: int, pinned: set[int]) -> int:
    """Last resort: drop the oldest non-pinned messages (keeps system, current instruction, recent steps)."""
    dropped = 0
    while messages_tokens(messages) + tools_tokens > budget:
        victim = next((i for i in range(len(messages)) if i not in pinned and messages[i].get("role") != "system"), None)
        if victim is None:
            break
        del messages[victim]
        pinned = {p - 1 if p > victim else p for p in pinned}
        dropped += 1
    return dropped


def last_user_index(messages: list[dict]) -> int:
    return max((i for i, m in enumerate(messages) if m.get("role") == "user"), default=-1)


def compact_view(messages: list[dict], budget: int, tools_tokens: int = 0, keep_recent: int = 2) -> tuple[list[dict], dict]:
    """Pure (no model) compaction of what we SEND. Never mutates the input list."""
    stats = {"folded": 0, "shortened": 0, "dropped": 0}
    view = [dict(m) for m in messages]
    if messages_tokens(view) + tools_tokens <= budget:
        return view, stats
    view, stats["folded"] = fold_old_steps(view, keep_recent)
    pinned = {i for i, m in enumerate(view) if m.get("role") == "system"}
    lu = last_user_index(view)
    if lu >= 0:
        pinned.add(lu)
    stats["shortened"] = shorten_longest(view, budget, tools_tokens, pinned)
    # the current instruction itself may be huge (big attachments): shorten it only as a last resort
    if messages_tokens(view) + tools_tokens > budget:
        pinned_recent = set(pinned)
        for i in step_indexes(view)[-keep_recent:]:  # a recent step = the assistant call AND its tool results
            pinned_recent.add(i)
            j = i + 1
            while j < len(view) and view[j].get("role") == "tool":
                pinned_recent.add(j)
                j += 1
        stats["dropped"] = drop_middle(view, budget, tools_tokens, pinned_recent)
    if messages_tokens(view) + tools_tokens > budget:
        # giant current instruction (e.g. huge attachment): keep its beginning and end, never drop it
        lu = last_user_index(view)
        if lu >= 0:
            text = content_text(view[lu].get("content"))
            others = messages_tokens(view) - message_tokens(view[lu]) + tools_tokens
            room_chars = max(1500, int((budget - others) * CHARS_PER_TOKEN))
            if len(text) > room_chars:
                view[lu] = {**view[lu], "content": smart_truncate(text, room_chars)}
                stats["shortened"] += 1
    return view, stats


_DATA_URI = re.compile(r"data:([\w/+.\-]+);base64,[A-Za-z0-9+/=]{100,}")
_B64_RUN = re.compile(r"[A-Za-z0-9+/]{400,}={0,2}")


def clean_binary(text: str) -> str:
    """Replace data URIs and long base64 runs by a short note (they flood a small model's context)."""
    text = _DATA_URI.sub(lambda m: f"[veri atlandı, {m.group(1)}, {len(m.group(0)) * 3 // 4 // 1024} KB]", text)
    return _B64_RUN.sub(lambda m: f"[uzun base64 verisi atlandı, {len(m.group(0)) * 3 // 4 // 1024} KB]", text)


def render_for_summary(messages: list[dict], limit: int = 12000) -> str:
    lines = []
    for m in messages:
        role = {"user": "Kullanıcı", "assistant": "Asistan", "tool": "Araç sonucu", "system": "Sistem"}.get(m.get("role"), m.get("role"))
        txt = content_text(m.get("content"))
        if m.get("tool_calls"):
            txt += " [araç çağrısı: " + ", ".join(f"{t['function']['name']}({_one_line(t['function'].get('arguments', ''), 60)})" for t in m["tool_calls"]) + "]"
        lines.append(f"{role}: {_one_line(txt, 900)}")
    text = "\n".join(lines)
    return smart_truncate(text, limit)


SUMMARY_PROMPT = (
    "Aşağıdaki konuşmayı sonraki cevapların doğru verilebilmesi için kısaca özetle. Türkçe, madde madde yaz. "
    "Kullanıcının isteklerini, verilen kararları, önemli bilgi ve sayıları, dosya/araç sonuçlarının özünü ve "
    "henüz tamamlanmamış işleri koru. Yorum ekleme, uydurma."
)


def mechanical_summary(messages: list[dict]) -> str:
    """Fallback when the model cannot summarise: one line per message."""
    return render_for_summary(messages, 3000)
