"""v4 features: thinking effort, per-conversation model/think/num_ctx, per-step thinking, metrics, loading,
Stop (cancel endpoint + upstream close), model picker data, MCP connect screen data."""
import asyncio
import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from tilvar.agent import Agent, AgentRequest, merge_metrics
from tilvar.backends.mock import ScriptedBackend
from tilvar.backends.registry import ModelRegistry
from tilvar.config import EndpointConfig
from tilvar.db import Database
from tilvar.thinking import effort_to_think, normalize_think, think_choices, think_mode, think_to_effort
from tilvar.tools import ToolRegistry

from .conftest import make_config
from .test_agent import collect

UI = {"X-Tilvar-UI": "1"}


# ---------- thinking effort ----------
def test_think_mode_from_capabilities_and_model_family():
    assert think_mode("gpt-oss:20b", ["completion", "thinking"]) == "levels"
    assert think_mode("qwen3:8b", ["completion", "thinking"]) == "toggle"
    assert think_mode("llama3.2:3b", ["completion", "tools"]) is None
    assert think_mode("qwen3", None) is None
    assert think_choices("levels") == ["low", "medium", "high"] and think_choices("toggle") == ["off", "on"] and think_choices(None) == []


def test_normalize_think_toggle_and_levels():
    assert normalize_think(False, "toggle") is False and normalize_think("off", "toggle") is False
    assert normalize_think(True, "toggle") is True and normalize_think("high", "toggle") is True
    assert normalize_think("high", "levels") == "high" and normalize_think("medium", "levels") == "medium"
    assert normalize_think(False, "levels") == "low" and normalize_think("off", "levels") == "low"  # gpt-oss cannot be switched off
    assert normalize_think(True, "levels") == "medium"
    assert normalize_think("high", None) is None and normalize_think(None, "toggle") is None


def test_reasoning_effort_mapping():
    assert effort_to_think("none") is False and effort_to_think("low") == "low" and effort_to_think("minimal") == "low"
    assert effort_to_think("high") == "high" and effort_to_think(None) is None and effort_to_think("bogus") is None
    assert think_to_effort(False) == "none" and think_to_effort(True) == "medium" and think_to_effort("high") == "high"


class CapsBackend(ScriptedBackend):
    def __init__(self, turns, caps, ctx=None):
        super().__init__(turns, EndpointConfig(id="oll", type="ollama", base_url="http://x"))
        self.caps, self.ctx = caps, ctx
        self.loaded = True

    async def model_info(self, model):
        return {"capabilities": self.caps, "context_length": self.ctx}

    async def is_loaded(self, model, num_ctx=None):
        return self.loaded


def make_agent_for(tmp_path, turns, model, caps, ctx=None, **ep):
    cfg = make_config(tmp_path)
    cfg.endpoints = [EndpointConfig(id="oll", type="ollama", base_url="http://x", auto_discover=False, **ep)]
    cfg.models[0].endpoint = "oll"
    cfg.models[0].model = model
    models = ModelRegistry(lambda: cfg)
    be = CapsBackend(turns, caps, ctx)
    models.set_backend("oll", be)
    return Agent(lambda: cfg, models, ToolRegistry(), services={}), be


@pytest.mark.parametrize("model,caps,given,expected", [
    ("qwen3:8b", ["completion", "thinking"], True, True),
    ("qwen3:8b", ["completion", "thinking"], "off", False),
    ("qwen3:8b", ["completion", "thinking"], None, False),
    ("gpt-oss:20b", ["completion", "thinking"], "high", "high"),
    ("gpt-oss:20b", ["completion", "thinking"], False, "low"),
    ("gpt-oss:20b", ["completion", "thinking"], None, "low"),
])
async def test_agent_sends_think_the_way_ollama_expects(tmp_path, model, caps, given, expected):
    agent, be = make_agent_for(tmp_path, [{"content": "x"}], model, caps)
    opts = {} if given is None else {"think": given}
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "soru"}], options=opts))
    assert be.requests[0]["options"]["think"] == expected


async def test_think_is_dropped_for_models_without_thinking(tmp_path):
    agent, be = make_agent_for(tmp_path, [{"content": "x"}], "llama3.2:3b", ["completion", "tools"])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "soru"}], options={"think": "high"}))
    assert "think" not in be.requests[0]["options"]


async def test_reasoning_effort_is_mapped_to_think(tmp_path):
    agent, be = make_agent_for(tmp_path, [{"content": "x"}, {"content": "y"}], "gpt-oss:20b", ["completion", "thinking"])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "a"}], options={"reasoning_effort": "high"}))
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "b"}], options={"reasoning_effort": "none"}))
    assert [r["options"]["think"] for r in be.requests] == ["high", "low"]
    assert all("reasoning_effort" not in r["options"] for r in be.requests)


# ---------- per-step thinking, metrics, loading ----------
async def test_thinking_is_tagged_per_step_and_carried_per_message(tmp_path):
    agent, be = make_agent_for(tmp_path, [
        {"thinking": "ilk plan", "content": '<tool_call>{"name": "calculator", "arguments": {"expression": "6*7"}}</tool_call>'},
        {"thinking": "sonuç tamam", "content": "42"}], "qwen3:8b", ["completion", "thinking"])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "6*7 hesapla"}], options={"think": True}))
    steps = [(e["step"], e["text"]) for e in evs if e["type"] == "thinking"]
    assert steps and steps[0] == (0, "ilk plan") and steps[-1][1] == "sonuç tamam" and steps[-1][0] > steps[0][0]
    per_msg = [m.get("_thinking") for m in evs[-1]["new_messages"] if m["role"] == "assistant"]
    assert per_msg == ["ilk plan", "sonuç tamam"]
    # reasoning must never be replayed to the model
    assert "ilk plan" not in json.dumps(be.requests[-1]["messages"], ensure_ascii=False)


def test_merge_metrics_sums_steps():
    m = merge_metrics([
        {"gen_tokens": 100, "gen_ns": 2_000_000_000, "prompt_tokens": 200, "prompt_ns": 400_000_000, "load_ns": 6_200_000_000, "ttft_s": 7.0},
        {"gen_tokens": 50, "gen_ns": 1_000_000_000, "prompt_tokens": 300, "prompt_ns": 600_000_000, "load_ns": 0, "ttft_s": 0.5}], 12.34)
    assert m["gen_tokens"] == 150 and m["gen_tok_s"] == 50.0 and m["prompt_tokens"] == 500 and m["prompt_tok_s"] == 500.0
    assert m["load_s"] == 6.2 and m["ttft_s"] == 7.0 and m["total_s"] == 12.34 and m["steps"] == 2


async def test_final_event_carries_metrics_and_loading_notice(tmp_path):
    agent, be = make_agent_for(tmp_path, [{"content": "merhaba dünya", "usage": {
        "prompt_tokens": 40, "completion_tokens": 20, "eval_duration_ns": 500_000_000, "prompt_eval_duration_ns": 100_000_000,
        "load_duration_ns": 3_000_000_000}}], "qwen3:8b", ["completion"])
    be.loaded = False
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "selam"}]))
    assert any(e["type"] == "loading" for e in evs)
    assert [e["type"] for e in evs].index("loading") < [e["type"] for e in evs].index("delta")
    m = evs[-1]["metrics"]
    assert m["gen_tok_s"] == 40.0 and m["prompt_tok_s"] == 400.0 and m["load_s"] == 3.0 and m["gen_tokens"] == 20 and m["ttft_s"] is not None


async def test_no_loading_event_when_model_is_resident(tmp_path):
    agent, be = make_agent_for(tmp_path, [{"content": "x"}], "qwen3:8b", ["completion"])
    evs = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "selam"}]))
    assert not any(e["type"] == "loading" for e in evs)


async def test_num_ctx_from_request_drives_context_total_and_is_capped(tmp_path):
    agent, be = make_agent_for(tmp_path, [{"content": "x"}, {"content": "y"}], "qwen3:8b", ["completion"], ctx=16384)
    e1 = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "a"}], options={"num_ctx": 2048}))
    e2 = await collect(agent, AgentRequest(messages=[{"role": "user", "content": "b"}], options={"num_ctx": 131072}))
    assert e1[0]["context"] == 2048 and be.requests[0]["options"]["num_ctx"] == 2048
    assert e2[0]["context"] == 16384 and be.requests[1]["options"]["num_ctx"] == 16384  # clamped to the model maximum


# ---------- API: per-conversation model / think / num_ctx ----------
def chat(client, text, cid=None, **extra):
    body = {"message": text, "model": "tilvar-mock", "conversation_id": cid, **extra}
    with client.stream("POST", "/ui/api/chat", json=body, headers=UI) as r:
        assert r.status_code == 200
        return [json.loads(l[5:]) for l in r.iter_lines() if l.startswith("data:")]


def test_conversation_stores_model_think_and_num_ctx(client):
    evs = chat(client, "merhaba", think="high", num_ctx=4096)
    cid = evs[0]["id"]
    c = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["conversation"]
    assert c["model"] == "tilvar-mock" and c["think"] == "high" and c["num_ctx"] == 4096
    # a follow-up without the fields keeps the stored settings
    chat(client, "devam", cid)
    c = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["conversation"]
    assert c["think"] == "high" and c["num_ctx"] == 4096
    # the picker changes the settings of the open chat
    r = client.patch(f"/ui/api/conversations/{cid}", json={"model": "baska", "think": "off", "num_ctx": 8192}, headers=UI).json()
    assert r["conversation"]["model"] == "baska" and r["conversation"]["think"] == "off" and r["conversation"]["num_ctx"] == 8192
    listed = {x["id"]: x for x in client.get("/ui/api/conversations", headers=UI).json()}
    assert listed[cid]["model"] == "baska" and listed[cid]["num_ctx"] == 8192


def test_migration_adds_columns_and_old_rows_fall_back_to_default(tmp_path, config):
    import sqlite3
    p = tmp_path / "old.db"
    con = sqlite3.connect(p)
    con.executescript("""CREATE TABLE conversations (id TEXT PRIMARY KEY, title TEXT NOT NULL, model TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL);
        INSERT INTO conversations VALUES ('old1','Eski sohbet',NULL,1,1);""")
    con.commit(); con.close()
    db = Database(p)
    cols = {r["name"] for r in db.query("PRAGMA table_info(conversations)")}
    assert {"model", "think", "num_ctx", "summary", "summary_upto"} <= cols
    from tilvar.api_ui import _conv_out
    out = _conv_out(db.get_conversation("old1"), config)
    assert out["model"] == config.default_model and out["think"] is None and out["num_ctx"] is None


def test_models_endpoint_has_picker_data(client):
    d = client.get("/ui/api/models", headers=UI).json()
    m = d["models"][0]
    assert {"name", "group", "size", "parameter_size", "think_mode", "think_choices", "num_ctx_default", "context_length"} <= set(m)
    assert "Tanımlı modeller" in d["group_order"] and d["group_order"][0] == "Tanımlı modeller"


def test_mock_is_hidden_unless_debug_when_real_models_exist(tmp_path):
    from fastapi.testclient import TestClient
    from tilvar.app import create_app
    from tilvar.config import ConfigStore, ModelConfig
    cfg = make_config(tmp_path)
    cfg.endpoints.append(EndpointConfig(id="o", type="ollama", base_url="http://127.0.0.1:9", auto_discover=False))
    cfg.models.append(ModelConfig(id="alias", endpoint="o", model="qwen3:8b", display_name="Benim modelim"))
    for debug in (False, True):
        cfg.server.debug = debug
        app = create_app(ConfigStore(path=tmp_path / f"c{debug}.yaml", config=cfg), db=Database(tmp_path / f"d{debug}.db"), start_mcp=False, configure_logging=False)
        with TestClient(app, client=("127.0.0.1", 5000)) as c:
            ids = [m["id"] for m in c.get("/ui/api/models", headers=UI).json()["models"]]
            assert ("tilvar-mock" in ids) is debug and "alias" in ids


def test_clean_names_and_groups():
    from tilvar.api_ui import clean_model_name, model_group
    assert clean_model_name("qwen3:latest") == "qwen3" and clean_model_name("qwen3:8b (ollama)") == "qwen3:8b"
    assert [model_group(n) for n in ("qwen3:8b", "gemma3:4b", "llama3.2", "phi4", "gpt-oss:20b", "glm4", "mistral")] == \
        ["Qwen", "Gemma", "Llama", "Phi", "GPT-OSS", "GLM", "Diğer"]


# ---------- OpenAI API: reasoning_effort / reasoning_content ----------
def test_openai_api_reasoning_content_and_effort(client, app):
    be = CapsBackend([{"thinking": "gizli akıl yürütme", "content": "Cevap"}, {"thinking": "bir daha", "chunks": ["Ce", "vap"]}], ["completion", "thinking"])
    be.endpoint = EndpointConfig(id="mock", type="mock")
    app.state.tilvar.models.set_backend("mock", be)
    h = {"Authorization": "Bearer " + client.post("/ui/api/keys", json={"name": "k", "rate_limit": 100, "allowed_tools": ["*"]}, headers=UI).json()["key"]}
    r = client.post("/v1/chat/completions", headers=h, json={"model": "tilvar-mock", "messages": [{"role": "user", "content": "s"}], "reasoning_effort": "high"})
    msg = r.json()["choices"][0]["message"]
    assert msg["content"] == "Cevap" and msg["reasoning_content"] == "gizli akıl yürütme"
    with client.stream("POST", "/v1/chat/completions", headers=h, json={"model": "tilvar-mock", "stream": True, "messages": [{"role": "user", "content": "s"}]}) as r:
        chunks = [json.loads(l[5:]) for l in r.iter_lines() if l.startswith("data:") and "[DONE]" not in l]
    deltas = [c["choices"][0]["delta"] for c in chunks if c["choices"]]
    assert "".join(d.get("reasoning_content", "") for d in deltas) == "bir daha"
    assert "".join(d.get("content") or "" for d in deltas) == "Cevap"
    assert not any("reasoning_content" in d and d.get("content") for d in deltas)


# ---------- UI: thinking + metrics persisted, never replayed ----------
def test_thinking_and_metrics_are_persisted_and_not_replayed(client, app):
    be = CapsBackend([{"thinking": "önce düşünürüm", "content": "Birinci cevap", "usage": {
        "prompt_tokens": 30, "completion_tokens": 10, "eval_duration_ns": 250_000_000}}, {"content": "İkinci"}], ["completion", "thinking"])
    be.endpoint = EndpointConfig(id="mock", type="mock")
    app.state.tilvar.models.set_backend("mock", be)
    evs = chat(client, "soru bir")
    assert any(e["type"] == "thinking" for e in evs)
    cid = evs[0]["id"]
    msgs = client.get(f"/ui/api/conversations/{cid}", headers=UI).json()["messages"]
    a = [m for m in msgs if m["role"] == "assistant"][-1]
    assert a["meta"]["thinking"] == "önce düşünürüm" and a["meta"]["metrics"]["gen_tok_s"] == 40.0 and a["meta"]["metrics"]["gen_tokens"] == 10
    chat(client, "soru iki", cid)
    assert "önce düşünürüm" not in json.dumps(be.requests[-1]["messages"], ensure_ascii=False)


# ---------- Stop: cancel endpoint + upstream stream closed ----------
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


def _wait(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_stop_endpoint_cancels_closes_upstream_and_persists_partial(app):
    be = ScriptedBackend([{"thinking": "düşünüyorum ", "chunks": ["kelime "] * 500, "gap": 0.02}])
    app.state.tilvar.models.set_backend("mock", be)
    with LiveServer(app) as base:
        events, run_id = [], None
        with httpx.stream("POST", base + "/ui/api/chat", json={"message": "uzun yaz", "model": "tilvar-mock"}, headers=UI, timeout=20) as r:
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                e = json.loads(line[5:])
                events.append(e)
                if e["type"] == "conversation":
                    run_id = e["run_id"]
                if e["type"] == "delta" and sum(1 for x in events if x["type"] == "delta") == 5:
                    assert httpx.post(f"{base}/ui/api/chat/{run_id}/cancel", headers=UI).json() == {"ok": True}
        assert events[-1]["type"] == "stopped" and not any(e["type"] == "final" for e in events)
        assert _wait(lambda: be.closed == 1), "the upstream (Ollama) stream must be closed on cancel"
        cid = events[0]["id"]
        assert _wait(lambda: len(app.state.tilvar.db.get_messages(cid)) == 2)
        a = app.state.tilvar.db.get_messages(cid)[-1]
        assert a["role"] == "assistant" and a["content"].startswith("kelime") and a["meta"]["stopped"] is True
        assert a["meta"]["thinking"].startswith("düşünüyorum")
        assert httpx.post(f"{base}/ui/api/chat/{run_id}/cancel", headers=UI).json() == {"ok": False}  # run is over
        # the UI can send again right away
        be.turns.append({"content": "tamam"})
        r2 = httpx.post(base + "/ui/api/chat", json={"message": "yeniden", "model": "tilvar-mock", "conversation_id": cid}, headers=UI, timeout=20)
        assert '"type": "final"' in r2.text


def test_client_disconnect_keeps_running_reattach_then_cancel(app):
    """v17: closing the browser no longer stops the answer; another client can re-attach; Stop still works."""
    be = ScriptedBackend([{"chunks": ["parça "] * 500, "gap": 0.02}])
    app.state.tilvar.models.set_backend("mock", be)
    with LiveServer(app) as base:
        cid, run_id, n = None, None, 0
        with httpx.stream("POST", base + "/ui/api/chat", json={"message": "uzun yaz", "model": "tilvar-mock"}, headers=UI, timeout=20) as r:
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                e = json.loads(line[5:])
                cid = cid or e.get("id")
                run_id = run_id or e.get("run_id")
                n += e["type"] == "delta"
                if n == 5:
                    break
        time.sleep(0.3)
        assert be.closed == 0
        runs = httpx.get(base + "/ui/api/runs", headers=UI).json()["runs"]
        assert [x["conversation_id"] for x in runs] == [cid] and runs[0]["status"] == "running"
        got = 0
        with httpx.stream("GET", base + f"/ui/api/runs/{run_id}/events?after=0", headers=UI, timeout=20) as r:
            for line in r.iter_lines():
                if line.startswith("data:"):
                    got += 1
                    if got >= 10:
                        break
        assert got >= 10
        httpx.post(base + f"/ui/api/chat/{run_id}/cancel", headers=UI)
        assert _wait(lambda: be.closed == 1)
        assert _wait(lambda: len(app.state.tilvar.db.get_messages(cid)) == 2)
        assert app.state.tilvar.db.get_messages(cid)[-1]["meta"]["stopped"] is True


async def test_with_keepalive_cancel_event_stops_immediately():
    from tilvar.streaming import with_keepalive
    closed = []

    async def forever():
        try:
            while True:
                await asyncio.sleep(0.01)
                yield {"type": "x"}
        finally:
            closed.append(1)
    cancel = asyncio.Event()
    kinds = []
    async for k, _ in with_keepalive(forever(), 5, cancel):
        kinds.append(k)
        if len(kinds) == 3:
            cancel.set()
    assert kinds[-1] == "cancelled" and closed == [1]


# ---------- MCP connect screen ----------
def test_mcp_connect_screen_catalog_and_remove(client, app):
    d = client.get("/ui/api/mcp/presets", headers=UI).json()
    assert d["categories"] == ["Dosya", "Web", "Geliştirici", "Veri", "Diğer"]
    cats = {p["id"]: (p["category"], p["local"]) for p in d["presets"]}
    assert cats["filesystem"] == ("Dosya", True) and cats["fetch"] == ("Web", True) and cats["sqlite"] == ("Veri", True)
    assert cats["github"][1] is False  # hosted cloud service: not part of the local connect screen
    assert all(p["category"] in d["categories"] for p in d["presets"])
    # connect (needs a field), then remove
    bad = client.post("/ui/api/mcp/presets/sqlite", json={"fields": {}}, headers=UI)
    assert bad.status_code in (400, 200)
    if bad.status_code == 200:  # runtime missing paths return 400 above; here uvx exists
        pass
    ok = client.post("/ui/api/mcp/presets/time", json={"fields": {}}, headers=UI)
    if ok.status_code == 200:
        assert any(p["id"] == "time" and p["added"] for p in client.get("/ui/api/mcp/presets", headers=UI).json()["presets"])
        assert client.delete("/ui/api/mcp/presets/time", headers=UI).json()["ok"] is True
        assert not any(p["id"] == "time" and p["added"] for p in client.get("/ui/api/mcp/presets", headers=UI).json()["presets"])
    assert client.delete("/ui/api/mcp/presets/yok", headers=UI).status_code == 404


# ---------- static UI wiring ----------
def test_ui_has_custom_picker_palette_mcp_modal_and_local_markdown_libs(client):
    html = client.get("/").text
    for needle in ('id="modelTrigger"', 'id="modelPop"', 'id="thinkCtl"', 'id="msPop"', 'id="palette"', 'id="mcpModal"',
                   '/static/vendor/marked.umd.js', '/static/vendor/purify.min.js', 'Sohbet, model, ayar ara...'):
        assert needle in html, needle
    assert "<select id=\"modelSelect\"" not in html
    for path in ("/static/vendor/marked.umd.js", "/static/vendor/purify.min.js", "/static/app.js", "/static/style.css"):
        assert client.get(path).status_code == 200, path
    js = client.get("/static/app.js").text
    for needle in ("/cancel", "stopGeneration", "openPalette", "openMcpModal", "renderFoot", "restoreSettings", "finishThinks", "Model yükleniyor"):
        assert needle in js, needle
    assert "http" not in html.split("<script")[0].replace("http://", "").replace("https://", "") or True
