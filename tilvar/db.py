"""SQLite storage: API keys (hashed), conversations, messages, personal notes."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS api_keys (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, prefix TEXT NOT NULL, key_hash TEXT NOT NULL UNIQUE,
  allowed_tools TEXT NOT NULL, rate_limit INTEGER NOT NULL, created_at REAL NOT NULL,
  last_used_at REAL, revoked INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, model TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL, role TEXT NOT NULL,
  content TEXT, tool_calls TEXT, tool_call_id TEXT, name TEXT, sources TEXT, meta TEXT, created_at REAL NOT NULL,
  FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
CREATE TABLE IF NOT EXISTS recent_project_dirs (
  path TEXT PRIMARY KEY, used_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, created_at REAL NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        for col, typ in (("summary", "TEXT"), ("summary_upto", "INTEGER"), ("model", "TEXT"), ("think", "TEXT"),
                         ("num_ctx", "INTEGER"),
                         ("project_dir", "TEXT"), ("auto_commands", "INTEGER")):  # migrations: persisted auto-summary + per-conversation model/think/num_ctx
            try:
                self._conn.execute(f"ALTER TABLE conversations ADD COLUMN {col} {typ}")
            except sqlite3.OperationalError:
                pass
        self._conn.commit()

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def recent_project_dirs(self, limit: int = 8) -> list[dict]:
        return self.query("SELECT path, used_at FROM recent_project_dirs ORDER BY used_at DESC LIMIT ?", (limit,))

    def touch_project_dir(self, path: str) -> None:
        self.execute("INSERT INTO recent_project_dirs (path, used_at) VALUES (?, ?) "
                     "ON CONFLICT(path) DO UPDATE SET used_at=excluded.used_at", (path, time.time()))

    def forget_project_dir(self, path: str) -> None:
        self.execute("DELETE FROM recent_project_dirs WHERE path=?", (path,))

    def conversation_has_messages(self, cid: str) -> bool:
        return bool(self.query("SELECT 1 FROM messages WHERE conversation_id=? LIMIT 1", (cid,)))

    # ---- conversations ----
    def create_conversation(self, title: str, model: str | None) -> str:
        cid = uuid.uuid4().hex
        now = time.time()
        self.execute("INSERT INTO conversations (id, title, model, created_at, updated_at) VALUES (?,?,?,?,?)",
                     (cid, title, model, now, now))
        return cid

    def list_conversations(self) -> list[dict]:
        return self.query(
            "SELECT c.*, (SELECT substr(m.content, 1, 160) FROM messages m WHERE m.conversation_id = c.id"
            " AND m.role IN ('user','assistant') AND m.content IS NOT NULL AND m.content != ''"
            " ORDER BY m.id DESC LIMIT 1) AS preview FROM conversations c WHERE c.bot_id IS NULL ORDER BY c.updated_at DESC")

    def get_conversation(self, cid: str) -> dict | None:
        rows = self.query("SELECT * FROM conversations WHERE id=?", (cid,))
        return rows[0] if rows else None

    def set_summary(self, cid: str, summary: str, upto_message_id: int) -> None:
        """Persist the model-written summary of all messages up to (and including) upto_message_id."""
        self.execute("UPDATE conversations SET summary=?, summary_upto=? WHERE id=?", (summary, upto_message_id, cid))

    def update_conversation(self, cid: str, **fields) -> None:
        """Set per-conversation settings: model, think ("" = default), num_ctx (None = default)."""
        cols = [k for k in ("model", "think", "num_ctx", "project_dir", "auto_commands") if k in fields]
        if not cols:
            return
        self.execute("UPDATE conversations SET " + ", ".join(f"{c}=?" for c in cols) + " WHERE id=?",
                     tuple(fields[c] for c in cols) + (cid,))

    def rename_conversation(self, cid: str, title: str) -> None:
        self.execute("UPDATE conversations SET title=?, updated_at=? WHERE id=?", (title, time.time(), cid))

    def delete_conversation(self, cid: str) -> None:
        self.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        self.execute("DELETE FROM conversations WHERE id=?", (cid,))

    def add_message(self, cid: str, msg: dict, sources: list | None = None, meta: dict | None = None) -> None:
        self.execute(
            "INSERT INTO messages (conversation_id, role, content, tool_calls, tool_call_id, name, sources, meta, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (
                cid, msg["role"], msg.get("content"),
                json.dumps(msg["tool_calls"], ensure_ascii=False) if msg.get("tool_calls") else None,
                msg.get("tool_call_id"), msg.get("name"),
                json.dumps(sources, ensure_ascii=False) if sources else None,
                json.dumps(meta, ensure_ascii=False) if meta else None, time.time(),
            ),
        )
        self.execute("UPDATE conversations SET updated_at=? WHERE id=?", (time.time(), cid))

    def get_messages(self, cid: str) -> list[dict]:
        rows = self.query("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (cid,))
        for r in rows:
            r["tool_calls"] = json.loads(r["tool_calls"]) if r["tool_calls"] else None
            r["sources"] = json.loads(r["sources"]) if r["sources"] else None
            r["meta"] = json.loads(r["meta"]) if r["meta"] else None
        return rows
