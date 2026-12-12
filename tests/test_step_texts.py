import json

from tilvar.backends.mock import ScriptedBackend

UI = {"X-Tilvar-UI": "1"}


def _tc(name, args, cid):
    return [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]


def test_step_texts_before_tool_calls_are_persisted(client, app):
    be = ScriptedBackend([
        {"content": "Harika! modes-visualizer.jpg buldum. Önce bakayım.", "tool_calls": _tc("datetime", {}, "c1")},
        {"content": "Şimdi web sitesini daha detaylı inceleyeyim.", "tool_calls": _tc("calculator", {"expression": "1+1"}, "c2")},
        {"content": "Sonuç hazır."},
    ])
    app.state.tilvar.models.set_backend("mock", be)
    r = client.post("/ui/api/chat", headers=UI, json={"message": "görselleri incele"})
    evs = [json.loads(l[5:]) for l in r.text.split("\n\n") if l.startswith("data:")]
    cid = [e for e in evs if e["type"] == "conversation"][0]["id"]
    msgs = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["messages"]
    texts = [m["content"] for m in msgs if m["role"] == "assistant"]
    assert texts == ["Harika! modes-visualizer.jpg buldum. Önce bakayım.", "Şimdi web sitesini daha detaylı inceleyeyim.", "Sonuç hazır."], texts
    fin = [e for e in evs if e["type"] == "final"][0]
    assert fin["content"] == "Sonuç hazır."
