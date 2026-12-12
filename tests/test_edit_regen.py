import json

UI = {"X-Tilvar-UI": "1"}


def _events(r):
    return [json.loads(l[5:]) for l in r.text.split("\n\n") if l.startswith("data:")]


def _msgs(client, cid):
    return client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["messages"]


def test_edit_truncates_and_reruns(client):
    ev = _events(client.post("/ui/api/chat", headers=UI, json={"message": "ilk soru"}))
    cid = ev[0]["id"]
    client.post("/ui/api/chat", headers=UI, json={"message": "ikinci soru", "conversation_id": cid})
    ms = _msgs(client, cid)
    first_user = [m for m in ms if m["role"] == "user"][0]
    ev = _events(client.post(f"/ui/api/chats/{cid}/messages/{first_user['id']}/edit", headers=UI, json={"message": "düzeltilmiş soru"}))
    assert any(e["type"] == "final" for e in ev)
    ms = _msgs(client, cid)
    users = [m["content"] for m in ms if m["role"] == "user"]
    assert users == ["düzeltilmiş soru"] and ms[-1]["role"] == "assistant"
    conv = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["conversation"]
    assert conv["title"] == "düzeltilmiş soru"


def test_regenerate_keeps_user_replaces_answer(client):
    cid = _events(client.post("/ui/api/chat", headers=UI, json={"message": "soru"}))[0]["id"]
    ms = _msgs(client, cid)
    a = [m for m in ms if m["role"] == "assistant"][-1]
    ev = _events(client.post(f"/ui/api/chats/{cid}/messages/{a['id']}/regenerate", headers=UI))
    assert any(e["type"] == "final" for e in ev)
    ms2 = _msgs(client, cid)
    assert [m["content"] for m in ms2 if m["role"] == "user"] == ["soru"]
    assert len([m for m in ms2 if m["role"] == "assistant"]) == 1 and ms2[-1]["id"] > a["id"]


def test_edit_unknown_message_404(client):
    cid = _events(client.post("/ui/api/chat", headers=UI, json={"message": "soru"}))[0]["id"]
    assert client.post(f"/ui/api/chats/{cid}/messages/99999/edit", headers=UI, json={"message": "x"}).status_code == 404
    assert client.post(f"/ui/api/chats/{cid}/messages/99999/regenerate", headers=UI).status_code == 404


def test_project_dir_rule_409(client, tmp_path):
    d = tmp_path / "proj"
    d.mkdir()
    cid = _events(client.post("/ui/api/chat", headers=UI, json={"message": "soru", "project_dir": str(d)}))[0]["id"]
    other = tmp_path / "other"
    other.mkdir()
    r = client.post("/ui/api/chat", headers=UI, json={"message": "devam", "conversation_id": cid, "project_dir": str(other)})
    assert r.status_code == 409
    r = client.put(f"/ui/api/conversations/{cid}/project", headers=UI, json={"path": str(other)})
    assert r.status_code == 409


def test_conversation_limit_starts_at_user_message(client):
    cid = None
    for i in range(5):
        ev = _events(client.post("/ui/api/chat", headers=UI, json={"message": f"soru {i}", **({"conversation_id": cid} if cid else {})}))
        cid = ev[0]["id"]
    d = client.get(f"/ui/api/conversations/{cid}?limit=3", headers=UI).json()
    assert d["has_more"] and d["messages"][0]["role"] == "user" and d["older"] > 0
    full = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()
    assert not full["has_more"] and len(full["messages"]) == 10


def test_interrupted_runs_marked_on_restart(tmp_path):
    from tilvar.api_ui import mark_interrupted_runs
    from tilvar.db import Database
    db = Database(tmp_path / "x.db")
    cid = db.create_conversation("t", None)
    db.add_message(cid, {"role": "user", "content": "soru"})
    mark_interrupted_runs(db)
    db.execute("INSERT INTO runs_active (run_id, cid, started) VALUES ('r1', ?, 0)", (cid,))
    assert mark_interrupted_runs(db) == 1
    last = db.get_messages(cid)[-1]
    assert last["role"] == "assistant" and last["meta"]["interrupted"] and "yarıda kaldı" in last["content"]
    assert mark_interrupted_runs(db) == 0


def test_global_queue_one_at_a_time(app):
    import asyncio
    from tilvar.api_ui import _global_sem
    st = app.state.tilvar
    st.store.config.ollama.max_parallel = 1

    async def main():
        s = _global_sem(st)
        await s.acquire()
        assert s.locked()
        s.release()
        st.store.config.ollama.max_parallel = 2
        s2 = _global_sem(st)
        await s2.acquire()
        assert not s2.locked()
    asyncio.run(main())
