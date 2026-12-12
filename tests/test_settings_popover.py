
from tilvar.backends.ollama import kv_bytes_per_token_from_show


def test_kv_estimate_plain_gqa():
    d = {"model_info": {"general.architecture": "llama", "llama.block_count": 32, "llama.attention.head_count": 32,
                        "llama.attention.head_count_kv": 8, "llama.embedding_length": 4096}}
    assert kv_bytes_per_token_from_show(d) == 32 * 8 * (128 + 128) * 2


def test_kv_estimate_hybrid_counts_only_full_attention_layers():
    d = {"model_info": {"general.architecture": "qwen35", "qwen35.block_count": 32, "qwen35.attention.head_count": 16,
                        "qwen35.attention.head_count_kv": 4, "qwen35.attention.key_length": 256, "qwen35.attention.value_length": 256,
                        "qwen35.attention.recurrent_layers": [True, True, True, False] * 8}}
    assert kv_bytes_per_token_from_show(d) == 32768


def test_kv_estimate_unknown_layouts_return_none():
    assert kv_bytes_per_token_from_show({}) is None
    gptoss = {"model_info": {"general.architecture": "gptoss", "gptoss.block_count": 24, "gptoss.attention.head_count": 64,
                             "gptoss.attention.head_count_kv": 8, "gptoss.attention.key_length": 64,
                             "gptoss.attention.value_length": 64, "gptoss.attention.sliding_window": 128}}
    assert kv_bytes_per_token_from_show(gptoss) is None
    shared = {"model_info": {"general.architecture": "g", "g.block_count": 4, "g.attention.head_count": 4,
                             "g.embedding_length": 64, "g.attention.shared_kv_layers": 2}}
    assert kv_bytes_per_token_from_show(shared) is None


def test_models_payload_and_loaded_endpoint(client):
    d = client.get("/ui/api/models", headers={"X-Tilvar-UI": "1"}).json()
    assert all("kv_bytes_per_token" in m for m in d["models"])
    r = client.get("/ui/api/loaded", headers={"X-Tilvar-UI": "1"})
    assert r.status_code == 200 and isinstance(r.json()["models"], list)


def test_settings_popover_markup(client):
    js = client.get("/static/app.js").text
    for needle in ("ctxSteps", "kvText", "reloadNote", "msClose", "Model üst sınırı", "/loaded"):
        assert needle in js, needle
    css = client.get("/static/style.css").text
    assert ".ctx-ticks" in css and "settings-pop" in css
