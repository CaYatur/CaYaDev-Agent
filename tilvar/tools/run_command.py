"""run_command: run a shell command inside the chat's project folder, with per-command approval by default.
Project tool: attached only when a project folder is selected."""
from __future__ import annotations

import asyncio
from typing import Any

from .base import Tool, ToolContext, ToolResult
from ..commands import HUB, clean_env, dangerous_reason, execute, head_tail

MODEL_CAP = 20_000


class RunCommand(Tool):
    name = "run_command"
    source = "project"
    sensitive = True
    timeout = 7 * 24 * 3600  # approval wait + command timeout are handled inside
    description = ("Proje klasöründe bir kabuk komutu çalıştırır (Windows: PowerShell; .bat/.cmd için cmd). Çalışma klasörü "
                   "proje klasörüdür. Örn. 'python dosya.py', 'python -m pytest', 'pip list', 'git status'. Varsayılan olarak "
                   "kullanıcı her komutu onaylar; reddedilirse çalıştırılmaz. Çıktı ve çıkış kodu döner.")
    parameters = {"type": "object", "properties": {
        "command": {"type": "string", "description": "Çalıştırılacak komut"},
        "shell": {"type": "string", "description": "auto | powershell | cmd", "enum": ["auto", "powershell", "cmd"]},
        "cwd": {"type": "string", "description": "İsteğe bağlı alt klasör (proje klasörüne göre göreli). Proje klasörünün dışına çıkamaz."}},
        "required": ["command"]}

    def __init__(self, sb, cid: str = "", backup_root: Any = None):
        self.sb = sb
        self.cid = cid
        self.backup_root = backup_root

    def is_mutating(self, args):
        return True

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        command = str(args.get("command") or "").strip()
        if not command:
            return ToolResult("Hata: 'command' boş.", is_error=True)
        workdir = self.sb.root
        sub = str(args.get("cwd") or "").strip()
        if sub and sub not in (".", "./"):
            try:
                workdir = self.sb.resolve(sub, allow_root=True)
                self.sb.check_allowed(workdir, write=False)
                workdir.relative_to(self.sb.root)
            except Exception as e:  # noqa: BLE001
                return ToolResult(f"Hata: çalışma klasörü proje klasörünün içinde olmalı ({e}).", is_error=True)
            if not workdir.is_dir():
                return ToolResult(f"Hata: çalışma klasörü yok: {sub}", is_error=True)
        emit = ctx.services.get("emit")
        cid = ctx.services.get("run_cid") or self.cid
        call_id = ctx.services.get("call_id") or ""
        auto = bool(ctx.services.get("auto_commands"))
        reason = dangerous_reason(command)
        approved_by = "auto"
        try:
            from .download_file import downloaded_exec_in_command
            dl = downloaded_exec_in_command(ctx.config, command, str(self.sb.root))
        except Exception:  # noqa: BLE001
            dl = None
        if dl and not reason:
            reason = f"indirilen çalıştırılabilir dosya/betik: {dl}"
        if (not auto or reason) and ctx.services.get("approvals_enabled", True):
            aid, fut = HUB.create(cid, call_id, command, reason)
            if emit:
                emit({"type": "approval_request", "approval_id": aid, "id": call_id, "command": command,
                      "reason": reason, "conversation_id": cid})
            try:
                ok = await fut
            except asyncio.CancelledError:
                if emit:
                    emit({"type": "approval_done", "approval_id": aid, "id": call_id, "approved": False, "cancelled": True})
                raise
            finally:
                HUB.drop(aid)
            if emit:
                emit({"type": "approval_done", "approval_id": aid, "id": call_id, "approved": bool(ok)})
            if not ok:
                return ToolResult("Kullanıcı reddetti: komut çalıştırılmadı.", is_error=True)
            approved_by = "user"
        timeout = float(getattr(ctx.config.agent, "command_timeout_seconds", 120.0) or 120.0)
        try:
            secrets = list(ctx.config.secret_values())
        except Exception:  # noqa: BLE001
            secrets = []
        env = clean_env(secrets)

        def on_output(name, txt):
            if emit:
                emit({"type": "command_output", "id": call_id, "stream": name, "text": txt[:4000]})

        if emit:
            emit({"type": "command_start", "id": call_id, "command": command, "cwd": str(workdir)})
        res = await execute(command, str(workdir), timeout, env, str(args.get("shell") or "auto"), on_output)
        out = head_tail(res["output"].replace("\r\n", "\n"), MODEL_CAP)
        status = (f"Zaman aşımı ({int(timeout)} sn): süreç ağacı sonlandırıldı. " if res["timed_out"] else "")
        text = f"Klasör: {workdir}\n{status}Çıkış kodu: {res['exit_code']} ({res['seconds']:.1f} sn)\n" + (out if out.strip() else "(çıktı yok)")
        if emit:
            emit({"type": "command_end", "id": call_id, "exit_code": res["exit_code"], "timed_out": res["timed_out"]})
        r = ToolResult(text, is_error=bool(res["timed_out"] or (res["exit_code"] not in (0, None))))
        r.command_info = {"command": command, "exit_code": res["exit_code"], "timed_out": res["timed_out"],
                          "approved_by": approved_by, "cwd": str(workdir)}  # type: ignore[attr-defined]
        return r
