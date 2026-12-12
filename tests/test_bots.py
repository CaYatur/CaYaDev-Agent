import asyncio
import json

import pytest

from tilvar.app import AppState
from tilvar.backends.base import BackendChunk, ChatBackend
from tilvar.bots import RunCtx, BotError
from tilvar.config import ConfigStore, EndpointConfig
from tilvar.db import Database
from tests.conftest import make_config

UI = {"X-Tilvar-UI": "1"}


class EchoBackend(ChatBackend):
    """Answers 'Sonuç: <last user text>' after an optional delay; records max concurrency."""

    def __init__(self, delay=0.0):
        super().__init__(EndpointConfig(id="echo", type="mock"))
        self.delay, self.active, self.max_active, self.calls = delay, 0, 0, 0

    async def stream_chat(self, model, messages, tools, options):
        self.active += 1
        self.calls += 1
        self.max_active = max(self.max_active, self.active)
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            last = next((m for m in reversed(messages) if m["role"] == "user"), {"content": ""})
            yield BackendChunk(text="Sonuç: " + str(last.get("content"))[-80:])
            yield BackendChunk(done=True, finish_reason="stop", usage={"prompt_tokens": 1, "completion_tokens": 1})
        finally:
            self.active -= 1


@pytest.fixture
def st(tmp_path):
    (tmp_path / "data").mkdir()
    cfg = make_config(tmp_path / "data")
    s = AppState(ConfigStore(path=tmp_path / "c.yaml", config=cfg), Database(tmp_path / "b.db"), start_mcp=False)
    s.models.set_backend("mock", EchoBackend())
    return s


def mk(st, name, **kw):
    return st.bots.store.save({"name": name, "role": kw.pop("role", "test"), "tools": [], **kw})


def ctx(st, bot):
    return RunCtx(bot, st.bots.store.inbox_thread(bot), None, 0, "kök görev")


def test_crud_and_threads_separate(client):
    r = client.post("/ui/api/bots", headers=UI, json={"name": "Araştırmacı", "role": "araştırır", "model": "tilvar-mock", "think": "off", "num_ctx": 8192, "tools": ["web_search"]})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["slug"] == "arastirmaci" and b["monogram"] == "A" and b["status"] == "idle"
    assert client.put(f"/ui/api/bots/{b['id']}", headers=UI, json={**b, "name": "Araştırmacı 2"}).json()["slug"] == "arastirmaci-2"
    d = client.post(f"/ui/api/bots/{b['id']}/duplicate", headers=UI).json()
    assert d["name"].endswith("(kopya)") and d["id"] != b["id"]
    assert len(client.get("/ui/api/bots", headers=UI).json()["bots"]) == 2
    tid = client.post(f"/ui/api/bots/{b['id']}/threads", headers=UI).json()["id"]
    assert all(c["id"] != tid for c in client.get("/ui/api/conversations", headers=UI).json())  # bot threads stay out of Sohbet
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "merhaba", "conversation_id": tid}) as s:
        assert s.status_code == 200 and "final" in "".join(s.iter_text())
    assert client.get(f"/ui/api/bots/{b['id']}", headers=UI).json()["thread_list"][0]["id"] == tid
    assert any(a["kind"] == "user" for a in client.get("/ui/api/bots/activity/list", headers=UI).json())
    assert client.delete(f"/ui/api/bots/{d['id']}", headers=UI).json()["ok"]
    assert len(client.get("/ui/api/bots", headers=UI).json()["bots"]) == 1
    assert client.get("/ui/api/bots", headers=(("X-Tilvar-UI", "0"),)).status_code == 403


async def test_workspace_sandbox_per_bot(st, tmp_path):
    a_dir, b_dir = tmp_path / "wa", tmp_path / "wb"
    a_dir.mkdir(); b_dir.mkdir()
    (b_dir / "gizli.txt").write_text("b")
    a, b = mk(st, "A"), mk(st, "B")
    st.bots.store.add_workspace(a["id"], str(a_dir), "rw", "notlar")
    st.bots.store.add_workspace(a["id"], str(b_dir), "ro", "kaynak")
    st.bots.store.add_workspace(b["id"], str(b_dir), "rw", "bdir")
    rc = ctx(st, a)
    req = st.bots.build_request(a, [{"role": "user", "content": "x"}], rc)
    tools = req.extra_tools
    assert {"list_dir", "read_file", "write_file", "edit_file", "make_dir", "search_files", "send_to_bot"} <= set(tools)
    w = await tools["write_file"].run({"path": "notlar/ozet.md", "content": "selam\n"}, None)
    assert not w.is_error and (a_dir / "ozet.md").read_text() == "selam\n" and w.file_change["path"] == "notlar/ozet.md"
    assert "gizli.txt" in (await tools["read_file"].run({"path": "kaynak/gizli.txt"}, None)).content
    assert (await tools["write_file"].run({"path": "kaynak/x.txt", "content": "x"}, None)).is_error  # read-only
    assert (await tools["read_file"].run({"path": "bdir/gizli.txt"}, None)).is_error  # other bot's workspace
    assert (await tools["read_file"].run({"path": "notlar/../kaynak/gizli.txt"}, None)).is_error
    assert (await tools["read_file"].run({"path": str(b_dir / "gizli.txt")}, None)).is_error
    e = await tools["edit_file"].run({"path": "notlar/ozet.md", "old_string": "selam", "new_string": "merhaba"}, None)
    assert not e.is_error and "+merhaba" in e.file_change["diff"]
    assert "[notlar]" in (await tools["list_dir"].run({}, None)).content
    req_b = st.bots.build_request(b, [], ctx(st, b))
    assert (await req_b.extra_tools["read_file"].run({"path": "notlar/ozet.md"}, None)).is_error


async def test_send_wait_and_activity(st):
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")
    rc = ctx(st, y)
    out = await st.bots.send(rc, "Araştırmacı", "Kısa bir araştırma yap", True)
    assert out.startswith("Görev #") and "Kısa bir araştırma yap" in out
    msgs = st.db.get_messages(st.bots.store.inbox_thread(a))
    assert msgs[0]["meta"]["from_name"] == "Yazar" and msgs[-1]["role"] == "assistant"
    kinds = [x["kind"] for x in st.bots.activity()]
    assert "message" in kinds and "result" in kinds
    t = st.bots.task(rc.root_id)
    assert t["kind"] == "root"
    with pytest.raises(BotError):
        await st.bots.send(rc, "Yazar", "kendime", True)
    with pytest.raises(BotError):
        await st.bots.send(rc, "Yok", "x", True)


async def test_send_no_wait_reports_back(st):
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")
    rc = ctx(st, y)
    out = await st.bots.send(rc, "Araştırmacı", "arka planda yap", False)
    assert "iletildi" in out
    for _ in range(100):
        if any((m.get("meta") or {}).get("report") for m in st.db.get_messages(rc.thread_id)):
            break
        await asyncio.sleep(0.02)
    rep = [m for m in st.db.get_messages(rc.thread_id) if (m.get("meta") or {}).get("report")]
    assert rep and rep[0]["meta"]["from_name"] == "Araştırmacı"
    assert any(x["kind"] == "report" for x in st.bots.activity())


async def _wait_paused(st, n=1):
    for _ in range(200):
        if len(st.bots.paused_tasks()) >= n:
            return st.bots.paused_tasks()
        await asyncio.sleep(0.01)
    raise AssertionError("not paused")


async def test_limit_pauses_and_continue(st):
    st.config.bots.max_messages_per_task = 2
    st.config.bots.continue_allowance = 1
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")
    rc = ctx(st, y)
    await st.bots.send(rc, "Araştırmacı", "bir", True)
    await st.bots.send(rc, "Araştırmacı", "iki farklı", True)
    task = asyncio.ensure_future(st.bots.send(rc, "Araştırmacı", "üç tamamen başka", True))
    paused = await _wait_paused(st)
    assert "sınır" in paused[0]["pause_reason"].lower() and not task.done()
    assert st.bots.status(y["id"]) == "paused"
    st.bots.decide(paused[0]["id"], "continue")
    assert (await asyncio.wait_for(task, 5)).startswith("Görev #")
    # raise / unlimited per task
    t2 = asyncio.ensure_future(st.bots.send(rc, "Araştırmacı", "dört yepyeni", True))
    p2 = await _wait_paused(st)
    st.bots.decide(p2[0]["id"], "unlimited")
    await asyncio.wait_for(t2, 5)
    for i in range(3):
        await st.bots.send(rc, "Araştırmacı", f"sınırsız mesaj {i} " + "x" * i * 10, True)
    assert not st.bots.paused_tasks()


async def test_unlimited_flag_pair_allowlist_and_disabled(st):
    st.config.bots.max_messages_per_task = 1
    y, a, c = mk(st, "Yazar", unlimited=True), mk(st, "Araştırmacı"), mk(st, "Editör")
    rc = ctx(st, y)
    for i in range(3):
        await st.bots.send(rc, "Araştırmacı", f"mesaj {i} " + "y" * i * 7, True)  # per-bot unlimited flag
    rc2 = ctx(st, a)
    st.config.bots.pair_allowlist = [["arastirmaci", "editor"]]
    for i in range(3):
        await st.bots.send(rc2, "Editör", f"pair {i} " + "z" * i * 9, True)
    st.config.bots.pair_allowlist = []
    st.config.bots.limit_enabled = False
    rc3 = ctx(st, c)
    for i in range(3):
        await st.bots.send(rc3, "Araştırmacı", f"kapalı {i} " + "w" * i * 9, True)
    assert not st.bots.paused_tasks()


async def test_loop_detection_pauses(st):
    st.config.bots.loop_rounds = 2
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")
    rc = ctx(st, y)
    await st.bots.send(rc, "Araştırmacı", "aynı soru tekrar", True)
    await st.bots.send(rc, "Araştırmacı", "aynı soru tekrar", True)
    t = asyncio.ensure_future(st.bots.send(rc, "Araştırmacı", "aynı soru tekrar!", True))
    p = await _wait_paused(st)
    assert "döngü" in p[0]["pause_reason"].lower()
    st.bots.decide(p[0]["id"], "continue")
    await asyncio.wait_for(t, 5)


async def test_queue_serialization(st):
    be = EchoBackend(delay=0.05)
    st.models.set_backend("mock", be)
    bots = [mk(st, f"B{i}") for i in range(3)]
    async def one(b):
        th = st.bots.store.inbox_thread(b)
        st.db.add_message(th, {"role": "user", "content": "selam"})
        return await st.bots.run_bot(b, th, RunCtx(b, th))
    res = await asyncio.gather(*(one(b) for b in bots))
    assert be.max_active == 1 and all(r.startswith("Sonuç") for r in res)
    st.config.bots.concurrency = 3
    be.max_active = 0
    await asyncio.gather(*(one(b) for b in bots))
    assert be.max_active == 3


async def test_stop_all_cancels_paused_and_running(st):
    st.config.bots.max_messages_per_task = 0
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")
    rc = ctx(st, y)
    t = asyncio.ensure_future(st.bots.send(rc, "Araştırmacı", "dur", True))
    await _wait_paused(st)
    st.models.set_backend("mock", EchoBackend(delay=5))
    st.config.bots.max_messages_per_task = 100
    rc2 = ctx(st, a)
    t2 = asyncio.ensure_future(st.bots.send(rc2, "Yazar", "uzun iş", True))
    await asyncio.sleep(0.1)
    r = await st.bots.stop_all()
    assert r["cancelled"] >= 2
    with pytest.raises(BotError):
        await asyncio.wait_for(t, 2)
    with pytest.raises((BotError, asyncio.CancelledError)):
        await asyncio.wait_for(t2, 2)
    assert any(x["kind"] == "stopped" for x in st.bots.activity())


def test_bots_api_models_opt_in(client, api_key):
    st = client.app.state.tilvar
    st.bots.store.save({"name": "Yazar", "role": "yazar", "tools": []})
    h = {"Authorization": f"Bearer {api_key}"}
    assert not [m for m in client.get("/v1/models", headers=h).json()["data"] if m["id"].startswith("bot:")]
    assert client.post("/v1/chat/completions", headers=h, json={"model": "bot:yazar", "messages": [{"role": "user", "content": "selam"}]}).status_code == 404
    st.config.bots.expose_api = True
    assert "bot:yazar" in [m["id"] for m in client.get("/v1/models", headers=h).json()["data"]]
    r = client.post("/v1/chat/completions", headers=h, json={"model": "bot:yazar", "messages": [{"role": "user", "content": "merhaba"}]})
    assert r.status_code == 200, r.text


def test_auto_search_heuristic():
    from tilvar.toolselect import needs_search
    assert needs_search("CaYaDev soundvisualizer nedir") == "force"
    assert needs_search("merhaba") is None and needs_search("Selam, bugün nasılsın?") is None
    assert needs_search("Python ile fibonacci kodu yaz") is None and needs_search("2+2 kaç eder") is None
