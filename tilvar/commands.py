"""run_command support: approval registry, destructive-pattern denylist, process execution with live output."""
from __future__ import annotations

import asyncio
import os
import re
import signal
import subprocess
import sys
import time
import uuid
from typing import Any, Callable

IS_WIN = os.name == "nt"

DANGEROUS = [
    (r"\bformat(\.com)?\b\s+[a-z]:", "disk biçimlendirme"),
    (r"\bformat-volume\b", "disk biçimlendirme"),
    (r"\b(shutdown|restart-computer|stop-computer)\b", "sistemi kapatma/yeniden başlatma"),
    (r"\breg(\.exe)?\s+(delete|add|import)\b", "kayıt defteri değişikliği"),
    (r"\b(rd|rmdir)\s+/s\b.*\b[a-z]:\\?(\s|$|\")", "sürücü kökünde klasör silme"),
    (r"\bdiskpart\b|\bbcdedit\b|\bvssadmin\b|\bcipher\s+/w", "disk/sistem aracı"),
    (r"\b(del|erase)\s+/[sq]", "toplu silme"),
    (r"\bremove-item\b.*-recurse", "özyinelemeli silme"),
    (r"\brm\s+(-[a-z]*r[a-z]*f?|-[a-z]*f[a-z]*r)\b", "özyinelemeli silme"),
    (r"\b(takeown|icacls|cacls)\b", "izin değişikliği"),
    (r"\b(set-executionpolicy|invoke-expression|iex)\b", "betik ilkesi / dinamik çalıştırma"),
    (r"\b(start-process)\b.*-verb\s+runas|\brunas\b", "yönetici olarak çalıştırma"),
    (r"\bnet\s+(user|localgroup)\b", "kullanıcı hesabı değişikliği"),
    (r"\bgit\s+(push\s+.*--force|reset\s+--hard|clean\s+-[a-z]*f)", "geri alınamaz git işlemi"),
    (r":\(\)\s*\{\s*:\|:&\s*\};:", "fork bomb"),
    (r"\bmkfs|\bdd\s+if=", "disk yazma"),
]


def dangerous_reason(cmd: str) -> str | None:
    low = cmd.lower()
    for pat, why in DANGEROUS:
        if re.search(pat, low):
            return why
    return None


class ApprovalHub:
    def __init__(self):
        self.pending: dict[str, dict[str, Any]] = {}

    def create(self, cid: str, call_id: str, command: str, reason: str | None) -> tuple[str, asyncio.Future]:
        aid = uuid.uuid4().hex[:16]
        fut = asyncio.get_running_loop().create_future()
        self.pending[aid] = {"approval_id": aid, "conversation_id": cid, "call_id": call_id, "command": command,
                             "reason": reason, "created": time.time(), "future": fut}
        return aid, fut

    def resolve(self, aid: str, approve: bool) -> bool:
        p = self.pending.get(aid)
        if not p or p["future"].done():
            return False
        p["future"].set_result(bool(approve))
        return True

    def drop(self, aid: str) -> None:
        self.pending.pop(aid, None)

    def list(self, cid: str | None = None) -> list[dict]:
        return [{k: v for k, v in p.items() if k != "future"} for p in self.pending.values()
                if cid is None or p["conversation_id"] == cid]


HUB = ApprovalHub()

_SECRET_NAME = re.compile(r"(key|token|secret|password|passwd|credential|auth)", re.I)


def clean_env(secrets: list[str]) -> dict[str, str]:
    env = {}
    for k, v in os.environ.items():
        if _SECRET_NAME.search(k):
            continue
        if any(s and s in v for s in secrets):
            continue
        env[k] = v
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env.setdefault("NO_COLOR", "1")
    return env


def build_argv(command: str, shell_kind: str = "auto") -> list[str]:
    c = command.strip()
    if IS_WIN:
        if shell_kind == "cmd" or (shell_kind == "auto" and re.match(r"^(cmd(\.exe)?\s+/c\b|[\w./\\-]+\.(bat|cmd)\b)", c, re.I)):
            if re.match(r"^cmd(\.exe)?\s+/c\b", c, re.I):
                c = re.sub(r"^cmd(\.exe)?\s+/c\s*", "", c, flags=re.I)
            return ["cmd.exe", "/d", "/c", c]
        if re.match(r"^(powershell|pwsh)(\.exe)?\b", c, re.I):
            return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                    re.sub(r"^(powershell|pwsh)(\.exe)?\s+(-NoProfile\s+)?(-Command\s+)?", "", c, flags=re.I)]
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $OutputEncoding=[Text.Encoding]::UTF8; " + ("& " + c if c[:1] in ('"', "'") else c)]
    return ["/bin/bash", "-c", c]


def kill_tree(proc: asyncio.subprocess.Process) -> None:
    if proc.returncode is not None:
        return
    try:
        if IS_WIN:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=10)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


def head_tail(text: str, cap: int) -> str:
    if len(text) <= cap:
        return text
    h = cap * 2 // 3
    t = cap - h
    return text[:h] + f"\n… ({len(text) - cap} karakter kısaltıldı) …\n" + text[-t:]


async def execute(command: str, cwd: str, timeout: float, env: dict[str, str], shell_kind: str,
                  on_output: Callable[[str, str], Any] | None = None) -> dict:
    """Run command in cwd. Returns {exit_code, output, timed_out, cancelled, seconds}."""
    kwargs: dict[str, Any] = {}
    if IS_WIN:
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        kwargs["start_new_session"] = True
    t0 = time.monotonic()
    proc = await asyncio.create_subprocess_exec(*build_argv(command, shell_kind), cwd=cwd, env=env,
                                                stdin=asyncio.subprocess.DEVNULL,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, **kwargs)
    parts: list[str] = []
    total = 0

    async def pump(stream, name):
        nonlocal total
        while True:
            chunk = await stream.read(1024)
            if not chunk:
                return
            txt = chunk.decode("utf-8", errors="replace")
            if total < 2_000_000:
                parts.append(txt if name == "stdout" else txt)
                total += len(txt)
            if on_output:
                on_output(name, txt)

    pumps = [asyncio.create_task(pump(proc.stdout, "stdout")), asyncio.create_task(pump(proc.stderr, "stderr"))]
    timed_out = cancelled = False
    try:
        await asyncio.wait_for(proc.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        timed_out = True
        kill_tree(proc)
        await proc.wait()
    except asyncio.CancelledError:
        cancelled = True
        kill_tree(proc)
        await proc.wait()
        for p in pumps:
            p.cancel()
        raise
    try:
        await asyncio.wait_for(asyncio.gather(*pumps), timeout=3)
    except Exception:  # noqa: BLE001
        for p in pumps:
            p.cancel()
    return {"exit_code": proc.returncode, "output": "".join(parts), "timed_out": timed_out, "cancelled": cancelled,
            "seconds": time.monotonic() - t0}
