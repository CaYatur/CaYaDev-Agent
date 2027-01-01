"""Model backend interface + shared resilience helpers (idle timeouts, retries)."""
from __future__ import annotations

import asyncio
import contextlib
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Awaitable, Callable

from ..config import EndpointConfig
from ..types import BackendChunk, BackendError, StreamStalled

PROBE_EVERY = 5.0


class _Silence:
    """Marker yielded by iter_idle during silence (only when backend.silence_events)."""

    def __init__(self, seconds: float):
        self.seconds = seconds  # seconds of silence between liveness probes


class Retryable(Exception):
    def __init__(self, error: BackendError):
        super().__init__(str(error))
        self.error = error


class ChatBackend(ABC):
    def __init__(self, endpoint: EndpointConfig):
        self.endpoint = endpoint

    @abstractmethod
    def stream_chat(self, model: str, messages: list[dict], tools: list[dict] | None,
                    options: dict[str, Any]) -> AsyncIterator[BackendChunk]:
        """Stream one model turn. The last chunk has done=True."""

    async def list_models(self) -> list[str]:
        return []

    async def capabilities(self, model: str) -> list[str]:
        """Model capabilities, e.g. ["completion", "tools", "vision"] (Ollama /api/show)."""
        return []

    async def model_info(self, model: str) -> dict:
        """{"capabilities": [...], "context_length": int | None}"""
        return {"capabilities": await self.capabilities(model), "context_length": None}

    async def warm_up(self, model: str, num_ctx: int | None = None) -> bool:
        """Load the model into memory without generating. Returns True on success."""
        return False

    async def aclose(self) -> None:
        pass

    # ---------- resilience helpers ----------
    async def retrying(self, make_attempt: Callable[[], AsyncIterator[BackendChunk]]) -> AsyncIterator[BackendChunk]:
        """Run an attempt; on Retryable errors BEFORE any output was delivered, back off and retry.

        Resume-safe: once a content chunk reached the caller nothing is retried (no duplicated output,
        and tools are only executed after a step finished, so none can run twice).
        """
        ep = self.endpoint
        attempt = 0
        delivered = False
        while True:
            attempt += 1
            try:
                attempt_stream = make_attempt()
                async with contextlib.aclosing(attempt_stream):
                    async for chunk in attempt_stream:
                        if not chunk.notice:
                            delivered = True
                        yield chunk
                return
            except Retryable as r:
                if delivered or attempt > ep.max_retries:
                    raise r.error from None
                delay = min(30.0, ep.retry_backoff * (2 ** (attempt - 1)))
                yield BackendChunk(notice=f"{r.error} Yeniden deneniyor ({attempt}/{ep.max_retries}), {delay:.0f} sn sonra...")
                await asyncio.sleep(delay)

    async def iter_idle(self, lines: AsyncIterator[str], probe: Callable[[], Awaitable[bool]] | None = None) -> AsyncIterator[str]:
        """Iterate lines with a first-token budget and an inter-chunk idle budget (NOT a total timeout).

        During long silence the optional probe checks the server is still alive and fails fast if it is not.
        """
        ep = self.endpoint
        it = lines.__aiter__()
        first = True
        nxt: asyncio.Future | None = None
        try:
            while True:
                limit = ep.first_token_timeout if first else ep.idle_timeout
                waited = 0.0
                silent_total = 0.0
                nxt = asyncio.ensure_future(it.__anext__())
                while True:
                    tick = min(PROBE_EVERY, max(0.01, limit - waited)) if probe else limit
                    done, _ = await asyncio.wait({nxt}, timeout=tick)
                    if done:
                        break
                    waited += tick
                    if waited >= limit - 1e-9:
                        # Open stream, no error: some models buffer a whole tool call and stay silent while
                        # writing it. If the server still answers the liveness probe, keep waiting (the overall
                        # agent budget ends the run gracefully); only a dead server is a stall.
                        if probe and not first and await probe():
                            waited = 0.0
                            if getattr(self, "silence_events", False):
                                yield _Silence(silent_total + limit)
                            silent_total += limit
                            continue
                        nxt.cancel()
                        if first:
                            raise StreamStalled(f"Model {limit:.0f} sn içinde ilk cevabı vermedi (model yükleniyor, istem çok uzun veya bellek yetersiz "
                                                "olabilir). Bekleme süresi için first_token_timeout ayarını artırabilirsiniz.", 504)
                        raise StreamStalled(f"Model {limit:.0f} sn boyunca yanıt göndermedi; üretim yarıda kesildi (idle_timeout).", 504)
                    if getattr(self, "silence_events", False) and waited >= 2.0:
                        yield _Silence(silent_total + waited)
                    if probe and not await probe():
                        nxt.cancel()
                        raise BackendError("Model sunucusu yanıt vermeyi bıraktı (çökmüş veya kapanmış olabilir).", 503)
                try:
                    line = nxt.result()
                except StopAsyncIteration:
                    return
                first = False
                yield line
        finally:
            if nxt is not None and not nxt.done():
                nxt.cancel()
                with contextlib.suppress(BaseException):
                    await nxt


def content_text(content: Any) -> str:
    """OpenAI content may be a list of parts; keep the text parts."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") in ("text", "input_text"))
    return str(content)
