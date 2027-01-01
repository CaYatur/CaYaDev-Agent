"""The agent loop shared by the OpenAI-compatible API and the chat UI.

model -> (server tool calls -> run on server -> results back to model)* -> final answer
Client tools (sent by the caller in "tools") are never executed here: they are
returned to the caller as tool_calls (finish_reason="tool_calls").

Ollama hardening (lessons from CaYaDev AI Hub, see README "Ollama sağlamlığı"): idle-based timeouts live in the
backends; here: context management + auto-compaction/summarisation, length continuation, thinking separation,
tolerant tool parsing with name correction and schema validation, loop detection, tool trimming, live stats.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import re
import logging
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, AsyncIterator, Callable

from .adapters import get_adapter
from .auth import Principal, can_use_tool
from .backends.base import content_text
from .backends.registry import ModelRegistry
from .config import AppConfig
from .context import (SUMMARY_PROMPT, clean_binary, compact_view, estimate_tokens, fold_old_steps, last_user_index,
                      mechanical_summary, messages_tokens, render_for_summary, smart_truncate)
from .logging_setup import redact
from .multimodal import image_urls, messages_have_images
from .prompts import (AUTO_SEARCH_NUDGE, CONTINUE_PROMPT, EMPTY_AFTER_TOOL_NUDGE, LENGTH_EMPTY_NUDGE, LOOP_NOTE,
                      LOOP_NUDGE, STEP_LIMIT_NOTE, TIME_WRAP_NOTE, build_system_prompt)
from .thinking import effort_to_think, normalize_think, think_mode, think_to_effort
from .toolparse import resolve_tool_name, suggest_names
from .toolselect import is_chitchat, is_datetime_question, needs_search, search_query, select_tools
from .tools import Tool, ToolContext, ToolRegistry, ToolResult
from .tools.validate import coerce_and_validate, signature
from .types import (BackendError, ContextOverflow, Source, ToolCall, ToolCallParseError, ToolsNotSupported)

log = logging.getLogger("tilvar.agent")


WRITE_TOOLS = {"download_file", "write_file", "edit_file", "make_dir"}
_SUCCESS_RE = re.compile(
    r"(indirdim|indirildi|kaydettim|kaydedildi|yeniledim|yenilendi|güncelledim|güncellendi|oluşturdum|oluşturuldu|"
    r"tamamladım|tamamlandı|ekledim|yazdım|başarıyla|başarılı)", re.IGNORECASE)
_FAIL_RE = re.compile(r"(başarısız|hata|indirilemedi|kaydedilemedi|olmadı|yapılamadı|tamamlanamadı)", re.IGNORECASE)


def failed_write_note(final_text: str, produced: list) -> str | None:
    """If a file-writing tool failed this turn and the answer claims success without mentioning failure, return a note."""
    failed = []
    for m in produced:
        if not isinstance(m, dict) or m.get("role") != "tool" or m.get("name") not in WRITE_TOOLS:
            continue
        c = str(m.get("content") or "")
        if m.get("_tool_error") or c.lstrip().startswith("Hata") or c.startswith("Kullanıcı reddetti"):
            line = c.strip().splitlines()[0][:160] if c.strip() else "hata"
            failed.append(f"{m.get('name')}: {line}")
    if not failed or not final_text:
        return None
    if not _SUCCESS_RE.search(final_text) or _FAIL_RE.search(final_text):
        return None
    return "Not: Bu yanıtta başarılı gibi anlatılan işlemlerden bazıları başarısız oldu. Başarısız araç çağrıları: " + "; ".join(failed)



class Deadline:
    """Idle/no-progress deadline: every sign of progress (tokens, tool results) restarts the clock.
    Behaves like the old absolute timestamp in arithmetic (deadline - now, now > deadline)."""

    def __init__(self, seconds: float, hard_factor: float = 6.0):
        self.seconds = max(1.0, float(seconds))
        self.start = self.last = time.monotonic()
        self.hard = self.start + self.seconds * hard_factor

    def touch(self):
        self.last = time.monotonic()

    @property
    def at(self) -> float:
        return min(self.last + self.seconds, self.hard)

    def __sub__(self, other):
        return self.at - other

    def __rsub__(self, other):
        return other - self.at

    def __gt__(self, other):
        return self.at > other

    def __lt__(self, other):
        return self.at < other

    def expired(self) -> bool:
        return time.monotonic() >= self.at


def _strip_viewed_images(msgs: list) -> None:
    """Replace images attached by view_image with a text placeholder (keeps small contexts small)."""
    for i, m in enumerate(msgs):
        if isinstance(m, dict) and m.get("_viewed") and isinstance(m.get("content"), list):
            label = next((p.get("text", "") for p in m["content"] if isinstance(p, dict) and p.get("type") == "text"), "")
            msgs[i] = {"role": "user", "content": (label or "[view_image]") + " (görsel daha önce incelendi; yer tutucu)"}


class AgentTimeout(BackendError):
    def __init__(self):
        super().__init__("Ajan zaman aşımına uğradı (agent.timeout_seconds).", 504)


class PendingToolCache:
    """Remembers server-side steps when a turn ends with CLIENT tool calls.

    The caller only sees the client tool calls. When it sends the follow-up
    request (assistant tool_calls + role=tool results) we re-insert the hidden
    server steps so the model still sees them. Keyed by tool_call id + principal.
    """

    def __init__(self, max_items: int = 1000, ttl: float = 3600):
        self.items: OrderedDict[str, tuple[float, str, dict]] = OrderedDict()
        self.max_items, self.ttl = max_items, ttl

    def put(self, principal_id: str, client_call_ids: list[str], entry: dict) -> None:
        for cid in client_call_ids:
            self.items[cid] = (time.time(), principal_id, entry)
            self.items.move_to_end(cid)
        while len(self.items) > self.max_items:
            self.items.popitem(last=False)

    def restore(self, principal_id: str, messages: list[dict]) -> list[dict]:
        out: list[dict] = []
        for m in messages:
            if m.get("role") == "assistant" and m.get("tool_calls"):
                hit = None
                for tc in m["tool_calls"]:
                    item = self.items.get(tc.get("id", ""))
                    if item and item[1] == principal_id and time.time() - item[0] < self.ttl:
                        hit = item[2]
                        break
                if hit:
                    out.extend(hit["prefix"])
                    out.append(hit["assistant"])
                    out.extend(hit["server_results"])
                    continue
            out.append(m)
        return out


@dataclass
class AgentRequest:
    messages: list[dict]
    model: str | None = None
    client_tools: list[dict] | None = None
    options: dict[str, Any] | None = None
    tool_choice: Any = None
    server_tools: Any = True  # True | False | list of names (extension: tilvar.server_tools)
    summary: str = ""  # persisted summary of older turns (chat UI); injected into the system prompt
    project_dir: str = ""  # per-conversation project folder (chat UI); enables the sandboxed file tools
    project_cid: str = ""  # conversation id, used for file backup paths
    project_local: bool = False  # True only for chat UI requests
    extra_tools: dict | None = None  # per-request tools (bots: workspace + inter-bot tools); always offered
    system_extra: str = ""  # appended to the system prompt (bots: role/instructions)
    timeout_seconds: float | None = None  # overall deadline override (bots wait for each other)


def _principal_id(p: Principal) -> str:
    return p.key_id or p.name


def merge_metrics(steps: list[dict], total_s: float) -> dict:
    """Sum per-step numbers: generation tok/s (Ollama eval_count/eval_duration), prompt tokens + prompt eval speed,
    time to first token (of the first step) and total duration."""
    gen_tokens = sum(m.get("gen_tokens") or 0 for m in steps)
    gen_ns = sum(m.get("gen_ns") or 0 for m in steps)
    gen_s = gen_ns / 1e9 if gen_ns > 0 else sum(m.get("gen_wall_s") or 0.0 for m in steps)
    prompt_tokens = sum(m.get("prompt_tokens") or 0 for m in steps)
    prompt_ns = sum(m.get("prompt_ns") or 0 for m in steps)
    ttft = next((m["ttft_s"] for m in steps if m.get("ttft_s") is not None), None)
    load_s = sum(m.get("load_ns") or 0 for m in steps) / 1e9
    return {"gen_tokens": gen_tokens, "gen_tok_s": round(gen_tokens / gen_s, 1) if gen_s > 0 and gen_tokens else None,
            "prompt_tokens": prompt_tokens,
            "prompt_tok_s": round(prompt_tokens / (prompt_ns / 1e9), 1) if prompt_ns > 0 and prompt_tokens else None,
            "ttft_s": round(ttft, 2) if ttft is not None else None, "load_s": round(load_s, 2) if load_s >= 0.5 else None, "total_s": round(total_s, 2), "steps": len(steps)}


class ThinkSplitter:
    """Separates inline <think>...</think> reasoning from the visible answer, across chunk boundaries."""

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self):
        self.buf = ""
        self.in_think = False
        self.seen_visible = False
        self.seen_open = False

    def feed(self, text: str) -> list[tuple[str, str]]:
        self.buf += text
        out: list[tuple[str, str]] = []
        while self.buf:
            if self.in_think:
                i = self.buf.find(self.CLOSE)
                if i >= 0:
                    if i:
                        out.append(("think", self.buf[:i]))
                    self.buf = self.buf[i + len(self.CLOSE):].lstrip("\n")
                    self.in_think = False
                    continue
                keep = self._partial(self.CLOSE)
                emit = self.buf[: len(self.buf) - keep]
                if emit:
                    out.append(("think", emit))
                self.buf = self.buf[len(self.buf) - keep:]
                break
            o, c = self.buf.find(self.OPEN), self.buf.find(self.CLOSE)
            if c >= 0 and (o < 0 or c < o) and not self.seen_visible and not self.seen_open:
                # template opened <think> inside the prompt: output has only the closing tag
                if self.buf[:c]:
                    out.append(("think", self.buf[:c]))
                self.buf = self.buf[c + len(self.CLOSE):].lstrip("\n")
                continue
            if o >= 0:
                if o:
                    out.append(("text", self.buf[:o]))
                    self.seen_visible = self.seen_visible or bool(self.buf[:o].strip())
                self.buf = self.buf[o + len(self.OPEN):]
                self.in_think = True
                self.seen_open = True
                continue
            keep = max(self._partial(self.OPEN), self._partial(self.CLOSE) if not self.seen_visible and not self.seen_open else 0)
            emit = self.buf[: len(self.buf) - keep]
            if emit:
                out.append(("text", emit))
                self.seen_visible = self.seen_visible or bool(emit.strip())
            self.buf = self.buf[len(self.buf) - keep:]
            break
        return out

    def _partial(self, tag: str) -> int:
        for k in range(min(len(tag) - 1, len(self.buf)), 0, -1):
            if self.buf.endswith(tag[:k]):
                return k
        return 0

    def finish(self) -> list[tuple[str, str]]:
        rest, self.buf = self.buf, ""
        if not rest:
            return []
        return [("think" if self.in_think else "text", rest)]


def _overlap_trim(prev: str, new: str, max_len: int = 200) -> str:
    """When a continuation repeats the end of what was already written, drop the repeated part."""
    tail = prev[-max_len:]
    for k in range(min(len(tail), len(new)), 7, -1):
        if new.startswith(tail[-k:]):
            return new[k:]
    return new


class Agent:
    def __init__(self, config_getter: Callable[[], AppConfig], models: ModelRegistry, tools: ToolRegistry,
                 services: dict | None = None):
        self._cfg = config_getter
        self.models = models
        self.tools = tools
        self.services = services or {}
        self.pending = PendingToolCache()
        self._text_tool_models: set[str] = set()  # models that rejected native tools -> strict JSON in the prompt

    @property
    def config(self) -> AppConfig:
        return self._cfg()

    # ---------- permissions ----------
    def server_tools_for(self, principal: Principal, selection: Any = True) -> dict[str, Tool]:
        cfg = self.config
        out = {}
        if selection is False:
            return out
        for name, tool in self.tools.all().items():
            if not self.tools.is_enabled(tool, cfg):
                continue
            if isinstance(selection, list) and name not in selection:
                continue
            if can_use_tool(principal, name, tool.sensitive, cfg.security.allow_sensitive_tools_for_api_keys):
                out[name] = tool
        return out

    async def check_request(self, req: "AgentRequest", principal: Principal) -> tuple[Any, bool]:
        """Resolve the model and reject images for non-vision models (HTTP 400). Returns (model, vision)."""
        model = await self.models.resolve(req.model)
        vision = await self.models.supports_vision(model)
        if not vision and messages_have_images(req.messages) and not req.project_local:
            raise BackendError(f"'{model.id}' modeli görsel desteklemiyor; resim gönderilemez. "
                               "Görsel destekli bir model seçin veya resimleri kaldırın.", 400)
        return model, vision

    # ---------- helpers ----------
    def _system_messages(self, messages: list[dict], server_tools: dict | None = None, vision: bool = False,
                         summary: str = "") -> list[dict]:
        a = self.config.agent
        tool_info = [(n, t.description, t.source) for n, t in (server_tools or {}).items()]
        base = (a.system_prompt.strip().replace("{name}", self.config.app.name) if a.system_prompt.strip()
                else build_system_prompt(self.config.app.name, tool_info, vision))
        caller_sys = [m for m in messages if m.get("role") in ("system", "developer")]
        rest = [m for m in messages if m.get("role") not in ("system", "developer")]
        caller_text = "\n\n".join(content_text(m.get("content")) for m in caller_sys).strip()
        if a.system_prompt_mode == "off":
            text = caller_text
        elif a.system_prompt_mode == "caller_only" and caller_text:
            text = caller_text
        else:
            text = base + (("\n\n" + caller_text) if caller_text else "")
        if summary:
            text = (text + "\n\n" if text else "") + "[Önceki konuşmanın özeti]\n" + summary
        return ([{"role": "system", "content": text}] if text else []) + rest

    def _pick_adapter(self, model, ep, info: dict) -> str:
        name = model.adapter
        if name != "auto":
            return name
        if model.id in self._text_tool_models:
            return "tagged_json"
        caps = info.get("capabilities") or []
        if ep is not None and ep.type == "ollama" and caps and "tools" not in caps:
            return "tagged_json"  # no native tool support -> strict JSON tool format in the prompt
        return "openai_tools"

    @staticmethod
    def _context_total(options: dict, ep, info: dict) -> int:
        want = int(options.get("num_ctx") or (ep.num_ctx if ep else 8192) or 8192)
        model_ctx = info.get("context_length")
        return min(want, model_ctx) if model_ctx else want

    def _result_limit(self, ctx_total: int) -> int:
        # keep one tool result well below the context so compaction does not run after every step
        return max(1200, min(self.config.agent.max_tool_result_chars, int(ctx_total * 0.5)))

    async def _run_tool(self, tool: Tool, call: ToolCall, args: dict, principal: Principal, remaining: float,
                        result_limit: int, context_extra: dict | None = None) -> ToolResult:
        cfg = self.config
        t0 = time.monotonic()
        ctx = ToolContext(principal=principal, config=cfg, options=cfg.tool_settings(tool.name).options,
                          services={**self.services, **(context_extra or {})})
        timeout = max(0.1, min(getattr(tool, "timeout", None) or cfg.agent.tool_timeout_seconds,
                               remaining if not getattr(tool, "timeout", None) else 1e9))
        try:
            res = await asyncio.wait_for(tool.run(args, ctx), timeout=timeout)
        except asyncio.TimeoutError:
            res = ToolResult(content="Hata: araç zaman aşımına uğradı.", is_error=True)
        except Exception as e:  # tool crash must not kill the agent
            log.exception("tool_crash tool=%s", call.name)
            res = ToolResult(content=f"Hata: araç çalışırken hata oluştu ({type(e).__name__}).", is_error=True)
        ms = int((time.monotonic() - t0) * 1000)
        level = logging.WARNING if res.is_error else logging.INFO
        log.log(level, "tool_call principal=%s tool=%s args=%s ok=%s ms=%d", principal.name, call.name,
                redact(call.arguments[:500]), not res.is_error, ms)
        res.content = clean_binary(res.content)
        if len(res.content) > result_limit:
            res.content = smart_truncate(res.content, result_limit)
        return res

    async def _summarize(self, backend, model, options: dict, ctx_total: int, old_summary: str, block: list[dict],
                         deadline: float) -> str:
        """Summarise older turns with the model itself; falls back to a mechanical one-liner list."""
        text = render_for_summary(block, limit=int(ctx_total * 1.4))
        prompt = (f"Önceki özet:\n{old_summary}\n\n" if old_summary else "") + "Konuşma:\n" + text
        opts = {k: v for k, v in options.items() if k in ("num_ctx", "think", "keep_alive")}
        opts.update({"temperature": 0.2, "max_tokens": 600})
        if "think" in opts:
            opts["think"] = False
        msgs = [{"role": "system", "content": SUMMARY_PROMPT}, {"role": "user", "content": prompt}]
        out = ""
        try:
            async with asyncio.timeout(max(5.0, min(120.0, deadline - time.monotonic()))):
                stream = backend.stream_chat(model.backend_model, msgs, None, opts)
                async with contextlib.aclosing(stream):
                    async for ch in stream:
                        out += ch.text
        except Exception as e:  # noqa: BLE001
            log.warning("Özetleme başarısız (%s): %s", model.id, e)
        out = out.strip()
        if "</think>" in out:
            out = out.split("</think>")[-1].strip()
        if not out:
            out = mechanical_summary(block)
            if old_summary:
                out = old_summary + "\n" + out
        return out

    # ---------- one streamed model call ----------
    async def _stream_once(self, backend, model, adapter, send_msgs, send_tools, options, deadline, ctx_total,
                           prompt_est: int, overlap_with: str | None = None) -> AsyncIterator[dict]:
        """Streams one model turn; yields delta/thinking/stats/notice events then {"type": "_result", ...}."""
        splitter = ThinkSplitter()
        parser = adapter.stream_parser()
        text = think_text = emitted = ""
        native_calls: list = []
        step_usage, finish = None, "stop"
        tokens, t_first, t_last = 0, None, 0.0
        t_start = time.monotonic()
        hold = overlap_with is not None
        hold_buf = ""

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AgentTimeout()
        pending_events: list[dict] = []

        def emit_visible(visible: str):
            nonlocal emitted, hold, hold_buf
            if not visible:
                return
            if hold:
                hold_buf += visible
                if len(hold_buf) < 80:
                    return
                visible, hold_buf, hold = _overlap_trim(overlap_with or "", hold_buf), "", False
                if not visible:
                    return
            emitted += visible
            pending_events.append({"type": "delta", "text": visible})

        def route(parts):
            nonlocal text, think_text
            for kind, s in parts:
                if kind == "think":
                    think_text += s
                    pending_events.append({"type": "thinking", "text": s})
                else:
                    text += s
                    emit_visible(parser.feed(s))

        try:
            async with contextlib.AsyncExitStack():
                stream = backend.stream_chat(model.backend_model, send_msgs, send_tools, options)
                async with contextlib.aclosing(stream):
                    async for chunk in stream:
                        if getattr(deadline, "hard", None) is not None and time.monotonic() > deadline.hard:
                            raise AgentTimeout()
                        if chunk.notice:
                            yield {"type": "notice", "text": chunk.notice}
                        if chunk.silence is not None:
                            pending_events.append({"type": "working", "seconds": int(chunk.silence)})
                        if chunk.tool_progress:
                            for i, tp in enumerate(chunk.tool_progress):
                                args = tp.get("arguments") or ""
                                pending_events.append({"type": "tool_progress", "index": i, "name": tp.get("name") or "",
                                                       "bytes": len(args.encode("utf-8")), "lines": args.count(chr(92) + "n") + args.count(chr(10)) + 1,
                                                       "preview": args[-4000:] if (tp.get("name") in ("write_file", "edit_file")) else ""})
                        if chunk.thinking:
                            think_text += chunk.thinking
                            pending_events.append({"type": "thinking", "text": chunk.thinking})
                        if chunk.text:
                            route(splitter.feed(chunk.text))
                        if chunk.text or chunk.thinking:
                            now = time.monotonic()
                            if t_first is None:
                                t_first = now
                            tokens += 1
                            if now - t_last >= 0.4 and t_first is not None and now > t_first:
                                t_last = now
                                pending_events.append({"type": "stats", "tokens": tokens, "tok_s": round(tokens / (now - t_first), 1),
                                                       "ctx_used": prompt_est + tokens, "ctx_total": ctx_total})
                        if hasattr(deadline, "touch"):
                            deadline.touch()
                        if chunk.done:
                            native_calls = chunk.tool_calls
                            step_usage = chunk.usage
                            finish = chunk.finish_reason or "stop"
                        for ev in pending_events:
                            yield ev
                        pending_events.clear()
        except TimeoutError as e:
            raise AgentTimeout() from e
        route(splitter.finish())
        emit_visible(parser.finish())
        if hold and hold_buf:
            hold = False
            emit_visible_text = _overlap_trim(overlap_with or "", hold_buf)
            if emit_visible_text:
                emitted += emit_visible_text
                pending_events.append({"type": "delta", "text": emit_visible_text})
        for ev in pending_events:
            yield ev
        # final, accurate numbers
        now = time.monotonic()
        comp = (step_usage or {}).get("completion_tokens") or tokens
        prompt_tokens = (step_usage or {}).get("prompt_tokens") or prompt_est
        ev_ns = (step_usage or {}).get("eval_duration_ns") or 0
        tok_s = (comp / (ev_ns / 1e9)) if ev_ns > 0 and comp else (tokens / (now - t_first) if t_first and now > t_first else 0.0)
        yield {"type": "stats", "tokens": comp, "tok_s": round(tok_s, 1), "ctx_used": prompt_tokens + comp,
               "ctx_total": ctx_total, "final": True}
        metrics = {"gen_tokens": comp, "gen_ns": ev_ns, "prompt_tokens": (step_usage or {}).get("prompt_tokens") or 0,
                   "prompt_ns": (step_usage or {}).get("prompt_eval_duration_ns") or 0,
                   "load_ns": (step_usage or {}).get("load_duration_ns") or 0,
                   "ttft_s": (t_first - t_start) if t_first else None,
                   "gen_wall_s": (now - t_first) if t_first and now > t_first else 0.0}
        yield {"type": "_result", "text": text, "thinking": think_text, "native_calls": native_calls, "usage": step_usage,
               "finish": finish, "emitted": emitted, "parser": parser, "metrics": metrics}

    # ---------- main loop ----------
    async def run(self, req: AgentRequest, principal: Principal) -> AsyncIterator[dict]:
        cfg = self.config
        a = cfg.agent
        started = time.monotonic()
        deadline = Deadline(req.timeout_seconds or a.timeout_seconds)  # idle/no-progress timeout: progress extends it
        model, vision = await self.check_request(req, principal)
        backend = self.models.backend_for(model.endpoint_id)
        ep = cfg.endpoint(model.endpoint_id)
        info = await self.models.model_info(model)
        caps = info.get("capabilities") or []
        adapter_name = self._pick_adapter(model, ep, info)
        adapter = get_adapter(adapter_name, model.adapter_options)
        text_adapter = get_adapter("tagged_json", model.adapter_options)
        options = {**model.options, **(req.options or {})}
        ctx_total = self._context_total(options, ep, info)
        is_ollama = ep is not None and ep.type == "ollama"
        if is_ollama:
            options["num_ctx"] = ctx_total
            effort = options.pop("reasoning_effort", None)
            if effort is not None and "think" not in options:
                options["think"] = effort_to_think(effort)
            tmode = think_mode(model.backend_model, caps)
            if tmode:
                raw = options.get("think", ep.think)
                val = normalize_think(raw, tmode)
                options["think"] = val if val is not None else normalize_think(False, tmode)  # default: off (gpt-oss: low)
            elif caps:
                options.pop("think", None)
        else:
            if "think" in options:
                eff = think_to_effort(options.pop("think"))
                if eff and "reasoning_effort" not in options:
                    options["reasoning_effort"] = eff
        if a.max_output_tokens > 0 and not any(k in options for k in ("max_tokens", "num_predict", "max_completion_tokens")):
            options["max_tokens"] = a.max_output_tokens
        yield {"type": "model", "model": model.id, "context": ctx_total, "adapter": adapter_name}
        if is_ollama and hasattr(backend, "is_loaded"):
            try:
                if not await backend.is_loaded(model.backend_model, ctx_total):
                    yield {"type": "loading", "model": model.id}  # cold start / num_ctx change: the model must be (re)loaded first
            except Exception:  # noqa: BLE001 - purely informational
                pass

        client_tools = {t["function"]["name"]: t for t in (req.client_tools or []) if t.get("type", "function") == "function"}
        server_tools = self.server_tools_for(principal, req.server_tools)
        proj_sb = None
        if req.project_dir and (req.project_local or cfg.security.project_files_for_api_keys):
            from .tools.project_files import project_tools
            try:
                pt = project_tools(req.project_dir, req.project_cid or "api", cfg.data_path() / "file-backups",
                                   self.services.get("config_path"), cfg.data_path())
                for n in list(server_tools):
                    if n in pt:
                        server_tools.pop(n)
                server_tools.update(pt)
                proj_sb = next(iter(pt.values())).sb
            except Exception as e:  # folder missing -> no file tools
                log.warning("project_dir unavailable: %s", e)
        else:
            from .tools.project_files import FILE_TOOL_NAMES
            for n in FILE_TOOL_NAMES:
                server_tools.pop(n, None)
        extra = dict(req.extra_tools or {})
        for n in extra:
            server_tools.pop(n, None)
        for name in client_tools:  # caller's own tool with the same name wins
            server_tools.pop(name, None)
            extra.pop(name, None)
        if not vision:
            server_tools.pop("view_image", None)  # view_image only for vision-capable models
            extra.pop("view_image", None)
        all_names = list(server_tools) + list(extra) + list(client_tools)
        adapter.known = text_adapter.known = set(all_names)
        tool_choice = req.tool_choice

        history = self.pending.restore(_principal_id(principal), req.messages)
        last_user_text = ""
        last_user_images = False
        for m in reversed(history):
            if m.get("role") == "user":
                last_user_text = content_text(m.get("content"))
                last_user_images = bool(image_urls(m.get("content"))) or bool(m.get("_images_omitted"))
                break
        server_schemas = [t.schema() for t in server_tools.values()]
        trimmed, hidden = select_tools(server_schemas, last_user_text, a.max_offered_tools)
        offered: list[dict] = [] if tool_choice == "none" else trimmed + [t.schema() for t in extra.values()] + list(client_tools.values())
        server_tools.update(extra)
        if hidden:
            log.info("tool_list_trimmed offered=%d hidden=%d", len(trimmed), hidden)
        chitchat = (a.chitchat_no_tools and bool(history) and history[-1].get("role") == "user"
                    and is_chitchat(last_user_text))

        summary_text = req.summary or ""
        convo = self._system_messages(history, server_tools, vision, summary_text)
        if req.system_extra:
            if convo and convo[0].get("role") == "system":
                convo[0] = {**convo[0], "content": (convo[0].get("content") or "") + "\n\n" + req.system_extra}
            else:
                convo = [{"role": "system", "content": req.system_extra}] + convo
        if proj_sb is not None:
            try:
                tree = proj_sb.list_dir(".", 2)
            except Exception:
                tree = "(klasör listelenemedi)"
            if len(tree) > 4000:
                tree = tree[:4000] + "\n... (kısaltıldı)"
            note = (f"[Proje klasörü]\nBu sohbetin proje klasörü: {proj_sb.root.name} ({proj_sb.root}).\n"
                    "Dosya araçları (list_dir, read_file, search_files, write_file, edit_file, make_dir) yalnızca bu klasör içinde çalışır; "
                    "yolları bu klasöre göre göreli ver (ör. src/main.py). Silme ve taşıma aracı yoktur. run_command ile bu klasörde komut çalıştırabilirsin (varsayılan olarak kullanıcı her komutu onaylar); yazdığın Python betiklerini ve testleri 'python dosya.py' veya 'python -m pytest' ile çalıştırıp çıktıya göre düzeltebilirsin. "
                    "Dosya değiştirmeden önce gerekirse read_file ile içeriği oku. Web'den herhangi bir dosyayı kaydetmek için download_file(url, path) kullan (her dosya türü indirilebilir; uzantı içerikle uyuşmazsa doğru uzantıyla kaydedilir, dönen gerçek yolu kullan); url_reader ikili dosyaları okuyamaz. Görseli incelemek için (görsel destekli modelde) view_image kullan.\nKlasör yapısı (derinlik 2):\n" + tree)
            if convo and convo[0].get("role") == "system":
                convo[0] = {**convo[0], "content": (convo[0].get("content") or "") + "\n\n" + note}
            else:
                convo = [{"role": "system", "content": note}] + convo
        produced: list[dict] = []  # messages created in this run (assistant + tool)
        options_base = dict(options)
        sources: list[Source] = []
        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        max_steps = max(1, a.max_steps)
        result_limit = self._result_limit(ctx_total)
        _cmd_conv = self.services.get("db").get_conversation(req.project_cid) if (req.project_cid and self.services.get("db")) else None
        _ov = (_cmd_conv or {}).get("auto_commands")
        proj_ctx = {"project_dir": req.project_dir, "run_cid": req.project_cid,
                    "auto_commands": bool(_ov) if _ov is not None else bool(getattr(a, "auto_run_commands", False)),
                    "approvals_enabled": bool(req.project_local)} if proj_sb is not None else None
        _evq: asyncio.Queue = asyncio.Queue()
        if proj_ctx is None and "run_command" in extra:
            proj_ctx = {"run_cid": req.project_cid, "auto_commands": bool(getattr(a, "auto_run_commands", False)),
                        "approvals_enabled": bool(req.project_local)}
        if proj_ctx is not None:
            proj_ctx["emit"] = _evq.put_nowait
        _streaming_tools = proj_ctx is not None
        step = 0
        final_text = ""
        finish = "stop"
        partial = ""  # stitched output of length-truncated steps
        continuations = 0
        empty_retries = 0
        max_empty_retries = 2
        retry_nudge = ""
        stop_reason: str | None = None
        force_compact = False
        ctx_warned = False
        step_limit_noticed = False
        loop_counts: dict[str, int] = {}
        loop_stop = False
        summary_event: dict | None = None
        last_ctx = {"used": 0, "total": ctx_total}
        step_metrics: list[dict] = []
        think_acc = ""

        def mk_metrics():
            return merge_metrics(step_metrics, time.monotonic() - started)

        def _take_think() -> dict:
            nonlocal think_acc
            t, think_acc = think_acc, ""
            return {"_thinking": t} if t.strip() else {}

        # --- auto search: questions about specific names / recent facts get a web_search first ---
        search_mode = None
        if (a.auto_search != "off" and "web_search" in server_tools and not client_tools and tool_choice != "none"
                and not chitchat and history and history[-1].get("role") == "user" and not last_user_images):
            # images attached: let the vision model look first and build the query from what it sees
            search_mode = needs_search(last_user_text)
        auto_note = ""
        auto_dt = (a.auto_search != "off" and "datetime" in server_tools and not client_tools and tool_choice != "none"
                   and not chitchat and history and history[-1].get("role") == "user" and is_datetime_question(last_user_text))
        if auto_dt:
            search_mode = None
        if auto_dt or (search_mode == "force" and a.auto_search == "force"):
            _an = "datetime" if auto_dt else "web_search"
            call = ToolCall(id="auto_" + _an + "_" + uuid.uuid4().hex[:8], name=_an,
                            arguments="{}" if auto_dt else json.dumps({"query": search_query(last_user_text)}, ensure_ascii=False))
            yield {"type": "tool_call", "id": call.id, "name": call.name, "arguments": call.arguments, "executor": "server", "auto": True}
            res = await self._run_tool(server_tools[_an], call, json.loads(call.arguments), principal,
                                       deadline - time.monotonic(), result_limit)
            sources.extend(res.sources)
            a_msg = {"role": "assistant", "content": "", "tool_calls": [call.to_openai()]}
            t_msg = {"role": "tool", "tool_call_id": call.id, "name": call.name, "content": res.content}
            yield {"type": "tool_result", "id": call.id, "name": call.name, "content": res.content,
                   "is_error": res.is_error, "sources": [s.to_dict() for s in res.sources]}
            convo.extend([a_msg, t_msg])
            produced.extend([a_msg, t_msg])
            loop_counts[_an + "|" + call.arguments] = 1
            log.info("auto_%s ok=%s", _an, not res.is_error)
        elif search_mode:
            auto_note = AUTO_SEARCH_NUDGE

        wrap_up = False  # time budget nearly used: stop tools, answer from what was gathered
        timed_out = False
        while True:
            step += 1
            continuing = bool(partial)
            limit_hit = step > max_steps
            if not wrap_up and step > 1 and not continuing and time.monotonic() - started > deadline.hard - started - max(30.0, deadline.seconds * 0.25):
                wrap_up = True
            no_tools_step = limit_hit or loop_stop or continuing or wrap_up or (chitchat and step == 1)
            step_tools = [] if no_tools_step else offered
            notes = []
            if auto_note and step == 1 and not no_tools_step:
                notes.append(auto_note)
            if limit_hit:
                notes.append(STEP_LIMIT_NOTE)
                if not step_limit_noticed:
                    step_limit_noticed = True
                    yield {"type": "notice", "text": f"Adım sınırına ulaşıldı ({max_steps}); araçlar kapatılıp son yanıt isteniyor."}
            elif loop_stop:
                notes.append(LOOP_NOTE)
            if wrap_up and not (limit_hit or loop_stop):
                notes.append(TIME_WRAP_NOTE)
            if retry_nudge:
                notes.append(retry_nudge)
                retry_nudge = ""
            msgs = convo + [{"role": "system", "content": n} for n in notes]
            if continuing:
                msgs = msgs + [{"role": "assistant", "content": partial}, {"role": "user", "content": CONTINUE_PROMPT}]

            attempt = 0
            budget = int(ctx_total * a.context_threshold)
            step_options = dict(options_base)
            force_text = False
            overflow_level = 0
            while True:
                attempt += 1
                use_adapter = text_adapter if (force_text or model.id in self._text_tool_models and adapter_name != "tagged_json") else adapter
                send_msgs, send_tools = use_adapter.prepare(msgs, step_tools)
                tools_tokens = estimate_tokens(json.dumps(step_tools, ensure_ascii=False)) if step_tools else 0
                est = messages_tokens(send_msgs) + (tools_tokens if send_tools else 0)
                tok_budget = int(budget * (0.6 if overflow_level == 1 else 0.4 if overflow_level >= 2 else 1.0))
                if force_compact and est <= tok_budget:
                    tok_budget = max(512, int(est * 0.75))
                if est > tok_budget or force_compact:
                    force_compact = False
                    # 1) cheap: fold older tool steps; 2) summarise older turns with the model; 3) shorten / drop
                    folded_probe, _ = fold_old_steps([dict(m) for m in msgs], a.keep_recent_steps)
                    over = messages_tokens(folded_probe) + tools_tokens > tok_budget
                    lu = last_user_index(convo)
                    sys_n = sum(1 for m in convo[:1] if m.get("role") == "system")
                    block = convo[sys_n:lu] if lu > sys_n else []
                    if over and a.summarize and len([m for m in block if m.get("role") != "system"]) >= 2 and not continuing:
                        yield {"type": "notice", "text": "Konuşma uzadı, önceki kısım özetleniyor…"}
                        covered = len(block)
                        new_summary = await self._summarize(backend, model, options_base, ctx_total, summary_text, block, deadline)
                        summary_text = new_summary
                        sys_msgs = self._system_messages(history, server_tools, vision, summary_text)
                        convo = [m for m in sys_msgs if m.get("role") == "system"][:1] + convo[lu:]
                        summary_event = {"type": "summary", "text": summary_text,
                                         "covered": (summary_event or {}).get("covered", 0) + covered}
                        yield dict(summary_event)
                        msgs = convo + [{"role": "system", "content": n} for n in notes]
                        send_msgs, send_tools = use_adapter.prepare(msgs, step_tools)
                    view, stats = compact_view(send_msgs, tok_budget, tools_tokens if send_tools else 0, a.keep_recent_steps)
                    if any(stats.values()):
                        yield {"type": "compaction", **stats}
                    send_msgs = view
                    est = messages_tokens(send_msgs) + (tools_tokens if send_tools else 0)
                last_ctx = {"used": est, "total": ctx_total}
                yield {"type": "context", "used": est, "total": ctx_total}
                try:
                    result = None
                    async for ev in self._stream_once(backend, model, use_adapter, send_msgs, send_tools, step_options, deadline,
                                                      ctx_total, est, overlap_with=partial if continuing else None):
                        if ev["type"] == "_result":
                            result = ev
                        else:
                            if ev["type"] == "thinking":
                                think_acc += ev["text"]
                                ev = {**ev, "step": len(produced)}
                            yield ev
                    break
                except AgentTimeout:
                    if wrap_up or timed_out:
                        # even the wrap-up answer stalled: finish with what we have instead of an error
                        timed_out = True
                        break
                    wrap_up = timed_out = True
                    deadline.touch()
                    yield {"type": "notice", "text": "Süre sınırına yaklaşıldı; araçlar durdurulup elde edilen bilgilerle yanıt yazılıyor."}
                    continue
                except ToolsNotSupported:
                    if not step_tools:
                        raise
                    log.warning("Model yerel araç desteklemiyor, metin tabanlı araç biçimine geçiliyor: %s", model.id)
                    self._text_tool_models.add(model.id)
                    force_text = True
                    yield {"type": "notice", "text": "Bu model yerel araç çağırmayı desteklemiyor; araçlar metin biçimiyle sunuluyor."}
                    attempt -= 1
                    continue
                except ToolCallParseError as e:
                    if attempt >= 3 or not step_tools:
                        raise
                    yield {"type": "reset"}
                    if attempt == 1:
                        step_options["temperature"] = min(float(step_options.get("temperature", 0.8)), 0.2)
                        yield {"type": "notice", "text": "Araç çağrısı ayrıştırılamadı; düşük sıcaklıkla yeniden deneniyor."}
                    else:
                        force_text = True
                        yield {"type": "notice", "text": "Araç çağrısı yine ayrıştırılamadı; metin tabanlı araç biçimi deneniyor."}
                    log.warning("tool_call_parse_error model=%s attempt=%d: %s", model.id, attempt, e)
                    continue
                except ContextOverflow as e:
                    overflow_level += 1
                    if overflow_level > 2:
                        raise
                    yield {"type": "reset"}
                    yield {"type": "notice", "text": "Bağlam sınırı aşıldı; konuşma kısaltılıp yeniden deneniyor."}
                    log.warning("context_overflow model=%s level=%d: %s", model.id, overflow_level, e)
                    continue

            if result is None:  # timed out twice: close with what was gathered
                break
            text, native_calls, step_usage, finish = result["text"], result["native_calls"], result["usage"], result["finish"]
            emitted, parser_used = result["emitted"], result["parser"]
            step_metrics.append(result["metrics"])
            if step_usage:
                p_tok = step_usage.get("prompt_tokens", 0) or 0
                c_tok = step_usage.get("completion_tokens", 0) or 0
                usage["prompt_tokens"] += p_tok
                usage["completion_tokens"] += c_tok
                if p_tok > 0:
                    last_ctx = {"used": p_tok + c_tok, "total": ctx_total}
                    if ctx_total > 0 and (p_tok >= int(ctx_total * 0.92) or p_tok + c_tok >= int(ctx_total * 0.95)):
                        force_compact = True
                        if not ctx_warned:
                            ctx_warned = True
                            yield {"type": "notice", "text": "Bağlam penceresi dolmak üzere; sonraki adımda konuşma sıkıştırılacak."}
            parsed = use_adapter.parse(text, native_calls)
            calls = parsed.tool_calls if step_tools else []
            if not calls:
                step_text = parsed.content if not (parsed.tool_calls and not step_tools) else text
                if continuing:
                    step_text = _overlap_trim(partial, step_text)
                if not continuing and step_text.startswith(emitted) and len(step_text) > len(emitted):
                    yield {"type": "delta", "text": step_text[len(emitted):]}  # adapter held text back -> emit the rest
                elif not continuing and emitted.strip() and not step_text.startswith(emitted.strip()[:20]):
                    yield {"type": "reset"}
                    yield {"type": "delta", "text": step_text}
                if finish == "length" and continuations < a.max_continuations:
                    if step_text.strip():
                        partial += step_text
                        continuations += 1
                        step -= 1  # continuations do not use up tool steps
                        yield {"type": "notice", "text": f"Cevap uzunluk sınırında kesildi; devam ettiriliyor ({continuations}/{a.max_continuations})."}
                        continue
                    elif not timed_out:
                        continuations += 1
                        step -= 1
                        retry_nudge = LENGTH_EMPTY_NUDGE
                        yield {"type": "notice", "text": f"Adım görünür yanıt üretmeden uzunluk sınırında kesildi; yeniden deneniyor ({continuations}/{a.max_continuations})."}
                        continue
                if not (partial + step_text).strip():
                    if finish != "length" and empty_retries < max_empty_retries and not timed_out and (step > 1 or bool(produced)):
                        empty_retries += 1
                        step -= 1
                        retry_nudge = EMPTY_AFTER_TOOL_NUDGE
                        yield {"type": "notice", "text": f"Model araç sonrasında boş yanıt döndü; devam etmesi isteniyor ({empty_retries}/{max_empty_retries})."}
                        continue
                    if finish == "length":
                        stop_reason = "length"
                    elif limit_hit:
                        stop_reason = "step_limit"
                    elif loop_stop:
                        stop_reason = "loop_limit"
                    elif timed_out:
                        stop_reason = "time_limit"
                    else:
                        stop_reason = "empty"
                else:
                    if finish == "length":
                        stop_reason = "length"
                    elif limit_hit:
                        stop_reason = "step_limit"
                    elif loop_stop:
                        stop_reason = "loop_limit"
                    elif timed_out:
                        stop_reason = "time_limit"
                final_text = partial + step_text
                if not final_text.strip() and not timed_out and (step > 1 or bool(produced) or finish == "length"):
                    _fallback_msgs = {
                        "length": "Model, adım başına çıktı uzunluğu sınırına (max_output_tokens) ulaştığı için görünür bir yanıt üretemeden durdu. Ayarlardan 'max_output_tokens' değerini artırabilir veya işi daha küçük adımlara bölebilirsiniz.",
                        "step_limit": f"Adım sınırına (max_steps={max_steps}) ulaşıldığı için işlem tamamlanamadan durdu. Ayarlardan 'max_steps' değerini artırabilir veya 'devam et' yazarak sürdürebilirsiniz.",
                        "loop_limit": "Aynı araç çağrısı tekrarlandığı için döngü durduruldu ve model görünür bir yanıt üretmedi.",
                        "empty": "Model araç adımlarından sonra görünür bir yanıt üretmeden durdu. 'Devam et' yazarak yeniden deneyebilir veya farklı bir model seçebilirsiniz.",
                    }
                    final_text = _fallback_msgs.get(stop_reason or "empty", _fallback_msgs["empty"])
                    yield {"type": "delta", "text": final_text}
                convo.append({"role": "assistant", "content": final_text})
                produced.append({"role": "assistant", "content": final_text, **_take_think()})
                break

            if emitted.strip() and not parsed.content.strip().startswith(emitted.strip()[:20]):
                yield {"type": "reset"}  # a call written as visible text was already streamed -> clear it
                if parsed.content.strip():
                    yield {"type": "delta", "text": parsed.content}
            # ----- tool calls: correct names, then split server/client -----
            fixed: list[ToolCall] = []
            for c in calls:
                if c.name not in all_names:
                    better, _ = resolve_tool_name(c.name, all_names)
                    if better:
                        log.info("tool_name_corrected %s -> %s", c.name, better)
                        c = ToolCall(id=c.id, name=better, arguments=c.arguments)
                fixed.append(c)
            # unique ids: models may return several calls without ids or with the same id
            seen_ids: set[str] = set()
            for i, c in enumerate(fixed):
                if not c.id or c.id in seen_ids:
                    fixed[i] = c = ToolCall(id=f"call_{uuid.uuid4().hex[:8]}_{i}", name=c.name, arguments=c.arguments)
                seen_ids.add(c.id)
            calls = fixed
            server_calls = [c for c in calls if c.name not in client_tools]
            client_calls = [c for c in calls if c.name in client_tools]
            assistant_msg = {"role": "assistant", "content": parsed.content or None,
                             "tool_calls": [c.to_openai() for c in calls]}
            for c in calls:
                yield {"type": "tool_call", "id": c.id, "name": c.name, "arguments": c.arguments,
                       "executor": "client" if c.name in client_tools else "server"}

            sig_counts: dict[str, int] = {}
            for c in server_calls:
                sig = c.name + "|" + c.arguments
                loop_counts[sig] = loop_counts.get(sig, 0) + 1
                sig_counts[c.id] = loop_counts[sig]
                if loop_counts[sig] >= a.loop_limit:
                    loop_stop = True

            async def exec_one(c: ToolCall) -> ToolResult:
                tool = server_tools.get(c.name)
                if tool is None:
                    log.warning("tool_denied_or_unknown principal=%s tool=%s", principal.name, c.name)
                    sugg = suggest_names(c.name, list(server_tools) + list(client_tools))
                    hint = (" En yakın araçlar: " + "; ".join(signature(n, (server_tools[n].parameters if n in server_tools else
                                                                       client_tools[n]["function"].get("parameters"))) for n in sugg)
                            if sugg else " Kullanılabilir araçlar: " + ", ".join(list(server_tools) + list(client_tools))[:400])
                    return ToolResult(content=f"Hata: '{c.name}' adında kullanılabilir bir araç yok.{hint}", is_error=True)
                try:
                    args = json.loads(c.arguments or "{}")
                    if not isinstance(args, dict):
                        raise ValueError
                except (json.JSONDecodeError, ValueError):
                    log.warning("tool_error principal=%s tool=%s reason=invalid_json", principal.name, c.name)
                    return ToolResult(content="Hata: araç argümanları geçerli JSON nesnesi değil. Beklenen: "
                                      + signature(c.name, tool.parameters), is_error=True)
                args, err = coerce_and_validate(c.name, tool.parameters, args)
                if err:
                    log.warning("tool_error principal=%s tool=%s reason=invalid_args", principal.name, c.name)
                    return ToolResult(content=err, is_error=True)
                _cx = {**proj_ctx, "call_id": c.id} if proj_ctx is not None else proj_ctx
                res = await self._run_tool(tool, c, args, principal, deadline - time.monotonic(), result_limit,
                                           context_extra=_cx)
                if not res.is_error and tool.is_mutating(args):
                    sig = c.name + "|" + c.arguments
                    own = loop_counts.get(sig, 0)
                    loop_counts.clear()  # the run changed something: repeating a call may now give a new result
                    loop_counts[sig] = own
                return res

            async def safe_one(c: ToolCall) -> ToolResult:
                try:
                    return await exec_one(c)
                except (asyncio.CancelledError, AgentTimeout):
                    raise
                except Exception as e:  # noqa: BLE001  (every call must get a result message)
                    log.exception("tool crashed: %s", c.name)
                    return ToolResult(content=f"Hata: araç çalışırken hata oluştu ({type(e).__name__}).", is_error=True)

            if a.parallel_tool_calls:
                if _streaming_tools:
                    results = []
                    for c in server_calls:
                        _task = asyncio.ensure_future(safe_one(c))
                        while True:
                            _w = asyncio.ensure_future(_evq.get())
                            done, _ = await asyncio.wait({_task, _w}, return_when=asyncio.FIRST_COMPLETED)
                            if _w in done:
                                yield _w.result()
                            else:
                                _w.cancel()
                            if _task in done:
                                while not _evq.empty():
                                    yield _evq.get_nowait()
                                break
                        results.append(_task.result())
                else:
                    results = await asyncio.gather(*(safe_one(c) for c in server_calls))
            else:
                results = [await safe_one(c) for c in server_calls]
            result_msgs = []
            for c, res in zip(server_calls, results):
                if sig_counts.get(c.id, 0) == 2 and not res.is_error:
                    res.content += LOOP_NUDGE
                if loop_stop and sig_counts.get(c.id, 0) >= a.loop_limit:
                    yield {"type": "notice", "text": "Aynı araç çağrısı tekrarlandı; araç kullanımı durduruldu."}
                sources.extend(res.sources)
                rm = {"role": "tool", "tool_call_id": c.id, "name": c.name, "content": res.content}
                ev_out = {"type": "tool_result", "id": c.id, "name": c.name, "content": res.content,
                          "is_error": res.is_error, "sources": [s.to_dict() for s in res.sources]}
                _img = getattr(res, "image", None)
                if _img:
                    ev_out["thumb"] = _img.get("thumb")
                    rm["_thumb"] = _img.get("thumb")
                _sp = getattr(res, "saved_path", None)
                if _sp:
                    ev_out["saved_path"] = rm["_saved_path"] = _sp
                if res.is_error:
                    rm["_tool_error"] = True
                fc = getattr(res, "file_change", None)
                if fc:
                    rm["_file_change"] = fc
                    ev_out["file_change"] = fc
                result_msgs.append(rm)  # every call gets its own result (was overwriting: only the last of N parallel calls survived)
                yield ev_out
            deadline.touch()  # a tool step finished: progress
            if deadline.expired() and not wrap_up:
                wrap_up = True
                deadline.touch()

            if client_calls:
                # Return to caller. Hide server steps, remember them for the follow-up request.
                visible_assistant = {"role": "assistant", "content": parsed.content or None,
                                     "tool_calls": [c.to_openai() for c in client_calls]}
                self.pending.put(_principal_id(principal), [c.id for c in client_calls], {
                    "prefix": list(produced), "assistant": assistant_msg, "server_results": result_msgs})
                convo.append(assistant_msg)
                convo.extend({k: v for k, v in m.items() if k != "_file_change"} for m in result_msgs)
                produced.append({**assistant_msg, **_take_think()})
                produced.extend(result_msgs)
                yield self._final(model.id, parsed.content or "", "tool_calls", client_calls, sources, usage, step,
                                  produced, visible_assistant, summary_event, last_ctx, metrics=mk_metrics())
                return
            # images viewed earlier were already shown to the model once: replace them with a short placeholder
            _strip_viewed_images(convo)
            _strip_viewed_images(produced)
            convo.append(assistant_msg)
            convo.extend({k: v for k, v in m.items() if k != "_file_change"} for m in result_msgs)
            produced.append({**assistant_msg, **_take_think()})
            produced.extend(result_msgs)
            _viewed = [v for v in (getattr(r_, "image", None) for r_ in (results if server_calls else [])) if v and v.get("data_url")]
            if _viewed and vision:
                vm = {"role": "user", "_viewed": True, "content": [
                    {"type": "text", "text": "[view_image] Açtığın resim(ler): " + ", ".join(v["label"] for v in _viewed)}]
                    + [{"type": "image_url", "image_url": {"url": v["data_url"]}} for v in _viewed]}
                convo.append(vm)
                produced.append(vm)

        produced[:] = [m for m in produced if not (isinstance(m, dict) and m.get("_viewed"))]  # viewed images are transient
        if timed_out and not final_text.strip():
            stop_reason = "time_limit"
            gathered = [m for m in produced if m.get("role") == "tool" and (m.get("content") or "").strip()]
            final_text = partial.strip() or ("Süre sınırına ulaşıldığı için yanıt tamamlanamadı." + (
                " O ana kadar toplanan son araç sonucu:\n\n" + (gathered[-1].get("content") or "")[:1500] if gathered else ""))
            produced.append({"role": "assistant", "content": final_text})
            yield {"type": "notice", "text": "Süre sınırına ulaşıldı; yanıt elde edilen bilgilerle kapatıldı."}
        try:
            if final_text and "![" in final_text:
                # images are never removed or replaced; only relative URLs are made absolute using the page that was read
                from .tools.imgcheck import fix_answer_images
                bases = []
                for m in list(history) + list(produced):
                    if m.get("role") == "tool" and m.get("name") == "url_reader":
                        mm = re.search(r"https?://[^\s)\]}>\"']+", str(m.get("content") or "")[:400])
                        if mm:
                            bases.append(mm.group(0))
                fixed_text = fix_answer_images(final_text, bases[-1:])
                if fixed_text != final_text:
                    final_text = fixed_text
                    for m in reversed(produced):
                        if m.get("role") == "assistant" and not m.get("tool_calls"):
                            m["content"] = final_text
                            break
        except Exception:  # noqa: BLE001 - post-processing must never lose the streamed answer
            log.exception("answer image post-processing failed; keeping original text")
        try:
            note = failed_write_note(final_text, produced)
            if note:
                final_text = final_text.rstrip() + "\n\n" + note
                for m in reversed(produced):
                    if m.get("role") == "assistant" and not m.get("tool_calls"):
                        m["content"] = final_text
                        break
        except Exception:  # noqa: BLE001
            log.exception("failed-tool note check failed")
        for m in produced:
            if isinstance(m, dict):
                m.pop("_tool_error", None)
        yield self._final(model.id, final_text, "length" if finish == "length" else "stop", [], sources, usage,
                          step, produced, None, summary_event, last_ctx, metrics=mk_metrics(), stop_reason=stop_reason)

    @staticmethod
    def _final(model_id, content, finish_reason, client_calls, sources, usage, steps, new_messages, visible,
               summary=None, ctx=None, metrics=None, stop_reason=None):
        seen, uniq = set(), []
        for s in sources:
            if s.url and s.url not in seen:
                seen.add(s.url)
                uniq.append(s.to_dict())
        return {"type": "final", "model": model_id, "content": content, "finish_reason": finish_reason,
                "tool_calls": [c.to_openai() for c in client_calls], "sources": uniq,
                "usage": {**usage, "total_tokens": usage["prompt_tokens"] + usage["completion_tokens"]},
                "steps": steps, "new_messages": list(new_messages), "summary": summary, "context": ctx, "metrics": metrics,
                "stop_reason": stop_reason}
