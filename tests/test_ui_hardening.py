"""Chat UI / API level checks for the Ollama hardening features."""
import json

from tilvar.backends.mock import MockBackend

UI = {"X-Tilvar-UI": "1"}


def chat(client, text, cid=None, **extra):
    body = {"message": text, "model": "tilvar-mock", "conversation_id": cid, **extra}
    with client.stream("POST", "/ui/api/chat", json=body, headers=UI) as r:
        assert r.status_code == 200
        return [json.loads(l[5:]) for l in r.iter_lines() if l.startswith("data:")]


def test_summary_is_persisted_and_reused(client, config):
    config.endpoints[0].num_ctx = 1000
    long = "lorem ipsum dolor " * 55  # ~300 estimated tokens
    evs1 = chat(client, "bir " + long)
    cid = evs1[0]["id"]
    evs2 = chat(client, "iki " + long, cid)
    evs3 = chat(client, "üç " + long, cid)
    summ = [e for e in evs2 + evs3 if e["type"] == "summary"]
    assert summ and summ[-1]["text"] and summ[-1]["covered"] >= 2
    summ = [e for e in evs3 if e["type"] == "summary"]
    assert summ
    conv = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()
    msgs = conv["messages"]
    assert conv["conversation"]["summary"] == summ[0]["text"]
    assert conv["conversation"]["summary_upto"] == msgs[3]["id"]  # u1 a1 u2 a2 are folded into the summary
    # the next turn starts from the stored summary (folded messages are not re-sent) and the marker only moves forward
    evs4 = chat(client, "kısa soru", cid)
    assert evs4[-1]["type"] == "final"
    conv2 = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["conversation"]
    assert conv2["summary_upto"] >= conv["conversation"]["summary_upto"] and conv2["summary"]


def test_models_endpoint_reports_capabilities_and_context(client):
    m = client.get("/ui/api/models", headers=UI).json()["models"][0]
    assert {"vision", "thinking", "tools", "context_length"} <= set(m)


def test_warmup_is_skipped_for_non_ollama(client):
    r = client.post("/ui/api/warmup", json={"model": "tilvar-mock"}, headers=UI)
    assert r.status_code == 200 and r.json()["ok"] is False


def test_think_toggle_and_stats_events_reach_the_ui(client):
    evs = chat(client, "bunu düşün lütfen", think=True)
    assert any(e["type"] == "thinking" for e in evs)
    final = evs[-1]
    assert final["type"] == "final" and "düşün" not in final["content"].lower().replace("düşünce", "")
    cid = evs[0]["id"]
    last = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["messages"][-1]
    assert last["meta"]["thinking"].startswith("Kullanıcı bir soru sordu")
    assert any(e["type"] == "stats" and e.get("final") for e in evs) and any(e["type"] == "context" for e in evs)


def test_sse_keepalive_comments_during_slow_generation(client, config, api_key, monkeypatch):
    monkeypatch.setattr(MockBackend, "delay", 0.12)
    config.agent.keepalive_seconds = 0.03
    with client.stream("POST", "/v1/chat/completions", headers={"Authorization": f"Bearer {api_key}"},
                       json={"model": "tilvar-mock", "stream": True, "messages": [{"role": "user", "content": "merhaba"}]}) as r:
        raw = "".join(r.iter_text())
    assert ": keepalive" in raw and raw.rstrip().endswith("data: [DONE]")
    # keepalives are SSE comments: every data line is still valid JSON (or [DONE])
    for line in raw.splitlines():
        if line.startswith("data:") and "[DONE]" not in line:
            json.loads(line[5:])


def test_table_answer_with_blank_lines_between_rows_is_served_raw(client):
    # normalisation happens in the browser renderer (marked + normaliser); the server just streams the text
    evs = chat(client, "bana bir tablo ver")
    assert evs[-1]["content"].count("|") > 10
