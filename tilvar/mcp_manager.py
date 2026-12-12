"""MCP client manager: connects to MCP servers from config and exposes their tools.

Each server lives in its own asyncio task (MCP SDK contexts must be opened and
closed in the same task). Tool names are prefixed: <server>__<tool>.
Works with the official "mcp" package (1.x and 2.x).
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from contextlib import AsyncExitStack
from typing import Any

from .config import McpServerConfig
from .mcp_presets import resolve_launch
from .tools.base import Tool, ToolContext, ToolResult

log = logging.getLogger("tilvar.mcp")


def _safe_name(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", s)[:64]


class McpTool(Tool):
    source = "mcp"

    def __init__(self, conn: "McpConnection", tool: Any):
        self.conn = conn
        self.remote_name = tool.name
        self.name = _safe_name(f"{conn.cfg.name}__{tool.name}")
        self.description = (tool.description or f"MCP aracı: {tool.name}") + f" [MCP: {conn.cfg.name}]"
        self.parameters = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {"type": "object", "properties": {}}
        self.sensitive = conn.cfg.sensitive
        ann = getattr(tool, "annotations", None)
        self.read_only = bool(getattr(ann, "readOnlyHint", False)) if ann is not None else False

    def is_mutating(self, args: dict) -> bool:
        return not self.read_only  # unknown MCP tools are assumed to change something

    async def run(self, args: dict, ctx: ToolContext) -> ToolResult:
        return await self.conn.call(self.remote_name, args)


class McpConnection:
    def __init__(self, cfg: McpServerConfig, on_change=None):
        self.cfg = cfg
        self.on_change = on_change
        self.session = None
        self.tools: list[McpTool] = []
        self.status = "başlatılıyor"
        self._stop = asyncio.Event()
        self._ready = asyncio.Event()
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._main(), name=f"mcp-{self.cfg.name}")

    async def wait_ready(self, timeout: float) -> None:
        try:
            await asyncio.wait_for(self._ready.wait(), timeout)
        except asyncio.TimeoutError:
            self.status = "zaman aşımı"

    async def _open_transport(self, stack: AsyncExitStack):
        if self.cfg.transport == "stdio":
            from mcp import StdioServerParameters
            from mcp.client.stdio import stdio_client
            env = {**os.environ, **self.cfg.env}
            command, args = resolve_launch(self.cfg.command, self.cfg.args)
            params = StdioServerParameters(command=command, args=args, env=env, cwd=self.cfg.cwd or None)
            streams = await stack.enter_async_context(stdio_client(params))
        else:
            import mcp.client.streamable_http as sh
            if hasattr(sh, "streamable_http_client"):  # mcp 2.x
                http_client = None
                if self.cfg.headers:
                    http_client = await stack.enter_async_context(sh.create_mcp_http_client(headers=self.cfg.headers))
                streams = await stack.enter_async_context(sh.streamable_http_client(self.cfg.url, http_client=http_client))
            else:  # mcp 1.x
                streams = await stack.enter_async_context(sh.streamablehttp_client(self.cfg.url, headers=self.cfg.headers or None))
        return streams[0], streams[1]

    async def _main(self) -> None:
        from mcp import ClientSession
        try:
            async with AsyncExitStack() as stack:
                read, write = await self._open_transport(stack)
                session = await stack.enter_async_context(ClientSession(read, write))
                await asyncio.wait_for(session.initialize(), self.cfg.timeout)
                listed = await asyncio.wait_for(session.list_tools(), self.cfg.timeout)
                self.session = session
                self.tools = [McpTool(self, t) for t in listed.tools]
                self.status = f"bağlı ({len(self.tools)} araç)"
                if self.on_change:
                    self.on_change()
                log.info("MCP sunucusu bağlandı: %s, %d araç", self.cfg.name, len(self.tools))
                self._ready.set()
                await self._stop.wait()
        except Exception as e:
            self.status = f"hata: {type(e).__name__}: {str(e)[:200] or 'başlatılamadı'}"
            log.error("MCP sunucusu başlatılamadı (%s): %s", self.cfg.name, e)
        finally:
            self.session = None
            self._ready.set()

    async def call(self, name: str, args: dict) -> ToolResult:
        if self.session is None:
            return ToolResult(content=f"Hata: MCP sunucusu bağlı değil ({self.cfg.name}).", is_error=True)
        try:
            res = await asyncio.wait_for(self.session.call_tool(name, args), self.cfg.timeout)
        except Exception as e:
            return ToolResult(content=f"Hata: MCP aracı çalıştırılamadı ({type(e).__name__}).", is_error=True)
        parts = []
        for c in getattr(res, "content", None) or []:
            t = getattr(c, "text", None)
            parts.append(t if t is not None else f"[{getattr(c, 'type', 'içerik')}]")
        if not parts and getattr(res, "structuredContent", None):
            parts.append(str(res.structuredContent))
        return ToolResult(content="\n".join(parts) or "(boş sonuç)", is_error=bool(getattr(res, "isError", False)))

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, 10)
            except (asyncio.TimeoutError, Exception):
                self._task.cancel()


class McpManager:
    def __init__(self, tool_registry):
        self.registry = tool_registry
        self.connections: dict[str, McpConnection] = {}

    async def start(self, servers: list[McpServerConfig], wait: bool = True) -> None:
        """wait=False: do not block (the app starts even if an MCP server is slow or broken);
        tools appear in the registry as each server becomes ready."""
        for cfg in servers:
            if cfg.enabled:
                conn = McpConnection(cfg, on_change=self._publish)
                self.connections[cfg.name] = conn
                conn.start()
        if wait:
            await asyncio.gather(*(c.wait_ready(c.cfg.timeout) for c in self.connections.values()))
        self._publish()

    def _publish(self) -> None:
        tools = {}
        for c in self.connections.values():
            for t in c.tools:
                tools[t.name] = t
        self.registry.mcp_tools = tools

    async def stop(self) -> None:
        await asyncio.gather(*(c.stop() for c in self.connections.values()), return_exceptions=True)
        self.connections.clear()
        self.registry.mcp_tools = {}

    async def reload(self, servers: list[McpServerConfig], wait: bool = True) -> None:
        await self.stop()
        await self.start(servers, wait=wait)

    def status(self) -> dict[str, dict]:
        return {n: {"status": c.status, "ok": c.status.startswith("bağlı"), "tools": [t.name for t in c.tools]}
                for n, c in self.connections.items()}
