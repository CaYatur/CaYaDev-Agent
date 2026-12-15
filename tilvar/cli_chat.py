"""Terminal chat: python -m tilvar chat [--model ID] [--think] [--no-tools] [--config PATH]

Runs the same agent as the web UI and the API in this process (no server needed): streamed answer, tool calls and
their results, sources. MCP servers are not started here. Commands: /yeni (new chat), /model ID, /dusun (thinking
on/off), /araclar (tools on/off), /cik (quit). Ctrl+C stops the current answer.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

DIM, BOLD, RED, RESET = "\033[2m", "\033[1m", "\033[31m", "\033[0m"


def _short(s: str, n: int = 160) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


class TerminalChat:
    def __init__(self, store, model: str | None, think: bool, tools: bool, out=None):
        from .agent import Agent
        from .backends.registry import ModelRegistry
        from .db import Database
        from .tools import ToolRegistry

        self.store = store
        self.db = Database(store.config.data_path() / "tilvar.db")
        self.models = ModelRegistry(lambda: self.store.config)
        self.agent = Agent(lambda: self.store.config, self.models, ToolRegistry(),
                           services={"db": self.db, "config_path": self.store.path, "approvals_enabled": True})
        self.model, self.think, self.tools = model, think, tools
        self.history: list[dict] = []
        self.out = out or sys.stdout

    def w(self, s: str) -> None:
        self.out.write(s)
        self.out.flush()

    async def ask(self, text: str) -> str:
        from .agent import AgentRequest
        from .auth import LOCAL_PRINCIPAL

        self.history.append({"role": "user", "content": text})
        opts = {"think": True} if self.think else {}
        req = AgentRequest(messages=list(self.history), model=self.model, options=opts, server_tools=self.tools)
        answer, thinking, sources = "", False, []
        async for ev in self.agent.run(req, LOCAL_PRINCIPAL):
            t = ev.get("type")
            if t == "thinking":
                if not thinking:
                    self.w(DIM + "(düşünüyor) ")
                    thinking = True
                self.w(ev.get("text", ""))
            elif t == "delta":
                if thinking:
                    self.w(RESET + "\n")
                    thinking = False
                answer += ev.get("text", "")
                self.w(ev.get("text", ""))
            elif t == "reset":
                if answer:
                    self.w("\n")
                answer = ""
            elif t == "tool_call":
                args = ev.get("arguments", "")
                try:
                    args = json.dumps(json.loads(args), ensure_ascii=False)
                except (TypeError, ValueError):
                    pass
                self.w(f"{DIM}\n[araç] {ev.get('name')} {_short(args, 120)}{RESET}\n")
            elif t == "tool_result":
                self.w(f"{DIM}[sonuç] {_short(ev.get('content', ''))}{RESET}\n")
            elif t == "notice":
                self.w(f"{DIM}[{_short(ev.get('text', ''))}]{RESET}\n")
            elif t == "final":
                answer = ev.get("content") or answer
                sources = ev.get("sources") or []
        if thinking:
            self.w(RESET)
        self.w("\n")
        for i, s in enumerate(sources, 1):
            self.w(f"{DIM}  [{i}] {s.get('title') or s.get('url')} · {s.get('url')}{RESET}\n")
        self.history.append({"role": "assistant", "content": answer})
        return answer

    def command(self, line: str) -> bool:
        """Handles /commands. Returns False to quit."""
        cmd, _, arg = line[1:].partition(" ")
        cmd = cmd.lower()
        if cmd in ("cik", "çık", "q", "quit", "exit"):
            return False
        if cmd == "yeni":
            self.history.clear()
            self.w("Yeni sohbet.\n")
        elif cmd == "model":
            if arg.strip():
                self.model = arg.strip()
            self.w(f"Model: {self.model or self.store.config.default_model}\n")
        elif cmd in ("dusun", "düşün"):
            self.think = not self.think
            self.w(f"Düşünme modu: {'açık' if self.think else 'kapalı'}\n")
        elif cmd in ("araclar", "araçlar"):
            self.tools = not self.tools
            self.w(f"Araçlar: {'açık' if self.tools else 'kapalı'}\n")
        else:
            self.w("Komutlar: /yeni, /model ID, /dusun, /araclar, /cik\n")
        return True


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="tilvar chat", description="Terminalde sohbet (sunucu gerekmez)")
    ap.add_argument("--config", help="Yapılandırma dosyası (varsayılan: config.yaml)")
    ap.add_argument("--model", help="Model kimliği (varsayılan: config.yaml default_model)")
    ap.add_argument("--think", action="store_true", help="Düşünme modu açık başlasın")
    ap.add_argument("--no-tools", action="store_true", help="Sunucu araçlarını kapat")
    args = ap.parse_args(argv)
    if args.config:
        os.environ["TILVAR_CONFIG"] = args.config
    if os.name == "nt":
        os.system("")  # enables ANSI colours in the Windows console
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")

    from .config import ConfigStore
    from .logging_setup import setup_logging

    store = ConfigStore()
    setup_logging(store.config.data_path(), store.config.server.log_level)
    chat = TerminalChat(store, args.model, args.think, not args.no_tools)
    chat.w(f"{BOLD}{store.config.app.name}{RESET}  model: {args.model or store.config.default_model}"
           f"  {DIM}(/yeni, /model, /dusun, /araclar, /cik){RESET}\n")
    loop = asyncio.new_event_loop()
    try:
        while True:
            try:
                line = input(f"\n{BOLD}> {RESET}").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not line:
                continue
            if line.startswith("/"):
                if not chat.command(line):
                    break
                continue
            task = loop.create_task(chat.ask(line))
            try:
                loop.run_until_complete(task)
            except KeyboardInterrupt:
                task.cancel()
                with __import__("contextlib").suppress(BaseException):
                    loop.run_until_complete(task)
                chat.w(f"\n{DIM}[durduruldu]{RESET}\n")
                if chat.history and chat.history[-1]["role"] == "user":
                    chat.history.pop()
            except Exception as e:  # noqa: BLE001 - show the error, keep the session
                chat.w(f"\n{RED}Hata: {e}{RESET}\n")
                if chat.history and chat.history[-1]["role"] == "user":
                    chat.history.pop()
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
        chat.w("\n")
