"""Classify Ollama / OpenAI-compatible server errors into clear Turkish messages."""
from __future__ import annotations

import json

from ..types import (BackendError, ContextOverflow, ModelNotFound, OutOfMemory, ToolCallParseError,
                     ToolsNotSupported)


def extract_error(body: str) -> str:
    try:
        d = json.loads(body)
        if isinstance(d, dict):
            e = d.get("error", body)
            return e.get("message", str(e)) if isinstance(e, dict) else str(e)
    except Exception:
        pass
    return body


def classify(status: int, body: str, model: str, tools_offered: bool = False) -> tuple[BackendError, bool]:
    """Returns (exception, retryable)."""
    err = extract_error(body).strip()
    low = err.lower()
    if "does not support tools" in low or (tools_offered and "tool" in low and status in (400, 422) and "support" in low):
        return ToolsNotSupported(f"'{model}' modeli araç çağırmayı desteklemiyor.", 400), False
    if status == 404 or ("model" in low and ("not found" in low or "try pulling" in low)):
        return ModelNotFound(f"Model bulunamadı: {model}. Ollama'da yüklü değil; yüklemek için: ollama pull {model}", 404), False
    if any(k in low for k in ("out of memory", "requires more system memory", "cudamalloc failed", "unable to allocate",
                              "insufficient memory", "memory layout cannot be allocated", "failed to allocate", "oom")):
        return OutOfMemory(f"'{model}' modeli belleğe sığmadı (yetersiz RAM/VRAM). Daha küçük bir model, daha düşük "
                           f"num_ctx veya daha küçük bir nicemleme (ör. q4) deneyin. Ayrıntı: {err[:200]}", 507), False
    if any(k in low for k in ("no user query found", "context length", "context window", "exceeds the context",
                              "prompt is too long", "input length", "too many tokens", "maximum context")):
        return ContextOverflow("Konuşma modelin bağlam penceresine sığmadı (num_ctx). Sohbet otomatik kısaltılıyor; "
                               f"gerekirse num_ctx değerini artırın. Ayrıntı: {err[:160]}", 413), False
    if "error parsing tool call" in low or ("tool" in low and ("invalid character" in low or "unexpected end of json" in low)):
        return ToolCallParseError(f"Model geçersiz biçimde bir araç çağrısı üretti: {err[:200]}", 502), False
    retry_words = ("loading", "busy", "server busy", "connection refused", "eof", "unavailable", "overloaded",
                   "runner process has terminated", "timed out")
    if status in (429, 502, 503, 504) or (status >= 500 and any(k in low for k in retry_words)) or status >= 500:
        return BackendError(f"Model sunucusu hatası ({status}): {err[:300]}", 502), True
    return BackendError(f"Model sunucusu hatası ({status}): {err[:400]}", 502), False
