import asyncio
import os
import sys

from tilvar.agent import AgentRequest
from tilvar.commands import HUB, clean_env, dangerous_reason, execute, head_tail
from tilvar.project_fs import Sandbox
from tilvar.tools.base import ToolContext
from tilvar.tools.project_files import FILE_TOOL_NAMES
from tilvar.tools.run_command import RunCommand

from .test_agent import call, collect, make_agent


def mk(tmp_path, **svc):
    proj = tmp_path.parent / (tmp_path.name + "_rc")
    proj.mkdir(exist_ok=True)
    agent, be = make_agent(tmp_path, [])
    q = asyncio.Queue()
    services = {"emit": q.put_nowait, "run_cid": "c1", "call_id": "k1", **svc}
    return proj, RunCommand(Sandbox(proj)), ToolContext(principal=None, config=agent.config, services=services), q, agent, be


def py(code):
    return f'"{sys.executable}" -c "{code}"' if os.name != "nt" else f'& "{sys.executable}" -c "{code}"'


async def test_offered_only_with_project(tmp_path):
    assert "run_command" in FILE_TOOL_NAMES
    agent, be = make_agent(tmp_path, [{"content": "ok"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "CaYaDev projesi hakkında bilgi ver"}]))
    assert "run_command" not in [t["function"]["name"] for t in be.requests[0].get("tools") or []]


async def test_approval_flow_approve_and_deny(tmp_path):
    proj, tool, ctx, q, _, _ = mk(tmp_path)
    (proj / "hello.py").write_text("import os\nprint('merhaba', os.path.basename(os.getcwd()))\n", encoding="utf-8")
    t = asyncio.create_task(tool.run({"command": f'"{sys.executable}" hello.py'}, ctx))
    ev = await asyncio.wait_for(q.get(), 5)
    assert ev["type"] == "approval_request" and "hello.py" in ev["command"]
    assert HUB.list("c1") and not t.done()
    assert HUB.resolve(ev["approval_id"], True)
    r = await asyncio.wait_for(t, 30)
    assert not r.is_error and "merhaba" in r.content and "Çıkış kodu: 0" in r.content and proj.name in r.content
    kinds = []
    while not q.empty():
        kinds.append(q.get_nowait()["type"])
    assert "approval_done" in kinds and "command_output" in kinds and "command_end" in kinds
    t = asyncio.create_task(tool.run({"command": "echo x"}, ctx))
    ev = await asyncio.wait_for(q.get(), 5)
    HUB.resolve(ev["approval_id"], False)
    r = await asyncio.wait_for(t, 5)
    assert r.is_error and "Kullanıcı reddetti" in r.content


async def test_auto_mode_but_dangerous_still_asks(tmp_path):
    proj, tool, ctx, q, _, _ = mk(tmp_path, auto_commands=True)
    r = await asyncio.wait_for(tool.run({"command": "echo otomatik"}, ctx), 30)
    assert not r.is_error and "otomatik" in r.content
    assert dangerous_reason("shutdown /s") and dangerous_reason("Remove-Item C:\\ -Recurse") and dangerous_reason("reg delete HKLM\\x")
    while not q.empty():
        q.get_nowait()
    t = asyncio.create_task(tool.run({"command": "echo shutdown now"}, ctx))
    ev = await asyncio.wait_for(q.get(), 5)
    assert ev["type"] == "approval_request" and ev["reason"]
    HUB.resolve(ev["approval_id"], False)
    assert "reddetti" in (await t).content


async def test_timeout_kills_process_tree(tmp_path):
    proj, tool, ctx, q, agent, _ = mk(tmp_path, auto_commands=True)
    agent.config.agent.command_timeout_seconds = 2
    (proj / "slow.py").write_text("import time\ntime.sleep(60)\nprint('bitti')\n", encoding="utf-8")
    t0 = asyncio.get_running_loop().time()
    r = await asyncio.wait_for(tool.run({"command": f'"{sys.executable}" slow.py'}, ctx), 30)
    assert asyncio.get_running_loop().time() - t0 < 20
    assert r.is_error and "Zaman aşımı" in r.content and "bitti" not in r.content


async def test_cwd_locked_and_env_stripped(tmp_path, monkeypatch):
    proj, tool, ctx, q, _, _ = mk(tmp_path, auto_commands=True)
    monkeypatch.setenv("MY_API_KEY", "gizli123")
    (proj / "cwd.py").write_text("import os\nprint(os.getcwd())\nprint('KEY' if 'MY_API_KEY' in os.environ else 'NOKEY')\n", encoding="utf-8")
    r = await tool.run({"command": f'"{sys.executable}" cwd.py'}, ctx)
    assert str(proj.resolve()).lower() in r.content.lower() or proj.name in r.content
    assert "NOKEY" in r.content
    assert "MY_API_KEY" not in clean_env([])


def test_head_tail():
    s = "a" * 50000
    out = head_tail(s, 20000)
    assert len(out) < 20200 and "kısaltıldı" in out


async def test_downloaded_executable_always_asks_even_in_auto(tmp_path):
    from tilvar.tools.download_file import record_download
    proj, tool, ctx, q, _, _ = mk(tmp_path, auto_commands=True)
    (proj / "kurulum.exe").write_bytes(b"MZ")
    (proj / "arac.py").write_text("print('ok')\n", encoding="utf-8")
    record_download(ctx.config, proj / "kurulum.exe")
    record_download(ctx.config, proj / "arac.py")
    for cmd in ("./kurulum.exe /S", f'"{sys.executable}" arac.py'):
        t = asyncio.create_task(tool.run({"command": cmd}, ctx))
        ev = await asyncio.wait_for(q.get(), 5)
        assert ev["type"] == "approval_request" and "indirilen" in (ev.get("reason") or ""), (cmd, ev)
        HUB.resolve(ev["approval_id"], False)
        r = await asyncio.wait_for(t, 5)
        assert r.is_error and "Kullanıcı reddetti" in r.content
        while not q.empty():
            q.get_nowait()
    # unrelated harmless command in auto mode still runs without asking
    r = await asyncio.wait_for(tool.run({"command": "echo serbest"}, ctx), 30)
    left = []
    while not q.empty():
        left.append(q.get_nowait()["type"])
    assert not r.is_error and "approval_request" not in left


async def test_cwd_is_project_folder_and_cwd_arg_cannot_escape(tmp_path):
    import pathlib
    proj, tool, ctx, q, _, _ = mk(tmp_path, auto_commands=True)
    (proj / "alt").mkdir(exist_ok=True)
    pwd = "pwd" if os.name != "nt" else "(Get-Location).Path"
    r = await asyncio.wait_for(tool.run({"command": pwd}, ctx), 30)
    assert not r.is_error, r.content
    assert str(pathlib.Path(proj).resolve()) in r.content and f"Klasör: {pathlib.Path(proj).resolve()}" in r.content, r.content
    r = await asyncio.wait_for(tool.run({"command": pwd, "cwd": "alt"}, ctx), 30)
    assert not r.is_error and str((pathlib.Path(proj) / "alt").resolve()) in r.content.splitlines()[-1], r.content
    for bad in ("..", "../..", "/etc", "C:\\Windows"):
        r = await tool.run({"command": pwd, "cwd": bad}, ctx)
        assert r.is_error and "proje klasörünün içinde" in r.content, (bad, r.content)
    # relative file path resolves inside the project folder
    (proj / "nerede.txt").write_text("buradayim", encoding="utf-8")
    r = await asyncio.wait_for(tool.run({"command": "cat nerede.txt" if os.name != "nt" else "Get-Content nerede.txt"}, ctx), 30)
    assert "buradayim" in r.content
