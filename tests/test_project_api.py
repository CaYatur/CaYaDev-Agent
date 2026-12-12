from pathlib import Path

UI = {"X-Tilvar-UI": "1"}


def _chat(client, payload):
    with client.stream("POST", "/ui/api/chat", headers=UI, json=payload) as r:
        return r.status_code, "".join(r.iter_text())


def test_project_endpoints_local_only(client, remote_client):
    assert client.get("/ui/api/project/browse").status_code == 403
    assert remote_client.get("/ui/api/project/browse", headers=UI).status_code == 403
    assert client.post("/ui/api/conversations", json={}).status_code == 403


def test_project_folder_flow_lock_and_undo(client, tmp_path):
    root = tmp_path / "proje"
    root.mkdir()
    (root / "a.txt").write_text("merhaba\n")
    cid = client.post("/ui/api/conversations", headers=UI, json={}).json()["id"]
    v = client.get(f"/ui/api/conversations/{cid}/project", headers=UI).json()
    assert v["project_dir"] is None and v["locked"] is False  # no default folder
    assert client.put(f"/ui/api/conversations/{cid}/project", headers=UI, json={"path": str(tmp_path / "yok")}).status_code == 400
    assert client.put(f"/ui/api/conversations/{cid}/project", headers=UI, json={"path": "relative"}).status_code == 400
    v = client.put(f"/ui/api/conversations/{cid}/project", headers=UI, json={"path": str(root)}).json()
    assert Path(v["project_dir"]) == root.resolve() and v["name"] == "proje"
    assert any(Path(r["path"]) == root.resolve() for r in client.get("/ui/api/project/recent", headers=UI).json())
    code, body = _chat(client, {"message": "selam", "model": "tilvar-mock", "conversation_id": cid})
    assert code == 200
    v = client.get(f"/ui/api/conversations/{cid}/project", headers=UI).json()
    assert v["locked"] is True
    assert client.put(f"/ui/api/conversations/{cid}/project", headers=UI, json={"path": None}).status_code == 409
    conv = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["conversation"]
    assert Path(conv["project_dir"]) == root.resolve()


def test_new_chat_without_folder_has_no_project(client):
    code, body = _chat(client, {"message": "selam", "model": "tilvar-mock"})
    assert code == 200
    conv = client.get("/ui/api/conversations", headers=UI).json()[0]
    assert conv["project_dir"] is None


def test_undo_endpoint_restores_backup(client, tmp_path):
    from tilvar.project_fs import Sandbox
    st = client.app.state.tilvar
    root = tmp_path / "proje2"
    root.mkdir()
    (root / "f.txt").write_text("eski\n")
    cid = client.post("/ui/api/conversations", headers=UI, json={}).json()["id"]
    client.put(f"/ui/api/conversations/{cid}/project", headers=UI, json={"path": str(root)})
    sb = Sandbox(root)
    res = sb.edit_file("f.txt", "eski", "yeni", cid, st.config.data_path() / "file-backups")
    st.db.add_message(cid, {"role": "tool", "content": "ok", "tool_call_id": "t1", "name": "edit_file"}, meta={"file_change": res["change"]})
    assert (root / "f.txt").read_text() == "yeni\n"
    assert client.post(f"/ui/api/conversations/{cid}/file-undo", headers=UI, json={"backup": "other/20260101-000000-000000000"}).status_code == 400
    r = client.post(f"/ui/api/conversations/{cid}/file-undo", headers=UI, json={"backup": res["change"]["backup"]})
    assert r.status_code == 200, r.text
    assert (root / "f.txt").read_text() == "eski\n"
    assert client.post(f"/ui/api/conversations/{cid}/file-undo", json={"backup": res["change"]["backup"]}).status_code == 403
