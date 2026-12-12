import json

import httpx

from tilvar.backends.mock import ScriptedBackend

from .test_v4_features import LiveServer, _wait

UI = {"X-Tilvar-UI": "1"}


def _tc(name, args, cid):
    return [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]


def test_stop_mid_run_persists_step_texts_and_tools(app):
    be = ScriptedBackend([
        {"content": "ILK ADIM metni.", "tool_calls": _tc("datetime", {}, "c1")},
        {"content": "IKINCI ADIM metni.", "tool_calls": _tc("calculator", {"expression": "1+1"}, "c2")},
        {"chunks": ["UCUNCU "] * 400, "gap": 0.03},
    ])
    app.state.tilvar.models.set_backend("mock", be)
    with LiveServer(app) as base:
        events, run_id, cid = [], None, None
        with httpx.stream("POST", base + "/ui/api/chat", json={"message": "çok adımlı", "model": "tilvar-mock"}, headers=UI, timeout=30) as r:
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                e = json.loads(line[5:])
                events.append(e)
                if e["type"] == "conversation":
                    run_id, cid = e["run_id"], e["id"]
                if e["type"] == "delta" and "UCUNCU" in e["text"] and sum(1 for x in events if x["type"] == "delta" and "UCUNCU" in x.get("text", "")) == 3:
                    assert httpx.post(f"{base}/ui/api/chat/{run_id}/cancel", headers=UI).json() == {"ok": True}
        assert events[-1]["type"] == "stopped"
        assert _wait(lambda: any(m["role"] == "assistant" and (m.get("meta") or {}).get("stopped") for m in app.state.tilvar.db.get_messages(cid)))
        msgs = app.state.tilvar.db.get_messages(cid)
        roles = [m["role"] for m in msgs]
        assert roles == ["user", "assistant", "tool", "assistant", "tool", "assistant"], [(m["role"], m["content"]) for m in msgs]
        assert msgs[1]["content"] == "ILK ADIM metni." and msgs[1]["tool_calls"]
        assert msgs[3]["content"] == "IKINCI ADIM metni." and msgs[3]["tool_calls"]
        assert msgs[5]["content"].startswith("UCUNCU") and msgs[5]["meta"]["stopped"] is True
        assert msgs[2]["content"] and msgs[4]["content"]
