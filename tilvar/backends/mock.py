"""Mock model backend: deterministic, no real model needed.

Used by the tests and selectable in config (type: mock) so the UI and the API
can be demoed without Ollama. Behaviour (on the last user message):
  - Mentions a tool name, or keywords (hesapla / saat / tarih / ara / http...) -> calls tools
    (several at once if several match: useful for mixed server+client tests)
  - After tool results -> final answer quoting the results
  - Otherwise a short Turkish reply; unknown questions -> "Bilmiyorum."
"""
from __future__ import annotations

import asyncio
import json
import re
import uuid
from typing import AsyncIterator

from ..types import BackendChunk
from ..multimodal import image_urls
from .base import ChatBackend, content_text

MOCK_MODELS = ["tilvar-mock"]


def _args_for(tool: dict, text: str) -> dict:
    fn = tool["function"]
    name = fn["name"]
    props = (fn.get("parameters") or {}).get("properties", {})
    if name == "calculator":
        m = re.findall(r"[\d\.\s\+\-\*/\(\)\^%x×]+", text)
        expr = max(m, key=lambda s: len(s.strip())).strip() if m else "1+1"
        return {"expression": expr}
    if name == "url_reader":
        m = re.search(r"https?://\S+", text)
        return {"url": m.group(0).rstrip(".,)") if m else "https://example.com"}
    if name == "datetime":
        return {}
    args = {}
    for p, spec in props.items():
        if spec.get("type", "string") == "string":
            args[p] = text[:200]
    return args


_KEYWORDS = {
    "calculator": ("hesapla", "kaç eder", "calculate"),
    "datetime": ("saat kaç", "bugün", "tarih", "what time"),
    "web_search": ("ara:", "internette ara", "web'de ara", "search"),
    "url_reader": ("http://", "https://"),
}


class MockBackend(ChatBackend):
    delay = 0.01

    async def list_models(self) -> list[str]:
        return list(MOCK_MODELS)

    async def stream_chat(self, model, messages, tools, options) -> AsyncIterator[BackendChunk]:
        last = messages[-1] if messages else {"role": "user", "content": ""}
        if last["role"] == "tool":
            results = []
            names = {tc.get("id"): tc["function"]["name"] for m in messages for tc in (m.get("tool_calls") or [])}
            for m in reversed(messages):
                if m["role"] != "tool":
                    break
                results.append(f"- {m.get('name') or names.get(m.get('tool_call_id'), 'araç')}: {content_text(m.get('content'))[:300]}")
            text = "Araç sonuçlarına göre:\n" + "\n".join(reversed(results))
            async for c in self._emit(text):
                yield c
            return
        user_text = content_text(last.get("content")) if last["role"] == "user" else ""
        low = user_text.lower()
        imgs = image_urls(last.get("content")) if last["role"] == "user" else []
        files = re.findall(r"--- Ek dosya: (.+?) \(", user_text)
        if imgs or files:
            parts = []
            if files:
                parts.append("Ek dosyalar: " + ", ".join(files))
            if imgs:
                parts.append(f"{len(imgs)} resim aldım (sahte görsel model; içeriği yorumlayamam)")
            async for c in self._emit("Mesajınızı aldım. " + "; ".join(parts) + "."):
                yield c
            return
        if "tablo" in low:  # markdown table; rows separated by blank lines (small-model quirk) to exercise normalisation
            text = ("Haftalık plan tablosu:\n\n| Gün | Görev | Süre |\n\n|-----|-------|------|\n\n| Pazartesi | Kod incelemesi | 2 saat |\n\n"
                    "| Salı | Toplantı | 1 saat |\n\n| Çarşamba | Dokümantasyon | 3 saat |\n\nBaşka bir şey ister misin?")
            async for c in self._emit(text):
                yield c
            return
        if "düşün" in low:  # reasoning model demo: thinking field + answer
            for w in ("Kullanıcı bir soru sordu. ", "Önce adımları sıralayayım, ", "sonra kısa cevap vereyim."):
                await asyncio.sleep(self.delay)
                yield BackendChunk(thinking=w)
            async for c in self._emit("Kısaca: önce planla, sonra uygula."):
                yield c
            return
        if "uzun" in low:  # slow, long answer: lets the UI show tok/s and the Stop button
            text = " ".join(f"Bu uzun cevabın {i}. cümlesidir." for i in range(1, 400))
            slow = self.delay
            self.delay = 0.04
            try:
                async for c in self._emit(text):
                    yield c
            finally:
                self.delay = slow
            return
        calls = []
        for t in tools or []:
            name = t["function"]["name"]
            if name.lower() in low or any(k in low for k in _KEYWORDS.get(name, ())):
                calls.append({"id": "call_" + uuid.uuid4().hex[:12],
                              "function": {"name": name, "arguments": json.dumps(_args_for(t, user_text), ensure_ascii=False)}})
        if calls:
            await asyncio.sleep(self.delay)
            yield BackendChunk(tool_calls=calls, done=True, finish_reason="stop",
                               usage={"prompt_tokens": 10, "completion_tokens": 5})
            return
        if any(w in low for w in ("merhaba", "selam", "hello")):
            text = "Merhaba! Ben sahte (mock) model arka ucuyum. Gerçek model yerine test için cevap veriyorum."
        else:
            text = "Bu konuda elimde doğrulanmış bir bilgi yok. Bilmiyorum."
        async for c in self._emit(text):
            yield c

    async def _emit(self, text: str):
        words = re.findall(r"\S+\s*|\s+", text)
        for w in words:
            await asyncio.sleep(self.delay)
            yield BackendChunk(text=w)
        yield BackendChunk(done=True, finish_reason="stop", usage={"prompt_tokens": 10, "completion_tokens": len(words)})


class ScriptedBackend(ChatBackend):
    """Test helper: returns pre-defined turns in order and records the requests.

    Turn keys: content, tool_calls, raise, sleep (before the first chunk), thinking, finish ("length"),
    usage, notice, chunks (list of text pieces instead of splitting content), gap (sleep between pieces).
    """

    def __init__(self, turns: list[dict], endpoint=None):
        from ..config import EndpointConfig
        super().__init__(endpoint or EndpointConfig(id="scripted", type="mock"))
        self.turns = list(turns)
        self.requests: list[dict] = []
        self.closed = 0  # generators closed early (client cancelled)

    async def stream_chat(self, model, messages, tools, options):
        self.requests.append({"messages": [dict(m) for m in messages], "tools": tools, "options": dict(options)})
        turn = self.turns.pop(0) if self.turns else {"content": "son"}
        finished = False
        try:
            if turn.get("raise"):
                raise turn["raise"]
            if turn.get("sleep"):
                await asyncio.sleep(turn["sleep"])
            if turn.get("notice"):
                yield BackendChunk(notice=turn["notice"])
            if turn.get("thinking"):
                yield BackendChunk(thinking=turn["thinking"])
            pieces = turn.get("chunks") or re.findall(r"\S+\s*|\s+", turn.get("content", ""))
            for piece in pieces:
                if turn.get("gap"):
                    await asyncio.sleep(turn["gap"])
                yield BackendChunk(text=piece)
            finished = True
            yield BackendChunk(tool_calls=turn.get("tool_calls", []), done=True, finish_reason=turn.get("finish", "stop"),
                               usage=turn.get("usage", {"prompt_tokens": 1, "completion_tokens": 1}))
        finally:
            if not finished:
                self.closed += 1
