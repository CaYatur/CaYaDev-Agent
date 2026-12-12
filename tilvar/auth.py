"""API keys, principals, per-key tool permissions and rate limiting."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import secrets
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field

from .db import Database

KEY_PREFIX = "tlv_"


@dataclass
class Principal:
    """Who is calling. kind=local -> the local chat UI; kind=api_key -> an external service."""

    kind: str  # "local" | "api_key"
    name: str
    key_id: str | None = None
    allowed_tools: list[str] = field(default_factory=list)  # "*" = all non-sensitive tools
    rate_limit: int = 60

    @property
    def is_local(self) -> bool:
        return self.kind == "local"


LOCAL_PRINCIPAL = Principal(kind="local", name="yerel-arayuz", allowed_tools=["*"], rate_limit=0)


def can_use_tool(principal: Principal, tool_name: str, sensitive: bool, allow_sensitive_for_keys: bool = False) -> bool:
    """Central permission rule (unit tested).

    - local UI: every enabled tool, sensitive ones included.
    - API key: tool must be granted ("*" grants all NON-sensitive tools, or the exact name).
      Sensitive tools additionally need the exact name AND security.allow_sensitive_tools_for_api_keys.
    """
    if principal.is_local:
        return True
    granted_exact = tool_name in principal.allowed_tools
    granted_star = "*" in principal.allowed_tools
    if sensitive:
        return allow_sensitive_for_keys and granted_exact
    return granted_exact or granted_star


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class ApiKeyStore:
    def __init__(self, db: Database):
        self.db = db

    def create(self, name: str, allowed_tools: list[str], rate_limit: int) -> tuple[dict, str]:
        key = KEY_PREFIX + secrets.token_urlsafe(32)
        kid = uuid.uuid4().hex[:12]
        prefix = key[:10]
        self.db.execute(
            "INSERT INTO api_keys (id, name, prefix, key_hash, allowed_tools, rate_limit, created_at) VALUES (?,?,?,?,?,?,?)",
            (kid, name, prefix, hash_key(key), json.dumps(allowed_tools), int(rate_limit), time.time()),
        )
        return self.get(kid), key  # full key is returned only here, once

    def get(self, kid: str) -> dict | None:
        rows = self.db.query("SELECT * FROM api_keys WHERE id=?", (kid,))
        return self._public(rows[0]) if rows else None

    def list(self) -> list[dict]:
        return [self._public(r) for r in self.db.query("SELECT * FROM api_keys WHERE revoked=0 ORDER BY created_at DESC")]

    def update(self, kid: str, allowed_tools: list[str] | None = None, rate_limit: int | None = None, name: str | None = None) -> None:
        if allowed_tools is not None:
            self.db.execute("UPDATE api_keys SET allowed_tools=? WHERE id=?", (json.dumps(allowed_tools), kid))
        if rate_limit is not None:
            self.db.execute("UPDATE api_keys SET rate_limit=? WHERE id=?", (int(rate_limit), kid))
        if name is not None:
            self.db.execute("UPDATE api_keys SET name=? WHERE id=?", (name, kid))

    def delete(self, kid: str) -> bool:
        return self.db.execute("DELETE FROM api_keys WHERE id=?", (kid,)).rowcount > 0

    def verify(self, key: str) -> Principal | None:
        if not key or not key.startswith(KEY_PREFIX):
            return None
        rows = self.db.query("SELECT * FROM api_keys WHERE key_hash=? AND revoked=0", (hash_key(key),))
        if not rows:
            return None
        r = rows[0]
        # constant-time compare of the stored hash (defence in depth)
        if not secrets.compare_digest(r["key_hash"], hash_key(key)):
            return None
        self.db.execute("UPDATE api_keys SET last_used_at=? WHERE id=?", (time.time(), r["id"]))
        return Principal(kind="api_key", name=r["name"], key_id=r["id"],
                         allowed_tools=json.loads(r["allowed_tools"]), rate_limit=r["rate_limit"])

    @staticmethod
    def _public(r: dict) -> dict:
        return {"id": r["id"], "name": r["name"], "prefix": r["prefix"] + "…",
                "allowed_tools": json.loads(r["allowed_tools"]), "rate_limit": r["rate_limit"],
                "created_at": r["created_at"], "last_used_at": r["last_used_at"]}


class RateLimiter:
    """Sliding-window limiter: at most N requests per 60 s per key."""

    def __init__(self, window_seconds: float = 60.0, clock=time.monotonic):
        self.window = window_seconds
        self.clock = clock
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int) -> tuple[bool, float]:
        """Returns (allowed, retry_after_seconds)."""
        if limit <= 0:
            return True, 0.0
        now = self.clock()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= limit:
                return False, max(0.0, self.window - (now - q[0]))
            q.append(now)
            return True, 0.0


def is_local_address(host: str | None, networks: list[str]) -> bool:
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    for n in networks:
        try:
            if ip in ipaddress.ip_network(n, strict=False):
                return True
        except ValueError:
            continue
    return False
