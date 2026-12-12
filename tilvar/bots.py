"""Botlar: user-created bots with their own model/settings/tools, per-bot workspaces, inter-bot delegation,
a shared activity feed, a serialized run queue, wide configurable limits (pause, never kill) and loop detection."""
from __future__ import annotations

import asyncio
import difflib
import json
import logging
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from .agent import AgentRequest
from .auth import LOCAL_PRINCIPAL
from .project_fs import Sandbox, SandboxError, unified
from .tools.base import Tool, ToolResult

log = logging.getLogger("tilvar.bots")

COLORS = ["#3f6f8f", "#6b5b95", "#4f7a5a", "#8a6d3b", "#7a4b5c", "#3d7a7a", "#5a5f73", "#8a5a3b"]
DEFAULT_TOOLS = ["web_search", "url_reader", "calculator", "datetime"]
BOT_TOOL_NAMES = ["list_bots", "send_to_bot", "reply_to_bot", "read_activity"]
WS_TOOL_NAMES = ["list_dir", "read_file", "search_files", "write_file", "edit_file", "make_dir"]


def slugify(name: str) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").translate(tr).lower()).strip("-")
    return s or "bot"


def monogram(name: str) -> str:
    parts = [p for p in re.split(r"\s+", (name or "").strip()) if p]
    if not parts:
        return "B"
    return (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper()


# ---------------- DB ----------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS bots (
  id TEXT PRIMARY KEY, slug TEXT NOT NULL, name TEXT NOT NULL, role TEXT, system_prompt TEXT, model TEXT, think TEXT,
  num_ctx INTEGER, tools TEXT, color TEXT, unlimited INTEGER NOT NULL DEFAULT 0, unlimited_peers TEXT,
  created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS bot_workspaces (
  id TEXT PRIMARY KEY, bot_id TEXT NOT NULL, name TEXT NOT NULL, path TEXT NOT NULL, mode TEXT NOT NULL DEFAULT 'rw', created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS bot_tasks (
  id TEXT PRIMARY KEY, root_id TEXT, parent_id TEXT, from_bot TEXT, to_bot TEXT, kind TEXT NOT NULL, message TEXT,
  status TEXT NOT NULL, result TEXT, depth INTEGER NOT NULL DEFAULT 0, unlimited INTEGER NOT NULL DEFAULT 0,
  limit_extra INTEGER NOT NULL DEFAULT 0, counted INTEGER NOT NULL DEFAULT 1, pause_reason TEXT, thread_id TEXT,
  created_at REAL NOT NULL, finished_at REAL
);
CREATE INDEX IF NOT EXISTS idx_tasks_root ON bot_tasks(root_id);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, bot_id TEXT, kind TEXT NOT NULL, text TEXT, data TEXT,
  thread_id TEXT, task_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_activity_bot ON activity(bot_id, id);
"""


def init_db(db) -> None:
    with db._lock:
        db._conn.executescript(SCHEMA)
        for stmt in ("ALTER TABLE conversations ADD COLUMN bot_id TEXT", "ALTER TABLE bots ADD COLUMN icon TEXT",
                     "ALTER TABLE bots ADD COLUMN parallel INTEGER NOT NULL DEFAULT 0"):
            try:
                db._conn.execute(stmt)
            except Exception:  # noqa: BLE001
                pass
        db._conn.commit()
    merge_bot_threads(db)


def merge_bot_threads(db) -> int:
    """A bot is one person: fold every extra thread of a bot into its oldest one (messages keep their id order)."""
    merged = 0
    for r in db.query("SELECT bot_id FROM conversations WHERE bot_id IS NOT NULL GROUP BY bot_id HAVING COUNT(*) > 1"):
        convs = db.query("SELECT id FROM conversations WHERE bot_id=? ORDER BY created_at, rowid", (r["bot_id"],))
        keep, rest = convs[0]["id"], [c["id"] for c in convs[1:]]
        for cid in rest:
            db.execute("UPDATE messages SET conversation_id=? WHERE conversation_id=?", (keep, cid))
            for t, col in (("activity", "thread_id"), ("bot_tasks", "thread_id")):
                db.execute(f"UPDATE {t} SET {col}=? WHERE {col}=?", (keep, cid))
            db.execute("DELETE FROM conversations WHERE id=?", (cid,))
            merged += 1
        db.execute("UPDATE conversations SET summary=NULL, summary_upto=0 WHERE id=?", (keep,)) if rest else None
    return merged


def _bot_row(r: dict | None) -> dict | None:
    if not r:
        return None
    r = dict(r)
    r["tools"] = json.loads(r["tools"]) if r.get("tools") else list(DEFAULT_TOOLS)
    r["unlimited_peers"] = json.loads(r["unlimited_peers"]) if r.get("unlimited_peers") else []
    r["unlimited"] = bool(r.get("unlimited"))
    r["parallel"] = bool(r.get("parallel"))
    r["icon"] = r.get("icon") or "robot"
    r["monogram"] = monogram(r["name"])
    return r


class BotStore:
    def __init__(self, db):
        self.db = db
        init_db(db)

    def list(self) -> list[dict]:
        return [_bot_row(r) for r in self.db.query("SELECT * FROM bots ORDER BY created_at")]

    def get(self, bid: str) -> dict | None:
        rows = self.db.query("SELECT * FROM bots WHERE id=?", (bid,))
        return _bot_row(rows[0]) if rows else None

    def find(self, ref: str) -> dict | None:
        ref = (ref or "").strip()
        for b in self.list():
            if ref in (b["id"], b["slug"]) or b["name"].lower() == ref.lower() or b["slug"] == slugify(ref):
                return b
        return None

    def _unique_slug(self, name: str, exclude: str | None = None) -> str:
        base = slugify(name)
        taken = {b["slug"] for b in self.list() if b["id"] != exclude}
        s, i = base, 2
        while s in taken:
            s, i = f"{base}-{i}", i + 1
        return s

    def save(self, data: dict, bid: str | None = None) -> dict:
        now = time.time()
        name = str(data.get("name") or "").strip()[:60]
        if not name:
            raise ValueError("Bot adı boş olamaz.")
        fields = {
            "name": name, "role": str(data.get("role") or "")[:300], "system_prompt": str(data.get("system_prompt") or "")[:20000],
            "model": str(data.get("model") or "") or None, "think": str(data.get("think") or "") or None,
            "num_ctx": int(data["num_ctx"]) if data.get("num_ctx") else None,
            "tools": json.dumps([str(t) for t in (data.get("tools") if data.get("tools") is not None else DEFAULT_TOOLS)]),
            "color": str(data.get("color") or "") or None, "unlimited": 1 if data.get("unlimited") else 0,
            "unlimited_peers": json.dumps([str(x) for x in (data.get("unlimited_peers") or [])]),
            "icon": (str(data.get("icon") or "") or "robot")[:30], "parallel": 1 if data.get("parallel") else 0,
        }
        if bid is None:
            bid = uuid.uuid4().hex
            fields["color"] = fields["color"] or COLORS[len(self.list()) % len(COLORS)]
            fields["slug"] = self._unique_slug(name)
            cols = ["id", *fields, "created_at", "updated_at"]
            self.db.execute(f"INSERT INTO bots ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                            (bid, *fields.values(), now, now))
        else:
            fields["slug"] = self._unique_slug(name, exclude=bid)
            self.db.execute("UPDATE bots SET " + ", ".join(f"{k}=?" for k in fields) + ", updated_at=? WHERE id=?",
                            (*fields.values(), now, bid))
        return self.get(bid)

    def delete(self, bid: str) -> None:
        for c in self.db.query("SELECT id FROM conversations WHERE bot_id=?", (bid,)):
            self.db.delete_conversation(c["id"])
        self.db.execute("DELETE FROM bot_workspaces WHERE bot_id=?", (bid,))
        self.db.execute("DELETE FROM bots WHERE id=?", (bid,))

    # workspaces
    def workspaces(self, bid: str) -> list[dict]:
        return self.db.query("SELECT * FROM bot_workspaces WHERE bot_id=? ORDER BY created_at", (bid,))

    def add_workspace(self, bid: str, path: str, mode: str = "rw", name: str = "") -> dict:
        p = Path(path)
        base = re.sub(r"[^\w.-]+", "-", (name or p.name or "calisma").strip()) or "calisma"
        taken = {w["name"].lower() for w in self.workspaces(bid)}
        n, i = base, 2
        while n.lower() in taken:
            n, i = f"{base}-{i}", i + 1
        wid = uuid.uuid4().hex
        self.db.execute("INSERT INTO bot_workspaces (id, bot_id, name, path, mode, created_at) VALUES (?,?,?,?,?,?)",
                        (wid, bid, n, str(p), "ro" if mode == "ro" else "rw", time.time()))
        return self.db.query("SELECT * FROM bot_workspaces WHERE id=?", (wid,))[0]

    def threads(self, bid: str) -> list[dict]:
        return self.db.query("SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id) AS n "
                             "FROM conversations c WHERE c.bot_id=? ORDER BY c.updated_at DESC", (bid,))

    def create_thread(self, bot: dict, title: str = "Yeni konuşma") -> str:
        t = self.threads(bot["id"])
        if t:  # single timeline per bot
            return t[0]["id"]
        cid = self.db.create_conversation(bot.get("name") or title, bot.get("model"))
        self.db.execute("UPDATE conversations SET bot_id=? WHERE id=?", (bot["id"], cid))
        return cid

    def inbox_thread(self, bot: dict) -> str:
        t = self.threads(bot["id"])
        return t[0]["id"] if t else self.create_thread(bot, bot.get("name") or "Bot")

    timeline = inbox_thread


# ---------------- workspace tools ----------------
class WorkspaceSet:
    def __init__(self, workspaces: list[dict], app_config_path=None, data_dir=None):
        self.items: dict[str, tuple[Sandbox, str, dict]] = {}
        for w in workspaces:
            try:
                self.items[w["name"]] = (Sandbox(w["path"], app_config_path, data_dir), w["mode"], w)
            except SandboxError:
                continue

    def split(self, path: str | None, need_file: bool = True) -> tuple[str, Sandbox, str, str]:
        p = (path or "").replace(chr(92), "/").strip().strip("/")
        if not p or p == ".":
            raise SandboxError("Yol '<çalışma-alanı>/<göreli-yol>' biçiminde olmalı. Alanlar: " + ", ".join(self.items))
        name, _, rest = p.partition("/")
        hit = next((k for k in self.items if k.lower() == name.lower()), None)
        if hit is None and len(self.items) == 1:  # single workspace: a bare relative path means that workspace
            hit, rest = next(iter(self.items)), p
        if hit is None:
            raise SandboxError(f"'{name}' adında çalışma alanı yok. Alanlar: " + (", ".join(self.items) or "(yok)"))
        sb, mode, _ = self.items[hit]
        if need_file and not rest:
            raise SandboxError("Dosya yolu gerekli: " + hit + "/<göreli-yol>")
        return hit, sb, mode, rest or "."


class _WsTool(Tool):
    source = "workspace"
    sensitive = True

    def __init__(self, ws: WorkspaceSet, cid: str, backup_root: Path, mgr: "BotManager", rc: "RunCtx"):
        self.ws, self.cid, self.backup_root, self.mgr, self.rc = ws, cid, backup_root, mgr, rc

    async def run(self, args, ctx):
        try:
            return await asyncio.to_thread(self._do, args)
        except SandboxError as e:
            return ToolResult(f"Hata: {e}", is_error=True)
        except OSError as e:
            return ToolResult(f"Hata: dosya işlemi başarısız ({e.strerror or type(e).__name__}).", is_error=True)

    def _rw(self, mode: str, name: str):
        if mode != "rw":
            raise SandboxError(f"'{name}' çalışma alanı salt okunur.")

    def _change(self, r: dict, name: str) -> ToolResult:
        res = ToolResult(r["content"])
        ch = dict(r["change"] or {})
        if ch:
            ch["path"] = name + "/" + ch["path"]
            ch["workspace"] = name
        res.file_change = ch or None
        return res


def _p(desc):
    return {"type": "string", "description": desc}


class WsListDir(_WsTool):
    name = "list_dir"
    description = "Botun çalışma alanlarını veya bir klasörü ağaç olarak listeler. path boşsa tüm alanlar. Yollar '<alan>/<göreli-yol>'."
    parameters = {"type": "object", "properties": {"path": _p("ör. 'notlar' ya da 'notlar/src'"), "depth": {"type": "integer"}}}

    def _do(self, a):
        if not (a.get("path") or "").strip(" ./"):
            out = []
            for n, (sb, mode, _) in self.ws.items.items():
                out.append(f"[{n}] ({'okuma-yazma' if mode == 'rw' else 'salt okunur'})\n" + sb.list_dir(".", min(int(a.get("depth") or 2), 3)))
            return ToolResult("\n\n".join(out) or "Bu botun çalışma alanı yok.")
        n, sb, _, rest = self.ws.split(a.get("path"), need_file=False)
        return ToolResult(f"[{n}]\n" + sb.list_dir(rest, a.get("depth") or 2))


class WsReadFile(_WsTool):
    name = "read_file"
    description = "Çalışma alanındaki metin dosyasını satır numaralarıyla okur. path: '<alan>/<göreli-yol>'."
    parameters = {"type": "object", "properties": {"path": _p("ör. 'notlar/README.md'"), "start_line": {"type": "integer"}, "end_line": {"type": "integer"}}, "required": ["path"]}

    def _do(self, a):
        n, sb, _, rest = self.ws.split(a.get("path"))
        return ToolResult(sb.read_file(rest, a.get("start_line"), a.get("end_line")))


class WsSearch(_WsTool):
    name = "search_files"
    description = "Çalışma alanlarında dosya adı (glob) ve/veya içerik (query) arar. path verilmezse tüm alanlarda."
    parameters = {"type": "object", "properties": {"query": _p("içerik"), "glob": _p("dosya adı deseni"), "path": _p("'<alan>' veya '<alan>/<klasör>'")}}

    def _do(self, a):
        targets = []
        if (a.get("path") or "").strip(" ./"):
            n, sb, _, rest = self.ws.split(a.get("path"), need_file=False)
            targets = [(n, sb, rest)]
        else:
            targets = [(n, sb, ".") for n, (sb, _, _) in self.ws.items.items()]
        out = []
        for n, sb, rest in targets:
            r = sb.search_files(a.get("query") or "", a.get("glob") or "", rest)
            if r != "Sonuç yok.":
                out.append(f"[{n}] " + r)
        return ToolResult("\n".join(out) or "Sonuç yok.")


class WsWrite(_WsTool):
    name = "write_file"
    description = "Çalışma alanında yeni dosya oluşturur ya da tamamını değiştirir. path: '<alan>/<göreli-yol>'."
    parameters = {"type": "object", "properties": {"path": _p("ör. 'notlar/ozet.md'"), "content": _p("tam içerik")}, "required": ["path", "content"]}

    def is_mutating(self, args):
        return True

    def _do(self, a):
        n, sb, mode, rest = self.ws.split(a.get("path"))
        self._rw(mode, n)
        return self._change(sb.write_file(rest, a.get("content", ""), self.cid, self.backup_root), n)


class WsEdit(_WsTool):
    name = "edit_file"
    description = "Dosyadaki birebir old_string metnini new_string ile değiştirir (benzersiz olmalı ya da replace_all=true)."
    parameters = {"type": "object", "properties": {"path": _p("'<alan>/<göreli-yol>'"), "old_string": _p("eski"), "new_string": _p("yeni"), "replace_all": {"type": "boolean"}}, "required": ["path", "old_string", "new_string"]}

    def is_mutating(self, args):
        return True

    def _do(self, a):
        n, sb, mode, rest = self.ws.split(a.get("path"))
        self._rw(mode, n)
        return self._change(sb.edit_file(rest, a.get("old_string"), a.get("new_string", ""), self.cid, self.backup_root, bool(a.get("replace_all"))), n)


class WsMkdir(_WsTool):
    name = "make_dir"
    description = "Çalışma alanında klasör oluşturur. path: '<alan>/<klasör>'."
    parameters = {"type": "object", "properties": {"path": _p("'<alan>/<klasör>'")}, "required": ["path"]}

    def is_mutating(self, args):
        return True

    def _do(self, a):
        n, sb, mode, rest = self.ws.split(a.get("path"))
        self._rw(mode, n)
        return ToolResult(sb.make_dir(rest)["content"])


# ---------------- inter-bot tools ----------------
class _BotTool(Tool):
    source = "bots"

    def __init__(self, mgr: "BotManager", rc: "RunCtx"):
        self.mgr, self.rc = mgr, rc


class ListBots(_BotTool):
    name = "list_bots"
    description = "Diğer botları listeler: ad, görev, model ve çalışma alanları."
    parameters = {"type": "object", "properties": {}}

    async def run(self, args, ctx):
        out = []
        for b in self.mgr.store.list():
            ws = ", ".join(f"{w['name']}({w['mode']})" for w in self.mgr.store.workspaces(b["id"])) or "yok"
            me = " (sen)" if b["id"] == self.rc.bot["id"] else ""
            out.append(f"- {b['name']}{me}: {b.get('role') or '-'} | model: {b.get('model') or 'varsayılan'} | çalışma alanları: {ws} | durum: {self.mgr.status(b['id'])}")
        return ToolResult("\n".join(out) or "Bot yok.")


class SendToBot(_BotTool):
    name = "send_to_bot"
    description = ("Başka bir bota görev verir; hedef bot gerçekten çalışır (web araması, dosya vb.). wait=true (varsayılan): "
                   "sonuç bu aracın cevabı olarak gelir. wait=false: sonuç gelince otomatik devam edersin.")
    parameters = {"type": "object", "properties": {"bot": _p("hedef botun adı"), "message": _p("görev ya da mesaj"),
                                                   "wait": {"type": "boolean", "description": "cevabı bekle (varsayılan true)"}},
                  "required": ["bot", "message"]}

    @property
    def timeout(self):
        return self.mgr.cfg.wait_timeout_seconds + 120

    def is_mutating(self, args):
        return True

    async def run(self, args, ctx):
        try:
            return ToolResult(await self.mgr.send(self.rc, str(args.get("bot") or ""), str(args.get("message") or ""),
                                                  args.get("wait", True) is not False))
        except BotError as e:
            return ToolResult(f"Hata: {e}", is_error=True)


class ReplyToBot(_BotTool):
    name = "reply_to_bot"
    description = "Başka bir bota rapor/cevap mesajı bırakır (onu çalıştırmaz). Kısa durum bildirimi için."
    parameters = {"type": "object", "properties": {"bot": _p("hedef bot"), "message": _p("mesaj")}, "required": ["bot", "message"]}

    def is_mutating(self, args):
        return True

    async def run(self, args, ctx):
        try:
            return ToolResult(await self.mgr.reply(self.rc, str(args.get("bot") or ""), str(args.get("message") or "")))
        except BotError as e:
            return ToolResult(f"Hata: {e}", is_error=True)


class ReadActivity(_BotTool):
    name = "read_activity"
    description = "Ortak etkinlik akışını okur (botların mesajları, görevleri, araç çağrıları, dosya değişiklikleri)."
    parameters = {"type": "object", "properties": {"bot": _p("yalnızca bu bot (isteğe bağlı)"), "limit": {"type": "integer"}}}

    async def run(self, args, ctx):
        b = self.mgr.store.find(args.get("bot")) if args.get("bot") else None
        rows = self.mgr.activity(b["id"] if b else None, min(int(args.get("limit") or 20), 100))
        names = {x["id"]: x["name"] for x in self.mgr.store.list()}
        lines = [f"{time.strftime('%H:%M:%S', time.localtime(r['ts']))} {names.get(r['bot_id'], '-')} [{r['kind']}] {(r['text'] or '')[:200]}" for r in reversed(rows)]
        return ToolResult("\n".join(lines) or "Etkinlik yok.")


class BotError(Exception):
    pass


class Paused(Exception):
    pass


RESEARCH_RULE = ("Aramada mesajı aynen kopyalama; yalnızca anahtar kelimeleri yaz (ör. 'Cayadev'). Sonuçlar konu dışıysa 2-3 farklı sorgu dene: "
                 "yalın ad, ad + nedir, ad + .com, İngilizce. Ad bir markaya benziyorsa url_reader ile https://<ad>.com sayfasını oku. "
                 "Başka bir ad uydurma; ancak bunlar sonuçsuz kalırsa neleri denediğini yazıp kullanıcıya sor.")


class RunCtx:
    def __init__(self, bot: dict, thread_id: str, root_id: str | None = None, depth: int = 0, user_text: str = ""):
        self.bot, self.thread_id, self.root_id, self.depth, self.user_text = bot, thread_id, root_id, depth, user_text
        self.slot: Slot | None = None
        self.files = 0
        self.retries = 0
        self.sender = ""
        self.sent = 0


class Slot:
    """One generation slot. Main pool = bots.concurrency (default 1); bots with 'parallel' may also use the extra pool
    (max_parallel - concurrency). Also holds the bot's own lock so one bot handles one thing at a time."""

    def __init__(self, mgr: "BotManager", bot_id: str, parallel: bool | None = None):
        self.mgr, self.bot_id, self.held = mgr, bot_id, False
        if parallel is None:
            b = mgr.store.get(bot_id)
            parallel = bool(b and b.get("parallel"))
        self.parallel, self.pool, self.lock_held = parallel, None, False

    async def acquire(self):
        m = self.mgr
        m._bump(self.bot_id, "queued", 1)
        try:
            lk = m.bot_lock(self.bot_id)
            await lk.acquire()
            self.lock_held = True
            main, extra = m.sem(), m.extra_sem()
            if not self.parallel or extra is None:
                await main.acquire(); self.pool = "main"
            else:
                while True:
                    if not main.locked():
                        await main.acquire(); self.pool = "main"; break
                    if not extra.locked():
                        await extra.acquire(); self.pool = "extra"; break
                    await m.slot_freed_wait()
        except BaseException:
            if self.lock_held:
                m.bot_lock(self.bot_id).release(); self.lock_held = False
            raise
        finally:
            m._bump(self.bot_id, "queued", -1)
        self.held = True
        m.slot_of[self.bot_id] = 2 if self.pool == "extra" else 1
        m._bump(self.bot_id, "running", 1)

    def release(self):
        if self.held:
            self.held = False
            m = self.mgr
            m._bump(self.bot_id, "running", -1)
            m.slot_of.pop(self.bot_id, None)
            (m.extra_sem() if self.pool == "extra" else m.sem()).release()
            self.pool = None
            if self.lock_held:
                m.bot_lock(self.bot_id).release(); self.lock_held = False
            m.slot_freed()


class BotManager:
    def __init__(self, state):
        self.state = state
        self.store = BotStore(state.db)
        try:  # runs do not survive a restart: close what was left open
            state.db.execute("UPDATE bot_tasks SET status='interrupted', finished_at=? WHERE status IN ('queued','running','waiting','paused')", (time.time(),))
        except Exception:  # noqa: BLE001
            pass
        self._sem: asyncio.Semaphore | None = None
        self._sem_n = 0
        self.counts: dict[str, dict[str, int]] = {}
        self.listeners: set[asyncio.Queue] = set()
        self.tasks: set[asyncio.Task] = set()
        self.ui_runs: dict[str, asyncio.Event] = {}
        self.resume: dict[str, asyncio.Event] = {}
        self.decisions: dict[str, dict] = {}
        self.progress: dict[str, int] = {}
        self.loopmem: dict[str, dict] = {}
        self.stopped_at = 0.0
        self._extra: asyncio.Semaphore | None = None
        self._extra_n = -1
        self._locks: dict[str, asyncio.Lock] = {}
        self._freed: asyncio.Event | None = None
        self.slot_of: dict[str, int] = {}
        self.handles: dict[str, asyncio.Task] = {}
        self.ui_run_bot: dict[str, str] = {}

    def bot_lock(self, bid: str) -> asyncio.Lock:
        return self._locks.setdefault(bid, asyncio.Lock())

    def extra_sem(self) -> asyncio.Semaphore | None:
        n = max(0, min(int(self.cfg.max_parallel or 1), 8) - max(1, int(self.cfg.concurrency or 1)))
        if n <= 0:
            return None
        if self._extra is None or self._extra_n != n:
            self._extra, self._extra_n = asyncio.Semaphore(n), n
        return self._extra

    async def slot_freed_wait(self):
        if self._freed is None:
            self._freed = asyncio.Event()
        self._freed.clear()
        await self._freed.wait()

    def slot_freed(self):
        if self._freed is not None:
            self._freed.set()

    @property
    def cfg(self):
        return self.state.config.bots

    def sem(self) -> asyncio.Semaphore:
        n = max(1, int(self.cfg.concurrency or 1))
        if self._sem is None or self._sem_n != n:
            self._sem, self._sem_n = asyncio.Semaphore(n), n
        return self._sem

    # ---- status / feed ----
    def _bump(self, bid: str, key: str, d: int):
        c = self.counts.setdefault(bid, {"running": 0, "queued": 0, "paused": 0})
        c[key] = max(0, c[key] + d)
        self.broadcast({"type": "status", "bot_id": bid, "status": self.status(bid)})

    def status(self, bid: str) -> str:
        c = self.counts.get(bid) or {}
        if c.get("paused"):
            return "paused"
        if c.get("running"):
            return "running"
        if c.get("queued"):
            return "queued"
        return "idle"

    def broadcast(self, ev: dict):
        for q in list(self.listeners):
            try:
                q.put_nowait(ev)
            except asyncio.QueueFull:
                pass

    def log(self, kind: str, bot_id: str | None, text: str, data: dict | None = None, thread_id: str | None = None,
            task_id: str | None = None) -> dict:
        ts = time.time()
        cur = self.state.db.execute("INSERT INTO activity (ts, bot_id, kind, text, data, thread_id, task_id) VALUES (?,?,?,?,?,?,?)",
                                    (ts, bot_id, kind, (text or "")[:4000], json.dumps(data or {}, ensure_ascii=False), thread_id, task_id))
        row = {"id": cur.lastrowid, "ts": ts, "bot_id": bot_id, "kind": kind, "text": (text or "")[:4000], "data": data or {},
               "thread_id": thread_id, "task_id": task_id}
        self.broadcast({"type": "activity", "item": row})
        return row

    def activity(self, bot_id: str | None = None, limit: int = 100, before: int | None = None) -> list[dict]:
        q, p = "SELECT * FROM activity WHERE 1=1", []
        if bot_id:
            q += " AND (bot_id=? OR data LIKE ?)"
            p += [bot_id, f'%"{bot_id}"%']
        if before:
            q += " AND id<?"
            p.append(before)
        rows = self.state.db.query(q + " ORDER BY id DESC LIMIT ?", (*p, limit))
        for r in rows:
            r["data"] = json.loads(r["data"]) if r.get("data") else {}
        return rows

    # ---- requests ----
    def build_request(self, bot: dict, messages: list[dict], rc: RunCtx) -> AgentRequest:
        cfg = self.state.config
        sel = []
        mcp_names = set(self.state.tools.mcp_tools)
        for t in bot["tools"]:
            if t.startswith("mcp:"):
                sel += [n for n in mcp_names if n.startswith(t[4:] + "__")]
            else:
                sel.append(t)
        extra: dict[str, Tool] = {}
        wss = self.store.workspaces(bot["id"])
        ws_note = ""
        if wss:
            wset = WorkspaceSet(wss, self.state.store.path, cfg.data_path())
            for cls in (WsListDir, WsReadFile, WsSearch, WsWrite, WsEdit, WsMkdir):
                extra[cls.name] = cls(wset, rc.thread_id, cfg.data_path() / "file-backups", self, rc)
            _rw = [w for w in wss if w.get("mode") == "rw" and w["name"] in wset.items] or [w for w in wss if w["name"] in wset.items]
            if _rw:
                from .tools.run_command import RunCommand
                extra["run_command"] = RunCommand(wset.items[_rw[0]["name"]][0], getattr(rc, "thread_id", "") or "")
            ws_note = "Çalışma alanların (dosya yolları '<alan>/<göreli-yol>' biçiminde):\n" + "\n".join(
                f"- {w['name']}: {w['path']} ({'okuma-yazma' if w['mode'] == 'rw' else 'salt okunur'})" for w in wss)
        others = [b for b in self.store.list() if b["id"] != bot["id"]]
        if others:
            for cls in (ListBots, SendToBot, ReadActivity):
                extra[cls.name] = cls(self, rc)
        opts: dict[str, Any] = {}
        if bot.get("think"):
            opts["think"] = {"on": True, "off": False}.get(bot["think"], bot["think"])
        if bot.get("num_ctx"):
            opts["num_ctx"] = bot["num_ctx"]
        parts = [f"[Bot kimliği]\nAdın: {bot['name']}." + (f" Görevin: {bot['role']}" if bot.get("role") else "")]
        if bot.get("system_prompt"):
            parts.append("[Talimatlar]\n" + bot["system_prompt"])
        if others:
            parts.append("[Diğer botlar]\n" + "\n".join(f"- {b['name']}: {b.get('role') or '-'}" for b in others) +
                         "\nGerektiğinde send_to_bot ile onlara iş devredebilirsin. Başka bir bottan gelen işi yap ve sonucu son cevabında net olarak yaz "
                         "(cevabın otomatik olarak gönderen bota iletilir).")
        if getattr(rc, "sender", ""):
            parts.append(f"[Son mesaj]\nSon mesaj {rc.sender} botundan geldi.")
        if "web_search" in bot["tools"]:
            parts.append("[Araştırma]\n" + RESEARCH_RULE)
        parts.append("[Kurallar]\nBir dosyanın, sonucun ya da araştırmanın var olduğunu ancak bir araç sonucu bunu gösteriyorsa söyle; "
                     "asla uydurma. İş devretmek için send_to_bot kullan; 'bekliyorum', 'araştırma devam ediyor' gibi ilerleme iddiasıyla cevabı bitirme. "
                     "Dosya yazman istendiyse write_file aracını gerçekten çağır. Yeni bir istek geldiğinde önceki konuşmadaki sonuçları hazır sayma; istenen araçları (send_to_bot, write_file vb.) bu istek için yeniden çağır.")
        if ws_note:
            parts.append(ws_note)
        return AgentRequest(messages=messages, model=bot.get("model") or cfg.default_model, options=opts or None,
                            server_tools=sel, extra_tools=extra, system_extra="\n\n".join(parts),
                            timeout_seconds=self.cfg.run_timeout_seconds, project_local=True)

    def on_event(self, rc: RunCtx, ev: dict):
        t = ev.get("type")
        if t == "tool_call" and ev.get("name") == "send_to_bot":
            rc.sent += 1
        b = rc.bot
        if t == "tool_call" and ev.get("name") not in BOT_TOOL_NAMES:
            self.log("tool", b["id"], f"{ev['name']}({(ev.get('arguments') or '')[:160]})", {"tool": ev["name"]}, rc.thread_id, rc.root_id)
        elif t == "tool_result":
            if ev.get("name") not in BOT_TOOL_NAMES and not ev.get("is_error") and rc.root_id:
                self.progress[rc.root_id] = self.progress.get(rc.root_id, 0) + 1
            fc = ev.get("file_change")
            if fc:
                rc.files += 1
                if rc.root_id:
                    self.progress[rc.root_id] = self.progress.get(rc.root_id, 0) + 1
                self.log("file", b["id"], f"{ {'create': 'Oluşturuldu', 'overwrite': 'Üzerine yazıldı', 'edit': 'Düzenlendi'}.get(fc.get('kind'), 'Değişti')}: {fc.get('path')}",
                         {"path": fc.get("path"), "backup": fc.get("backup"), "diff": (fc.get("diff") or "")[:3000]}, rc.thread_id, rc.root_id)

    async def run_bot(self, bot: dict, thread_id: str, rc: RunCtx) -> str:
        """Run one turn of a bot on its thread (the incoming message is already stored). Returns the final text."""
        from .api_ui import _history_for_model, _hydrate_attachments
        db = self.state.db
        slot = Slot(self, bot["id"])
        rc.slot = slot
        await slot.acquire()
        try:
            conv = db.get_conversation(thread_id) or {}
            upto = int(conv.get("summary_upto") or 0)
            rows = [r for r in db.get_messages(thread_id) if r["id"] > upto]
            _hydrate_attachments(self.state, rows)
            last_u = next((r for r in reversed(rows) if r["role"] == "user"), None)
            rc.sender = ((last_u or {}).get("meta") or {}).get("from_name") or ""
            req = self.build_request(bot, _history_for_model(rows, False), rc)
            req.summary = conv.get("summary") or ""
            final = ""
            async for ev in self.state.agent.run(req, LOCAL_PRINCIPAL):
                self.on_event(rc, ev)
                t = ev.get("type")
                if t == "summary":
                    covered = int(ev.get("covered") or 0)
                    if 0 < covered <= len(rows):
                        db.set_summary(thread_id, ev["text"], rows[covered - 1]["id"])
                        self.log("summary", bot["id"], "Önceki konuşma özetlendi.", {}, thread_id, rc.root_id)
                if t == "final":
                    final = ev.get("content") or ""
                    persist_final(db, thread_id, ev)
            self.after_run(bot, final, thread_id, rc)
            self.broadcast({"type": "thread", "thread_id": thread_id, "bot_id": bot["id"]})
            return final
        finally:
            slot.release()

    _CLAIM_RE = re.compile(r"([\w.-]+\.(?:md|txt|csv|json|html|py|js|yaml|yml))[^\n]{0,80}?(oluşturuldu|oluşturdum|oluşturdu|kaydedildi|kaydettim|kaydetti|yazıldı|yazdım|yazdı|hazırlandı|hazırladı|hazırladım|created|saved)"
                           r"|(oluşturuldu|oluşturdum|oluşturdu|kaydedildi|kaydettim|kaydetti|yazdım|yazıldı|hazırladı|hazırladım)[^\n]{0,80}?([\w.-]+\.(?:md|txt|csv|json|html))", re.I)

    def after_run(self, bot: dict, final: str, thread_id: str, rc: "RunCtx") -> None:
        """Bookkeeping after a bot turn: close the user's root task, flag fake waiting, and re-run once when the bot
        claims it wrote a file although no file tool ran."""
        db = self.state.db
        if rc.depth == 0 and rc.root_id:
            db.execute("UPDATE bot_tasks SET status='done', finished_at=? WHERE id=? AND status IN ('running','queued')", (time.time(), rc.root_id))
            self.broadcast({"type": "task", "id": rc.root_id})
        fake_wait = self.guard(bot, final, thread_id, rc)
        others = [b for b in self.store.list() if b["id"] != bot["id"] and b.get("enabled", True)] if hasattr(self.store, "list") else []
        if (final and rc.sent == 0 and rc.retries < 1 and others and (fake_wait or self._DELEG_RE.search(final))):
            self.log("warning", bot["id"], "Uyarı: bot görevi ilettiğini söyledi ama send_to_bot çağrılmadı; düzeltme isteniyor.", {"text": final[:300]}, thread_id, rc.root_id)
            db.add_message(thread_id, {"role": "user", "content": "[Sistem denetimi] Görevi gönderdiğini ya da beklediğini söyledin ama send_to_bot aracı çağrılmadı; "
                                                                   "hiçbir bot bu işi almadı. Şimdi send_to_bot aracını gerçekten çağır, sonucu alınca cevabını yaz."},
                           meta={"from_bot": "system", "from_name": "Sistem denetimi", "from_color": "#52525b", "report": True})
            again = RunCtx(bot, thread_id, rc.root_id, rc.depth, "düzeltme")
            again.retries = rc.retries + 1
            self._spawn(self.run_bot(bot, thread_id, again))
            return
        has_rw = any(w["mode"] == "rw" for w in self.store.workspaces(bot["id"]))
        if final and has_rw and rc.files == 0 and rc.retries < 1 and self._CLAIM_RE.search(final):
            self.log("warning", bot["id"], "Uyarı: bot dosya yazdığını söyledi ama hiçbir dosya aracı çalışmadı; düzeltme isteniyor.", {"text": final[:300]}, thread_id, rc.root_id)
            db.add_message(thread_id, {"role": "user", "content": "[Sistem denetimi] Dosya oluşturduğunu söyledin ama write_file aracı çağrılmadı; diskte böyle bir dosya yok. "
                                                                   "Şimdi write_file aracını gerçekten çağırarak dosyayı yaz (yol: '<alan>/<dosya>'). Yazamıyorsan bunu açıkça söyle."},
                           meta={"from_bot": "system", "from_name": "Sistem denetimi", "from_color": "#52525b", "report": True})
            again = RunCtx(bot, thread_id, rc.root_id, rc.depth, "düzeltme")
            again.retries = rc.retries + 1
            self._spawn(self.run_bot(bot, thread_id, again))

    _DELEG_RE = re.compile(r"(gönderildi|gönderdim|iletildi|ilettim|devrettim|devredildi|görev verildi|görevi verdim)", re.I)
    _WAIT_RE = re.compile(r"(bekliyorum|bekleyeceğim|bekleniyor|araştırma devam ediyor|sonuç gelince|i'?m waiting|will wait)", re.I)

    def guard(self, bot: dict, final: str, thread_id: str, rc: "RunCtx") -> bool:
        """Flag 'I am waiting' answers when no task of this bot is actually pending."""
        if not final or not self._WAIT_RE.search(final):
            return False
        pend = self.state.db.query("SELECT COUNT(*) AS n FROM bot_tasks WHERE from_bot=? AND kind='delegate' AND status IN ('queued','running')", (bot["id"],))
        if pend and pend[0]["n"]:
            return False
        self.log("warning", bot["id"], "Uyarı: bot bekleme/ilerleme iddia etti ama bekleyen bir görev yok.", {"text": final[:300]}, thread_id, rc.root_id)
        return True

    # ---- reset ----
    async def reset_bot(self, bid: str) -> dict:
        """Forget this bot's conversation (timeline, tool calls, summary); keep its settings. Cancels its runs/tasks first."""
        bot = self.store.get(bid)
        if not bot:
            raise BotError("Bot bulunamadı.")
        db = self.state.db
        n = 0
        for rid, b in list(self.ui_run_bot.items()):
            if b == bid and rid in self.ui_runs:
                self.ui_runs[rid].set(); n += 1
        rows = db.query("SELECT id FROM bot_tasks WHERE (to_bot=? OR from_bot=?) AND status IN ('queued','running','waiting','paused')", (bid, bid))
        for r in rows:
            h = self.handles.get(r["id"])
            if h and not h.done():
                h.cancel(); n += 1
            ev = self.resume.get(r["id"])
            if ev and not ev.is_set():
                self.decisions[r["id"]] = {"action": "stop"}; ev.set()
        db.execute("UPDATE bot_tasks SET status='cancelled', finished_at=? WHERE (to_bot=? OR from_bot=?) AND status IN ('queued','running','waiting','paused')",
                   (time.time(), bid, bid))
        await asyncio.sleep(0)
        removed = 0
        for t in self.store.threads(bid):
            removed += int(t.get("n") or 0)
            db.execute("DELETE FROM messages WHERE conversation_id=?", (t["id"],))
            db.execute("UPDATE conversations SET summary=NULL, summary_upto=0 WHERE id=?", (t["id"],))
        self.progress.clear()
        self.log("bot", bid, f"Bot sıfırlandı: {bot['name']} (konuşma geçmişi silindi, {removed} mesaj).", {"reset": True, "cancelled": n})
        self.broadcast({"type": "thread", "thread_id": self.store.timeline(bot), "bot_id": bid})
        return {"ok": True, "removed": removed, "cancelled": n}

    # ---- tasks panel ----
    def list_tasks(self, limit: int = 100) -> list[dict]:
        rows = self.state.db.query("SELECT * FROM bot_tasks WHERE kind IN ('delegate','root') ORDER BY created_at DESC LIMIT ?", (limit,))
        names = {b["id"]: b for b in self.store.list()}
        rows = [r for r in rows if r.get("to_bot") in names and (not r.get("from_bot") or r["from_bot"] in names)]
        for r in rows:
            r["from_name"] = names.get(r.get("from_bot"), {}).get("name") if r.get("from_bot") else "Kullanıcı"
            r["to_name"] = names.get(r.get("to_bot"), {}).get("name")
            r["slot"] = self.slot_of.get(r.get("to_bot")) if r.get("status") == "running" else None
        return rows

    def stop_task(self, tid: str) -> dict:
        h = self.handles.get(tid)
        if h and not h.done():
            h.cancel()
        t = self.task(tid)
        if t and t["kind"] == "root" and t["status"] == "paused":
            self.decide(tid, "stop")
        self.state.db.execute("UPDATE bot_tasks SET status='cancelled', finished_at=? WHERE id=? AND status IN ('queued','running','waiting','paused')", (time.time(), tid))
        self.broadcast({"type": "task", "id": tid})
        return self.task(tid) or {}

    async def retry_task(self, tid: str) -> dict:
        t = self.task(tid)
        if not t or t["kind"] != "delegate":
            raise BotError("Görev bulunamadı.")
        frm = self.store.get(t["from_bot"]) if t.get("from_bot") else None
        if not frm:
            raise BotError("Görevi gönderen bot artık yok.")
        to = self.store.get(t["to_bot"])
        if not to:
            raise BotError("Hedef bot artık yok.")
        rc = RunCtx(frm, self.store.timeline(frm), t.get("root_id"), max(0, int(t.get("depth") or 1) - 1), t.get("message") or "")
        msg = await self.send(rc, to["name"], t.get("message") or "", False)
        return {"ok": True, "message": msg}

    # ---- delegation ----
    def _ensure_root(self, rc: RunCtx) -> str:
        if rc.root_id:
            return rc.root_id
        rid = uuid.uuid4().hex
        self.state.db.execute("INSERT INTO bot_tasks (id, root_id, parent_id, from_bot, to_bot, kind, message, status, depth, thread_id, created_at) "
                              "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (rid, rid, None, None, rc.bot["id"], "root", rc.user_text[:4000], "running", 0, rc.thread_id, time.time()))
        rc.root_id = rid
        return rid

    def task(self, tid: str) -> dict | None:
        r = self.state.db.query("SELECT * FROM bot_tasks WHERE id=?", (tid,))
        return r[0] if r else None

    def _exempt(self, root: dict, a: dict, b: dict) -> bool:
        if root.get("unlimited") or a.get("unlimited"):
            return True
        if b["id"] in (a.get("unlimited_peers") or []) or a["id"] in (b.get("unlimited_peers") or []):
            return True
        pairs = {frozenset(p) for p in (self.cfg.pair_allowlist or []) if len(p) == 2}
        return frozenset((a["slug"], b["slug"])) in pairs or frozenset((a["name"], b["name"])) in pairs

    async def _check(self, rc: RunCtx, root_id: str, target: dict, message: str) -> bool:
        """Limits + loop detection. Pauses (waits for the user) instead of failing. Returns 'counted'."""
        while True:
            root = self.task(root_id)
            exempt = self._exempt(root, rc.bot, target)
            reason = None
            if self.cfg.limit_enabled and not exempt:
                n = self.state.db.query("SELECT COUNT(*) AS n FROM bot_tasks WHERE root_id=? AND kind IN ('delegate','reply') AND counted=1", (root_id,))[0]["n"]
                lim = self.cfg.max_messages_per_task + int(root.get("limit_extra") or 0)
                if n >= lim:
                    reason = f"Mesaj sınırına ulaşıldı ({n}/{lim})."
            if reason is None and self.cfg.loop_detection:
                key = "|".join(sorted((rc.bot["id"], target["id"])))
                mem = self.loopmem.setdefault(root_id, {})
                prev = mem.get(key)
                prog = self.progress.get(root_id, 0)
                rounds = 0
                if prev and prev["progress"] == prog and difflib.SequenceMatcher(None, prev["text"], message).ratio() >= self.cfg.loop_similarity:
                    rounds = prev["rounds"] + 1
                mem[key] = {"text": message, "progress": prog, "rounds": rounds}
                if rounds >= self.cfg.loop_rounds:
                    reason = f"Olası döngü: {rc.bot['name']} ve {target['name']} {rounds + 1} turdur neredeyse aynı mesajları ilerleme olmadan gönderiyor."
                    mem[key]["rounds"] = 0
            if reason is None:
                return not exempt
            await self._pause(rc, root_id, reason)

    async def _pause(self, rc: RunCtx, root_id: str, reason: str):
        db = self.state.db
        db.execute("UPDATE bot_tasks SET status='paused', pause_reason=? WHERE id=?", (reason, root_id))
        ev = self.resume.setdefault(root_id, asyncio.Event())
        ev.clear()
        self.log("paused", rc.bot["id"], reason, {"root_id": root_id}, rc.thread_id, root_id)
        self.broadcast({"type": "paused", "root_id": root_id, "reason": reason, "bot_id": rc.bot["id"]})
        self._bump(rc.bot["id"], "paused", 1)
        held = rc.slot is not None and rc.slot.held
        if held:
            rc.slot.release()
        try:
            await ev.wait()
        finally:
            self._bump(rc.bot["id"], "paused", -1)
            if held:
                await rc.slot.acquire()
        d = self.decisions.pop(root_id, {"action": "continue"})
        if d.get("action") == "stop":
            db.execute("UPDATE bot_tasks SET status='cancelled', pause_reason=NULL, finished_at=? WHERE id=? AND status='paused'", (time.time(), root_id))
            raise BotError("Görev kullanıcı tarafından durduruldu.")
        db.execute("UPDATE bot_tasks SET status='running', pause_reason=NULL WHERE id=?", (root_id,))

    def decide(self, root_id: str, action: str, amount: int = 0) -> dict:
        root = self.task(root_id)
        if not root:
            raise BotError("Görev bulunamadı.")
        db = self.state.db
        if action == "unlimited":
            db.execute("UPDATE bot_tasks SET unlimited=1 WHERE id=?", (root_id,))
        elif action in ("continue", "raise"):
            add = int(amount) if action == "raise" and amount else int(self.cfg.continue_allowance)
            db.execute("UPDATE bot_tasks SET limit_extra=limit_extra+? WHERE id=?", (max(1, add), root_id))
        self.decisions[root_id] = {"action": action}
        if action == "stop":
            db.execute("UPDATE bot_tasks SET status='cancelled', pause_reason=NULL, finished_at=? WHERE id=? AND status='paused'", (time.time(), root_id))
        elif root_id not in self.resume:  # stale pause (e.g. after a restart): nothing is waiting any more
            db.execute("UPDATE bot_tasks SET status='cancelled', pause_reason=NULL WHERE id=? AND status='paused'", (root_id,))
        self.log("resumed", root.get("to_bot"), {"continue": "Devam edildi", "raise": f"Sınır {amount} artırıldı",
                                                  "unlimited": "Bu görev sınırsız yapıldı", "stop": "Durduruldu"}.get(action, action),
                 {"root_id": root_id}, root.get("thread_id"), root_id)
        ev = self.resume.get(root_id)
        if ev:
            ev.set()
        return self.task(root_id)

    def paused_tasks(self) -> list[dict]:
        rows = self.state.db.query("SELECT * FROM bot_tasks WHERE status='paused' AND kind='root' ORDER BY created_at DESC")
        live = []
        for r in rows:
            ev = self.resume.get(r["id"])
            if ev is None:  # nobody waits on it any more (server restart): not resumable
                self.state.db.execute("UPDATE bot_tasks SET status='interrupted', pause_reason=NULL WHERE id=?", (r["id"],))
            else:
                live.append(r)
        return live

    async def send(self, rc: RunCtx, ref: str, message: str, wait: bool) -> str:
        target = self.store.find(ref)
        if not target:
            raise BotError(f"'{ref}' adında bot yok. Botlar: " + ", ".join(b["name"] for b in self.store.list()))
        if target["id"] == rc.bot["id"]:
            raise BotError("Kendine mesaj gönderemezsin.")
        if not message.strip():
            raise BotError("Mesaj boş.")
        if rc.depth + 1 > self.cfg.max_depth:
            raise BotError(f"Devretme derinliği sınırı ({self.cfg.max_depth}) aşıldı; işi kendin tamamla.")
        root_id = self._ensure_root(rc)
        counted = await self._check(rc, root_id, target, message)
        tid = uuid.uuid4().hex
        thread = self.store.timeline(target)
        db = self.state.db
        db.execute("INSERT INTO bot_tasks (id, root_id, parent_id, from_bot, to_bot, kind, message, status, depth, counted, thread_id, created_at) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (tid, root_id, rc.root_id, rc.bot["id"], target["id"], "delegate", message[:8000],
                                                        "queued", rc.depth + 1, 1 if counted else 0, thread, time.time()))
        db.add_message(thread, {"role": "user", "content": message},
                       meta={"from_bot": rc.bot["id"], "from_name": rc.bot["name"], "from_color": rc.bot.get("color"), "task_id": tid})
        self.log("message", rc.bot["id"], message, {"to": target["id"], "to_name": target["name"], "wait": wait,
                                                    "target_thread": thread}, rc.thread_id, root_id)
        child = RunCtx(target, thread, root_id, rc.depth + 1, message)

        short = tid[:6]

        async def _run() -> str:
            db.execute("UPDATE bot_tasks SET status='running' WHERE id=?", (tid,))
            self.broadcast({"type": "task", "id": tid})
            try:
                res = await self.run_bot(target, thread, child)
                db.execute("UPDATE bot_tasks SET status='done', result=?, finished_at=? WHERE id=?", (res[:8000], time.time(), tid))
                self.broadcast({"type": "task", "id": tid})
                self.log("result", target["id"], res, {"to": rc.bot["id"], "to_name": rc.bot["name"]}, thread, root_id)
                return res
            except asyncio.CancelledError:
                db.execute("UPDATE bot_tasks SET status='cancelled', finished_at=? WHERE id=?", (time.time(), tid))
                raise
            except Exception as e:  # noqa: BLE001
                db.execute("UPDATE bot_tasks SET status='error', result=?, finished_at=? WHERE id=?", (str(e)[:500], time.time(), tid))
                self.log("error", target["id"], f"Hata: {e}", {}, thread, root_id)
                raise

        if wait:
            held = rc.slot is not None and rc.slot.held
            if held:
                rc.slot.release()  # let the target run while this bot waits (avoids a deadlock with concurrency 1)
            self._bump(rc.bot["id"], "queued", 0)
            try:
                h = self._spawn(_run()); self.handles[tid] = h
                db.execute("UPDATE bot_tasks SET status='waiting' WHERE id=? AND status='queued'", (tid,)) if False else None
                res = await asyncio.wait_for(asyncio.shield(h), timeout=self.cfg.wait_timeout_seconds)
            except asyncio.TimeoutError:
                raise BotError(f"{target['name']} {int(self.cfg.wait_timeout_seconds)} sn içinde cevap vermedi.")
            except BotError:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                raise BotError(f"{target['name']} çalışırken hata: {e}")
            finally:
                if held:
                    await rc.slot.acquire()
            return (f"Görev #{short} tamamlandı. {target['name']} sonucu aşağıda (bu gerçek araç sonucudur; yalnızca buna dayan):\n{res}\n\n"
                    "[Not: Kullanıcı bir dosya istediyse şimdi write_file aracını çağır; çağırmadan 'dosya oluşturuldu' deme.]")

        requester = rc.bot
        req_thread = self.store.timeline(requester)

        async def _bg():
            try:
                res = await _run()
                ok = True
            except asyncio.CancelledError:
                return
            except Exception as e:  # noqa: BLE001
                res, ok = f"Hata: {e}", False
            db.add_message(req_thread, {"role": "user", "content": f"{target['name']} görevi {'tamamladı' if ok else 'tamamlayamadı'} (görev #{short}):\n{res}"},
                           meta={"from_bot": target["id"], "from_name": target["name"], "from_color": target.get("color"),
                                 "from_icon": target.get("icon"), "task_id": tid, "report": True})
            self.log("report", target["id"], f"{requester['name']} botuna sonuç iletildi; {requester['name']} devam ediyor.", {"to": requester["id"]}, req_thread, root_id)
            self.broadcast({"type": "thread", "thread_id": req_thread, "bot_id": requester["id"]})
            # resume the requester automatically with the result in its timeline
            again = RunCtx(requester, req_thread, root_id, rc.depth, res)
            try:
                await self.run_bot(requester, req_thread, again)
            except Exception as e:  # noqa: BLE001
                self.log("error", requester["id"], f"Hata: {e}", {}, req_thread, root_id)
        self.handles[tid] = self._spawn(_bg())
        return (f"Görev #{short} {target['name']} botuna iletildi ve başlatıldı. Sonuç gelince bu konuşmaya eklenecek ve otomatik devam edeceksin. "
                "Şimdi başka araç çağırma ve sonuç uydurma; yalnızca görevi devrettiğini tek cümleyle söyle.")

    def _spawn(self, coro) -> asyncio.Task:
        t = asyncio.ensure_future(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)
        return t

    async def reply(self, rc: RunCtx, ref: str, message: str) -> str:
        target = self.store.find(ref)
        if not target or target["id"] == rc.bot["id"]:
            raise BotError(f"'{ref}' geçerli bir hedef bot değil.")
        root_id = self._ensure_root(rc)
        counted = await self._check(rc, root_id, target, message)
        thread = self.store.inbox_thread(target)
        tid = uuid.uuid4().hex
        self.state.db.execute("INSERT INTO bot_tasks (id, root_id, parent_id, from_bot, to_bot, kind, message, status, depth, counted, thread_id, created_at) "
                              "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (tid, root_id, rc.root_id, rc.bot["id"], target["id"], "reply", message[:8000], "done",
                                                                   rc.depth, 1 if counted else 0, thread, time.time()))
        self.state.db.add_message(thread, {"role": "user", "content": message},
                                  meta={"from_bot": rc.bot["id"], "from_name": rc.bot["name"], "from_color": rc.bot.get("color"), "task_id": tid, "report": True})
        self.log("reply", rc.bot["id"], message, {"to": target["id"], "to_name": target["name"], "target_thread": thread}, rc.thread_id, root_id)
        return f"Mesaj {target['name']} botuna bırakıldı."

    async def stop_all(self) -> dict:
        n = 0
        for ev in list(self.ui_runs.values()):
            ev.set()
            n += 1
        for rid, ev in list(self.resume.items()):
            if not ev.is_set():
                self.decisions[rid] = {"action": "stop"}
                ev.set()
                n += 1
        for t in list(self.tasks):
            if not t.done():
                t.cancel()
                n += 1
        self.state.db.execute("UPDATE bot_tasks SET status='cancelled', finished_at=? WHERE status IN ('queued','running','paused')", (time.time(),))
        self.stopped_at = time.time()
        self.log("stopped", None, f"Tümü durduruldu ({n} çalışma iptal edildi).", {"cancelled": n})
        return {"ok": True, "cancelled": n}


def persist_final(db, cid: str, ev: dict) -> None:
    new = ev.get("new_messages") or []
    for i, m in enumerate(new):
        last = i == len(new) - 1
        m = dict(m)
        fc = m.pop("_file_change", None)
        th = m.pop("_thinking", None)
        meta: dict[str, Any] = {}
        if fc:
            meta["file_change"] = fc
        if m["role"] == "assistant" and th:
            meta["thinking"] = th
        if last:
            meta["model"] = ev.get("model")
            if ev.get("metrics"):
                meta["metrics"] = ev["metrics"]
            if ev.get("context"):
                meta["context"] = ev["context"]
        db.add_message(cid, m, sources=ev.get("sources") if last else None, meta=meta or None)
