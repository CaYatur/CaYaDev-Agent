import asyncio
import time

from tests.test_bots import EchoBackend, ctx, mk, st  # noqa: F401  (fixture)
from tilvar.bots import RunCtx, Slot, merge_bot_threads


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_single_timeline_and_avatar_fields(st):
    b = mk(st, "Yazar", icon="pen", color="#6b5b95", parallel=True)
    assert b["icon"] == "pen" and b["parallel"] is True and b["color"] == "#6b5b95"
    t1 = st.bots.store.timeline(b)
    assert st.bots.store.create_thread(b) == t1 and st.bots.store.inbox_thread(b) == t1
    assert len(st.bots.store.threads(b["id"])) == 1
    assert mk(st, "Plain")["icon"] == "robot"


def test_merge_migration_orders_by_time(st):
    b = mk(st, "Eski")
    db = st.db
    c1 = db.create_conversation("a", None); db.execute("UPDATE conversations SET bot_id=? WHERE id=?", (b["id"], c1))
    db.add_message(c1, {"role": "user", "content": "bir"})
    time.sleep(0.01)
    c2 = db.create_conversation("b", None); db.execute("UPDATE conversations SET bot_id=? WHERE id=?", (b["id"], c2))
    db.add_message(c2, {"role": "user", "content": "iki"})
    db.add_message(c1, {"role": "user", "content": "üç"})
    assert merge_bot_threads(db) == 1
    th = st.bots.store.threads(b["id"])
    assert len(th) == 1
    assert [m["content"] for m in db.get_messages(th[0]["id"])] == ["bir", "iki", "üç"]


def test_no_wait_delegation_runs_target_and_resumes_requester(st):
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")

    async def main():
        rc = ctx(st, y)
        out = await st.bots.send(rc, "Araştırmacı", "CaYaDev'i araştır", False)
        assert "iletildi ve başlatıldı" in out
        for _ in range(100):
            await asyncio.sleep(0.02)
            if not [t for t in st.bots.tasks if not t.done()]:
                break
    _run(main())
    ta = st.db.get_messages(st.bots.store.timeline(a))
    assert any("CaYaDev'i araştır" in (m["content"] or "") for m in ta) and ta[-1]["role"] == "assistant"
    ty = st.db.get_messages(st.bots.store.timeline(y))
    rep = [m for m in ty if (m.get("meta") or {}).get("report")]
    assert rep and "görevi tamamladı" in rep[0]["content"]
    assert ty[-1]["role"] == "assistant"  # requester resumed automatically
    tasks = st.bots.list_tasks()
    assert any(t["status"] == "done" and t["to_name"] == "Araştırmacı" for t in tasks)


def test_nested_chain_concurrency_one_no_deadlock(st):
    a, b, c = mk(st, "A"), mk(st, "B"), mk(st, "C")
    st.config.bots.concurrency = 1

    async def main():
        rc_a = ctx(st, a)
        slot = Slot(st.bots, a["id"]); rc_a.slot = slot
        await slot.acquire()
        try:  # A holds the only slot and waits on B: A must release it while waiting
            r1 = await asyncio.wait_for(st.bots.send(rc_a, "B", "B işi", True), 5)
        finally:
            slot.release()
        child_b = RunCtx(b, st.bots.store.timeline(b), None, 1, "x")
        child_b.slot = Slot(st.bots, b["id"])
        await child_b.slot.acquire()
        try:  # nested B -> C
            r2 = await asyncio.wait_for(st.bots.send(child_b, "C", "C işi", True), 5)
        finally:
            child_b.slot.release()
        return r1, r2
    r1, r2 = _run(main())
    assert r1.startswith("Görev #") and "B işi" in r1 and "C işi" in r2


def test_stop_task(st):
    st.models.set_backend("mock", EchoBackend(delay=2))
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")

    async def main():
        await st.bots.send(ctx(st, y), "Araştırmacı", "uzun iş", False)
        await asyncio.sleep(0.1)
        tid = [t for t in st.bots.list_tasks() if t["kind"] == "delegate"][0]["id"]
        st.bots.stop_task(tid)
        await asyncio.sleep(0.1)
        return st.bots.task(tid)
    t = _run(main())
    assert t["status"] == "cancelled"


def test_guard_flags_fake_waiting(st):
    y = mk(st, "Yazar")
    assert st.bots.guard(y, "Araştırma devam ediyor, bekliyorum.", st.bots.store.timeline(y), ctx(st, y)) is True
    assert any(r["kind"] == "warning" for r in st.bots.activity(y["id"]))
    assert st.bots.guard(y, "İşte özet.", st.bots.store.timeline(y), ctx(st, y)) is False


def test_parallel_slot_allocation(st):
    st.config.bots.concurrency, st.config.bots.max_parallel = 1, 2
    p1, p2, n1 = mk(st, "P1", parallel=True), mk(st, "P2", parallel=True), mk(st, "N1")

    async def main():
        s1 = Slot(st.bots, p1["id"]); await s1.acquire()
        s2 = Slot(st.bots, p2["id"]); await asyncio.wait_for(s2.acquire(), 1)  # extra slot
        assert {s1.pool, s2.pool} == {"main", "extra"}
        s3 = Slot(st.bots, n1["id"])
        t = asyncio.ensure_future(s3.acquire())
        await asyncio.sleep(0.05)
        assert not t.done()  # non-parallel bot waits for the main slot
        (s1 if s1.pool == "main" else s2).release()
        await asyncio.wait_for(t, 1)
        assert s3.pool == "main"
        s3.release(); (s2 if s2.held else s1).release()
    _run(main())
    st.config.bots.max_parallel = 1
    assert st.bots.extra_sem() is None


def test_reset_bot_forgets_only_itself(st):
    st.models.set_backend("mock", EchoBackend(delay=1))
    y, a = mk(st, "Yazar", icon="pen", system_prompt="talimat"), mk(st, "Araştırmacı")

    async def main():
        await st.bots.send(ctx(st, y), "Araştırmacı", "uzun iş", False)
        await asyncio.sleep(0.1)
        st.db.set_summary(st.bots.store.timeline(y), "özet", 0)
        st.db.add_message(st.bots.store.timeline(y), {"role": "user", "content": "eski"})
        res = await st.bots.reset_bot(y["id"])
        await asyncio.sleep(0.05)
        return res
    res = _run(main())
    ty = st.bots.store.timeline(y)
    assert st.db.get_messages(ty) == [] and not (st.db.get_conversation(ty) or {}).get("summary")
    assert any("uzun iş" in (m["content"] or "") for m in st.db.get_messages(st.bots.store.timeline(a)))  # other bot keeps history
    assert all(t["status"] == "cancelled" for t in st.bots.list_tasks() if t["kind"] == "delegate")
    b = st.bots.store.get(y["id"])
    assert b["icon"] == "pen" and b["system_prompt"] == "talimat" and res["removed"] >= 1


def test_reset_endpoint(client):
    UI = {"X-Tilvar-UI": "1"}
    b = client.post("/ui/api/bots", headers=UI, json={"name": "R", "tools": []}).json()
    r = client.post(f"/ui/api/bots/{b['id']}/reset", headers=UI)
    assert r.status_code == 200 and r.json()["ok"]
    assert client.post("/ui/api/bots/nope/reset", headers=UI).status_code == 404


def test_fake_delegation_claim_triggers_correction(st):
    st.models.set_backend("mock", EchoBackend(delay=0))
    y, a = mk(st, "Yazar"), mk(st, "Araştırmacı")

    async def main():
        rc = RunCtx(y, st.bots.store.timeline(y), None, 0, "x")
        st.bots.after_run(y, "Görev Araştırmacı botuna gönderildi. Sonuçları bekleniyor...", rc.thread_id, rc)
        await asyncio.sleep(0.2)
        rc2 = RunCtx(y, rc.thread_id, None, 0, "x")
        rc2.sent = 1
        n_before = len(st.db.get_messages(rc.thread_id))
        st.bots.after_run(y, "Görev gönderildi.", rc.thread_id, rc2)
        return n_before
    n_before = _run(main())
    msgs = st.db.get_messages(st.bots.store.timeline(y))
    assert sum(1 for m in msgs if (m["content"] or "").startswith("[Sistem denetimi] Görevi gönderdiğini")) == 1


def test_parallel_info_endpoint(st):
    from fastapi.testclient import TestClient
    from tilvar.app import create_app
    from tilvar.api_bots import _env_num_parallel
    import os
    os.environ["OLLAMA_NUM_PARALLEL"] = "2"
    try:
        assert _env_num_parallel() == "2"
    finally:
        del os.environ["OLLAMA_NUM_PARALLEL"]
