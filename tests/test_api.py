import json
import logging

from tilvar.logging_setup import RedactingFilter


def H(key):
    return {"Authorization": f"Bearer {key}"}


UI = {"X-Tilvar-UI": "1"}


def test_auth_required(client):
    r = client.get("/v1/models")
    assert r.status_code == 401 and "anahtar" in r.json()["error"]["message"]
    assert client.get("/v1/models", headers=H("tlv_yanlis")).status_code == 401


def test_models_list(client, api_key):
    r = client.get("/v1/models", headers=H(api_key))
    assert r.status_code == 200 and r.json()["data"][0]["id"] == "tilvar-mock"


def test_chat_non_stream_with_server_tool(client, api_key):
    r = client.post("/v1/chat/completions", headers=H(api_key),
                    json={"model": "tilvar-mock", "messages": [{"role": "user", "content": "12*12 hesapla"}]})
    d = r.json()
    assert r.status_code == 200, d
    assert d["object"] == "chat.completion" and d["choices"][0]["finish_reason"] == "stop"
    assert "144" in d["choices"][0]["message"]["content"]
    assert d["tilvar"]["server_tool_calls"][0]["name"] == "calculator" and d["sources"] == []


def test_chat_stream(client, api_key):
    with client.stream("POST", "/v1/chat/completions", headers=H(api_key),
                       json={"model": "tilvar-mock", "stream": True, "stream_options": {"include_usage": True},
                             "messages": [{"role": "user", "content": "merhaba"}]}) as r:
        lines = [l for l in r.iter_lines() if l.startswith("data:")]
    assert lines[-1] == "data: [DONE]"
    chunks = [json.loads(l[5:]) for l in lines[:-1]]
    text = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks if c["choices"])
    assert "Merhaba" in text
    fin = [c for c in chunks if c["choices"] and c["choices"][0]["finish_reason"]][0]
    assert fin["choices"][0]["finish_reason"] == "stop" and "sources" in fin
    assert chunks[-1]["usage"]["total_tokens"] > 0


def test_client_tool_via_api(client, api_key):
    tools = [{"type": "function", "function": {"name": "siparis_durumu", "description": "x",
                                               "parameters": {"type": "object", "properties": {"no": {"type": "string"}}}}}]
    msgs = [{"role": "user", "content": "siparis_durumu nedir 123"}]
    d = client.post("/v1/chat/completions", headers=H(api_key), json={"model": "tilvar-mock", "messages": msgs, "tools": tools}).json()
    assert d["choices"][0]["finish_reason"] == "tool_calls"
    tc = d["choices"][0]["message"]["tool_calls"][0]
    assert tc["function"]["name"] == "siparis_durumu"
    msgs += [d["choices"][0]["message"], {"role": "tool", "tool_call_id": tc["id"], "content": "kargoda"}]
    d2 = client.post("/v1/chat/completions", headers=H(api_key), json={"model": "tilvar-mock", "messages": msgs, "tools": tools}).json()
    assert d2["choices"][0]["finish_reason"] == "stop" and "kargoda" in d2["choices"][0]["message"]["content"]


def test_external_key_cannot_use_sensitive_tool(client, app):
    _, key = app.state.tilvar.keys.create("dis", ["*", "personal_notes"], 100)
    d = client.post("/v1/chat/completions", headers=H(key),
                    json={"model": "tilvar-mock", "messages": [{"role": "user", "content": "personal_notes listele"}]}).json()
    assert d["tilvar"]["server_tool_calls"] == []  # tool was never offered to the model


def test_key_limited_tools(client, app):
    _, key = app.state.tilvar.keys.create("sadece-saat", ["datetime"], 100)
    d = client.post("/v1/chat/completions", headers=H(key),
                    json={"model": "tilvar-mock", "messages": [{"role": "user", "content": "5+5 hesapla ve saat kaç"}]}).json()
    assert [c["name"] for c in d["tilvar"]["server_tool_calls"]] == ["datetime"]


def test_rate_limit_429(client, app):
    _, key = app.state.tilvar.keys.create("az", ["*"], 2)
    codes = [client.get("/v1/models", headers=H(key)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    r = client.get("/v1/models", headers=H(key))
    assert "Retry-After" in r.headers and r.json()["error"]["code"] == "rate_limit_exceeded"


def test_unknown_model(client, api_key):
    r = client.post("/v1/chat/completions", headers=H(api_key), json={"model": "yok", "messages": [{"role": "user", "content": "x"}]})
    assert r.status_code == 404 and "Model bulunamadı" in r.json()["error"]["message"]


def test_ui_local_only_and_csrf(client, remote_client):
    assert client.get("/ui/api/models").status_code == 403  # missing CSRF header
    assert client.get("/ui/api/models", headers=UI).status_code == 200
    assert remote_client.get("/ui/api/models", headers=UI).status_code == 403


def test_ui_chat_persists_history(client):
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "Bugün tarih ne?", "model": "tilvar-mock"}) as r:
        evs = [json.loads(l[5:]) for l in r.iter_lines() if l.startswith("data:")]
    types = [e["type"] for e in evs]
    assert types[0] == "conversation" and "tool_call" in types and "tool_result" in types and types[-1] == "final"
    cid = evs[0]["id"]
    msgs = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant"]
    # personal (sensitive) tool works locally
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "personal_notes listele", "conversation_id": cid}) as r:
        evs = [json.loads(l[5:]) for l in r.iter_lines() if l.startswith("data:")]
    assert any(e["type"] == "tool_result" and e["name"] == "personal_notes" for e in evs)


def test_ui_api_keys_lifecycle(client):
    r = client.post("/ui/api/keys", headers=UI, json={"name": "web", "allowed_tools": ["calculator"], "rate_limit": 5}).json()
    key = r["key"]
    assert key.startswith("tlv_")
    listed = client.get("/ui/api/keys", headers=UI).json()
    assert key not in json.dumps(listed) and listed[0]["allowed_tools"] == ["calculator"]
    assert client.get("/v1/models", headers=H(key)).status_code == 200
    assert client.delete(f"/ui/api/keys/{r['info']['id']}", headers=UI).status_code == 200
    assert client.get("/v1/models", headers=H(key)).status_code == 401


def test_settings_masks_secrets(client, app):
    cfg = app.state.tilvar.config
    cfg.endpoints[0].api_key = "cok-gizli-anahtar-1234"
    s = client.get("/ui/api/settings", headers=UI).json()
    assert "cok-gizli" not in json.dumps(s) and s["config"]["endpoints"][0]["api_key"].endswith("1234")
    body = {"endpoints": s["config"]["endpoints"], "models": s["config"]["models"]}
    assert client.put("/ui/api/settings/models", headers=UI, json=body).status_code == 200
    assert app.state.tilvar.config.endpoints[0].api_key == "cok-gizli-anahtar-1234"  # mask kept old value


def test_log_filter_redacts_key(app):
    rec = logging.LogRecord("x", logging.INFO, "", 0, "header Authorization: Bearer tlv_ABCDEFGHIJKLMNOP", None, None)
    RedactingFilter().filter(rec)
    assert "tlv_ABCDEFGHIJKLMNOP" not in rec.getMessage()
