import json

UI = {"X-Tilvar-UI": "1"}


def _events(r):
    return [json.loads(l[5:]) for l in r.text.split("\n\n") if l.startswith("data:")]


def _msgs(client, cid):
    return client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["messages"]


def test_final_with_thumbnail_tool_message_is_persisted(client, app):
    async def fake_run(req, principal):
        yield {"type": "delta", "text": "İşte görsel."}
        yield {"type": "final", "content": "İşte görsel.", "model": "tilvar-mock", "sources": [], "new_messages": [
            {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "download_file", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "c1", "name": "download_file", "content": "İndirildi", "_thumb": "data:image/jpeg;base64,AAAA", "_saved_path": "a.jpg"},
            {"role": "assistant", "content": "İşte görsel."}]}
    app.state.tilvar.agent.run = fake_run
    evs = _events(client.post("/ui/api/chat", headers=UI, json={"message": "görselleri indir"}))
    cid = [e for e in evs if e["type"] == "conversation"][0]["id"]
    assert not [e for e in evs if e["type"] == "error"], evs
    msgs = _msgs(client, cid)
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant"]
    assert msgs[-1]["content"] == "İşte görsel."
    assert msgs[2]["meta"]["thumb"].startswith("data:image") and msgs[2]["meta"]["saved_path"] == "a.jpg"


def test_error_after_streaming_keeps_streamed_text(client, app):
    async def fake_run(req, principal):
        yield {"type": "delta", "text": "Akıtılan yanıt."}
        raise RuntimeError("finalize patladı")
    app.state.tilvar.agent.run = fake_run
    evs = _events(client.post("/ui/api/chat", headers=UI, json={"message": "soru"}))
    cid = [e for e in evs if e["type"] == "conversation"][0]["id"]
    msgs = _msgs(client, cid)
    assert msgs[-1]["role"] == "assistant" and msgs[-1]["content"] == "Akıtılan yanıt."
