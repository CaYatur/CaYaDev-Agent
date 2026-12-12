"""SSE helpers: keepalive pump so proxies/clients do not drop the connection during long prefill or tool runs."""
from __future__ import annotations

import asyncio
import contextlib
from typing import Any, AsyncIterator


async def with_keepalive(agen: AsyncIterator[Any], interval: float,
                         cancel: asyncio.Event | None = None) -> AsyncIterator[tuple[str, Any]]:
    """Yields ("ev", item) for each item of agen and ("keepalive", None) whenever nothing happened for 'interval' s.

    If 'cancel' is set (Stop button -> cancel endpoint) it yields ("cancelled", None) and returns; the producer is
    cancelled right away (this also cancels a running tool call).

    If the consumer goes away (client disconnect / Stop button -> CancelledError), the producer task is cancelled
    and agen is closed, which closes the HTTP stream to Ollama so it stops generating.
    """
    q: asyncio.Queue = asyncio.Queue()

    async def pump():
        try:
            async for ev in agen:
                await q.put(("ev", ev))
        except asyncio.CancelledError:
            raise
        except BaseException as e:  # noqa: BLE001 - re-raised in the consumer
            await q.put(("err", e))
        finally:
            await q.put(("end", None))

    task = asyncio.create_task(pump())
    try:
        while True:
            getter = asyncio.ensure_future(q.get())
            waiters = {getter}
            stopper = asyncio.ensure_future(cancel.wait()) if cancel is not None else None
            if stopper:
                waiters.add(stopper)
            try:
                done, _ = await asyncio.wait(waiters, timeout=interval, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for f in waiters:
                    if not f.done():
                        f.cancel()  # q.get() is cancel-safe: nothing is lost
            if stopper is not None and stopper in done and not (getter in done and not getter.cancelled() and cancel is None):
                yield "cancelled", None
                return
            if getter not in done:
                yield "keepalive", None
                continue
            kind, val = getter.result()
            if kind == "ev":
                yield "ev", val
            elif kind == "err":
                raise val
            else:
                return
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
        aclose = getattr(agen, "aclose", None)
        if aclose:
            with contextlib.suppress(Exception, asyncio.CancelledError):
                await aclose()
