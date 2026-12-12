"""Front-end smoke tests: load each UI view in a headless browser and fail on any console
error / page exception, and fail if the page stops responding (main-thread freeze)."""
import json
import socket
import threading
import time
import urllib.request

import pytest

uvicorn = pytest.importorskip("uvicorn")
async_api = pytest.importorskip("playwright.async_api")

from tilvar.app import create_app
from tilvar.config import ConfigStore
from tilvar.db import Database

from .conftest import make_config

UI = {"X-Tilvar-UI": "1", "Content-Type": "application/json"}


class LiveServer:
    def __init__(self, app):
        s = socket.socket(); s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]; s.close()
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error", lifespan="on"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            time.sleep(0.05)
        return f"http://127.0.0.1:{self.port}"

    def __exit__(self, *a):
        self.server.should_exit = True
        self.thread.join(5)


def _post(base, path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers=UI, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=10).read())


async def _alive(page, js="1+1", timeout=5.0):
    """Evaluate with a timeout; a frozen main thread never answers."""
    import asyncio
    try:
        return True, await asyncio.wait_for(page.evaluate(js), timeout)
    except asyncio.TimeoutError:
        return False, None


def test_frontend_views_load_without_console_errors_or_freezes(tmp_path):
    import os
    import subprocess
    import sys
    if os.environ.get("TILVAR_SMOKE_CHILD") == "1":
        import asyncio
        asyncio.run(_smoke(tmp_path))
        return
    env = dict(os.environ, TILVAR_SMOKE_CHILD="1")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", __file__, "--basetemp", str(tmp_path / "bt")],
                           env=env, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired as e:
        pytest.fail("front-end smoke test did not finish in 300 s (page frozen?)\n" + str(e.stdout or "")[-2000:])
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


async def _smoke(tmp_path):
    proj = tmp_path / "proje"; proj.mkdir()
    (proj / "a.txt").write_text("x", encoding="utf-8")
    cfg = make_config(tmp_path / "data")
    (tmp_path / "data").mkdir(exist_ok=True)
    app = create_app(ConfigStore(path=tmp_path / "config.yaml", config=cfg),
                    db=Database(tmp_path / "data" / "t.db"), start_mcp=False, configure_logging=False)
    problems = []
    with LiveServer(app) as base:
      async with async_api.async_playwright() as p:
          for name in ("SmokeBotA", "SmokeBotB"):
              _post(base, "/ui/api/bots", {"name": name, "model": "tilvar-mock"})
          try:
              browser = await p.chromium.launch()
          except Exception as e:
              pytest.skip(f"chromium unavailable: {e}")
          page = await browser.new_page(viewport={"width": 1366, "height": 860})
          page.set_default_timeout(8000)
          page.on("console", lambda m: problems.append(f"console.error: {m.text}") if m.type == "error" else None)
          page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
          page.on("requestfailed", lambda r: None)
          await page.goto(base + "/")
          await page.wait_for_timeout(2500)

          async def check(step, js="1+1"):
              ok, val = await _alive(page, js)
              if not ok:
                  problems.append(f"FREEZE after {step}")
                  return None
              return val

          await check("load")
          # chats
          try:
            await page.evaluate("newChat()")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(800)
          await check("new chat")
          # folder select flow
          try:
            await page.evaluate("openProjectModal()")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1000)
          await check("open folder modal")
          try:
            await page.evaluate("projBrowse(" + json.dumps(str(proj)) + ")")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1200)
          try:
            await page.evaluate("document.querySelector('#projOk').click()")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(2500)
          st = await check("choose folder",
                         "({hidden: document.querySelector('#projModal').classList.contains('hidden'),"
                         " pill: (document.querySelector('#projRow')||{}).innerText || ''})")
          if st is not None:
              assert st["hidden"], "folder modal did not close after choosing a folder"
              assert "proje" in st["pill"], st
          # per-chat command select popover
          try:
            await page.evaluate("var b = document.querySelector('#autoCmdSel'); if (b && b._csBtn) b._csBtn.click();")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(500)
          await check("open command select")
          try:
            await page.keyboard.press("Escape")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          # settings (contains selects)
          try:
            await page.evaluate("var s = document.querySelector('#settings'); if (s) s.classList.remove('hidden');")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(800)
          await check("settings")
          try:
            await page.evaluate("var s = document.querySelector('#settings'); if (s) s.classList.add('hidden');")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          # bots + activity
          try:
            await page.evaluate("setMode('bots')")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1500)
          await check("bots mode")
          try:
            await page.evaluate("var it = document.querySelector('.bot-item'); if (it) it.click();")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1200)
          await check("select bot")
          try:
            await page.evaluate("showActivity(true)")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1500)
          txt = await check("open activity", "(document.querySelector('#activityView')||{}).innerText || ''")
          if txt is not None:
              assert "Etkinlik" in txt, txt
              assert "SmokeBotA" in txt or "SmokeBot" in txt, txt
          try:
            await page.evaluate("var f = document.querySelector('#acFilter'); if (f && f._csBtn) f._csBtn.click();")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(500)
          n = await check("open activity filter", "document.querySelectorAll('.csel-pop .csel-opt').length")
          if n is not None:
              assert n >= 3, n
          try:
            await page.keyboard.press("Escape")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          # filter change via popover
          try:
            await page.evaluate("var f = document.querySelector('#acFilter'); if (f) { f.selectedIndex = 1; f.dispatchEvent(new Event('change', {bubbles: true})); }")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1200)
          await check("change activity filter")
          try:
            await page.evaluate("showActivity(false); setMode('chat');")
          except Exception as e:
            problems.append("UI call failed/froze -> " + type(e).__name__)
          await page.wait_for_timeout(1000)
          await check("back to chat")
          procs = list(getattr(browser, "_impl_obj", None) and [] or [])
          try:
            await asyncio.wait_for(browser.close(), 10)
          except Exception:
            pass  # a frozen page can keep the close handshake pending; views were already checked
    assert not problems, "\n".join(problems)


def test_multistep_step_texts_stay_visible_live_and_after_reload(tmp_path):
    import os
    import subprocess
    import sys
    if os.environ.get("TILVAR_SMOKE_CHILD2") == "1":
        import asyncio
        asyncio.run(_smoke_steps(tmp_path))
        return
    env = dict(os.environ, TILVAR_SMOKE_CHILD2="1")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", f"{__file__}::test_multistep_step_texts_stay_visible_live_and_after_reload",
                           "--basetemp", str(tmp_path / "bt")], env=env, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        pytest.fail("multi-step smoke test did not finish in 300 s")
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


async def _smoke_steps(tmp_path):
    from tilvar.backends.mock import ScriptedBackend
    (tmp_path / "data").mkdir(exist_ok=True)
    cfg = make_config(tmp_path / "data")
    app = create_app(ConfigStore(path=tmp_path / "config.yaml", config=cfg),
                    db=Database(tmp_path / "data" / "t.db"), start_mcp=False, configure_logging=False)

    def tc(name, args, cid):
        return [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]
    be = ScriptedBackend([
        {"content": "ILK ADIM metni: modes-visualizer.jpg buldum.", "tool_calls": tc("datetime", {}, "c1"), "gap": 0.05},
        {"content": "IKINCI ADIM metni: şimdi siteyi inceliyorum.", "tool_calls": tc("calculator", {"expression": "1+1"}, "c2"), "gap": 0.05},
        {"content": "SON METIN: tamamlandı.", "gap": 0.05},
    ])
    app.state.tilvar.models.set_backend("mock", be)
    problems = []
    with LiveServer(app) as base:
      async with async_api.async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1366, "height": 860})
        page.set_default_timeout(10000)
        page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        await page.goto(base + "/")
        await page.wait_for_timeout(2000)
        await page.fill("#input", "görselleri incele")
        await page.press("#input", "Enter")
        seen_mid = False
        for _ in range(60):
            await page.wait_for_timeout(250)
            txt = await page.evaluate("(document.querySelector('#messages')||{}).innerText || ''")
            if "ILK ADIM" in txt and "IKINCI ADIM" not in txt and "SON METIN" not in txt:
                seen_mid = True
            if "SON METIN" in txt and not await page.evaluate("state.busy"):
                break
        live = await page.evaluate("Array.from(document.querySelectorAll('#messages .msg.assistant .stack > *')).map(n => n.className.split(' ')[0] + ':' + (n.classList.contains('tools') ? Array.from(n.querySelectorAll('.t-name')).map(x=>x.textContent).join(',') : n.innerText.trim())).filter(s => !/:$/.test(s))")
        live_txt = await page.evaluate("document.querySelector('#messages').innerText")
        for t in ("ILK ADIM", "IKINCI ADIM", "SON METIN"):
            if t not in live_txt:
                problems.append("live: missing " + t)
        order = [live_txt.find(t) for t in ("ILK ADIM", "IKINCI ADIM", "SON METIN")]
        if order != sorted(order):
            problems.append(f"live order wrong {order}")
        if not seen_mid:
            problems.append("live: first step text was not visible while the tool ran")
        # copy
        copied = await page.evaluate("answerText(document.querySelector('#messages .msg.assistant'))")
        if not all(t in copied for t in ("ILK ADIM", "IKINCI ADIM", "SON METIN")):
            problems.append("copy text incomplete: " + copied)
        await page.wait_for_timeout(1500)
        await page.reload()
        await page.wait_for_timeout(2000)
        await page.evaluate("openConversation(state.conv || (state.convs && state.convs[0] && state.convs[0].id))")
        await page.wait_for_timeout(2000)
        rl = await page.evaluate("document.querySelector('#messages').innerText")
        for t in ("ILK ADIM", "IKINCI ADIM", "SON METIN"):
            if t not in rl:
                problems.append("reload: missing " + t)
        order = [rl.find(t) for t in ("ILK ADIM", "IKINCI ADIM", "SON METIN")]
        if order != sorted(order):
            problems.append(f"reload order wrong {order}")
        tl = await page.evaluate("Array.from(document.querySelectorAll('#messages .msg.assistant .stack > *')).map(n => n.className.split(' ')[0] + ':' + (n.classList.contains('tools') ? Array.from(n.querySelectorAll('.t-name')).map(x=>x.textContent).join(',') : n.innerText.trim())).filter(s => !/:$/.test(s))")
        print("LIVE", live)
        print("RELOAD", tl)
        names = [x for x in tl if x.startswith("tools")]
        idx_first = next((i for i, x in enumerate(tl) if "ILK ADIM" in x), -1)
        idx_tool = next((i for i, x in enumerate(tl) if x.startswith("tools") and "datetime" in x), -1)
        idx_second = next((i for i, x in enumerate(tl) if "IKINCI ADIM" in x), -1)
        if not (0 <= idx_first < idx_tool < idx_second):
            problems.append(f"reload interleave wrong: {tl}")
        try:
            await asyncio.wait_for(browser.close(), 10)
        except Exception:
            pass
    assert not problems, "\n".join(problems)


def test_stop_keeps_step_texts_live_and_after_reload(tmp_path):
    import os
    import subprocess
    import sys
    if os.environ.get("TILVAR_SMOKE_CHILD3") == "1":
        import asyncio
        asyncio.run(_smoke_stop(tmp_path))
        return
    env = dict(os.environ, TILVAR_SMOKE_CHILD3="1")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", f"{__file__}::test_stop_keeps_step_texts_live_and_after_reload",
                           "--basetemp", str(tmp_path / "bt")], env=env, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        pytest.fail("stop smoke test did not finish in 300 s")
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


async def _smoke_stop(tmp_path):
    from tilvar.backends.mock import ScriptedBackend
    (tmp_path / "data").mkdir(exist_ok=True)
    cfg = make_config(tmp_path / "data")
    app = create_app(ConfigStore(path=tmp_path / "config.yaml", config=cfg),
                    db=Database(tmp_path / "data" / "t.db"), start_mcp=False, configure_logging=False)

    def tc(name, args, cid):
        return [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]
    be = ScriptedBackend([
        {"content": "ILK ADIM metni.", "tool_calls": tc("datetime", {}, "c1")},
        {"chunks": ["IKINCI "] * 600, "gap": 0.05},
    ])
    app.state.tilvar.models.set_backend("mock", be)
    problems = []
    tl_js = "Array.from(document.querySelectorAll('#messages .msg.assistant .stack > *')).map(n => n.className.split(' ')[0] + ':' + (n.classList.contains('tools') ? Array.from(n.querySelectorAll('.t-name')).map(x=>x.textContent).join(',') : n.innerText.trim())).filter(s => !/:$/.test(s))"
    with LiveServer(app) as base:
      async with async_api.async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1366, "height": 860})
        page.set_default_timeout(10000)
        page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        await page.goto(base + "/")
        await page.wait_for_timeout(2000)
        await page.fill("#input", "uzun iş")
        await page.press("#input", "Enter")
        for _ in range(60):
            await page.wait_for_timeout(250)
            if "IKINCI" in await page.evaluate("document.querySelector('#messages').innerText"):
                break
        await page.wait_for_timeout(500)
        await page.evaluate("stopGeneration()")
        await page.wait_for_timeout(3000)
        live = await page.evaluate(tl_js)
        txt = await page.evaluate("document.querySelector('#messages').innerText")
        print("LIVE", live)
        for t in ("ILK ADIM", "IKINCI", "Durduruldu"):
            if t not in txt:
                problems.append("live after stop: missing " + t)
        cid = await page.evaluate("state.conv")
        await page.reload()
        await page.wait_for_timeout(2000)
        await page.evaluate("openConversation(" + json.dumps(cid) + ")")
        await page.wait_for_timeout(2000)
        rl = await page.evaluate(tl_js)
        rtxt = await page.evaluate("document.querySelector('#messages').innerText")
        print("RELOAD", rl)
        for t in ("ILK ADIM", "IKINCI", "Durduruldu"):
            if t not in rtxt:
                problems.append("reload after stop: missing " + t)
        try:
            await asyncio.wait_for(browser.close(), 10)
        except Exception:
            pass
    assert not problems, "\n".join(problems)
