"""Tests for TilvarManager (download, Range resume, cancel, SHA-256, remove) and /ui/api/tilvar/*."""
from __future__ import annotations

import asyncio
import hashlib
import http.server
import socketserver
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tilvar.app import create_app
from tilvar.backends.tilvar_local import TilvarLocalBackend
from tilvar.config import AppConfig, ConfigStore, EndpointConfig, SecuritySettings, ServerSettings
from tilvar.db import Database
from tilvar.tilvar_manager import ModelFileSpec, TilvarManager
from tilvar.types import BackendError


def _make_server(files: dict[str, bytes], slow_delay: float = 0.0):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            name = self.path.lstrip("/")
            data = files.get(name)
            if data is None:
                self.send_response(404)
                self.end_headers()
                return
            rng = self.headers.get("Range", "")
            start = 0
            if rng.startswith("bytes="):
                spec = rng[6:].split(",")[0].strip()
                s_part = spec.split("-")[0].strip()
                if s_part:
                    start = int(s_part)
                if start >= len(data):
                    self.send_response(416)
                    self.end_headers()
                    return
                body = data[start:]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{len(data)-1}/{len(data)}")
            else:
                body = data
                self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            step = 1024
            for i in range(0, len(body), step):
                if slow_delay:
                    import time
                    time.sleep(slow_delay)
                try:
                    self.wfile.write(body[i:i + step])
                    self.wfile.flush()
                except BrokenPipeError:
                    return

    srv = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{port}"


def _specs(files: dict[str, bytes]) -> tuple[ModelFileSpec, ...]:
    return tuple(
        ModelFileSpec(name=k, size=len(v), sha256=hashlib.sha256(v).hexdigest())
        for k, v in files.items()
    )


def test_manager_install_resume_verify_remove(tmp_path: Path):
    payloads = {
        "config.json": b'{"vocab_size": 49152}',
        "tokenizer.json": b"tok-" * 1000,
        "model.safetensors": b"weights-" * 4000,
    }
    specs = _specs(payloads)
    srv, url = _make_server(payloads)
    changed = []
    unloaded = []
    try:
        mgr = TilvarManager(
            tmp_path,
            base_url=url,
            files=specs,
            on_change=lambda: changed.append(1),
            on_unload=lambda: unloaded.append(1),
        )
        assert not mgr.is_installed()

        # Pre-seed a partial .part file to verify HTTP Range resume
        mgr.model_dir.mkdir(parents=True, exist_ok=True)
        (mgr.model_dir / "model.safetensors.part").write_bytes(payloads["model.safetensors"][:5000])

        async def _run():
            mgr.start_install()
            st = await mgr.wait_install()
            assert st["installed"] is True
            assert st["state"] == "ready"
            assert st["percent"] == 100.0
            assert mgr.is_installed()
            assert len(changed) == 1

            st2 = await mgr.remove()
            assert st2["installed"] is False
            assert st2["state"] == "idle"
            assert not mgr.model_dir.exists()
            assert len(unloaded) == 1
            assert len(changed) == 2

        asyncio.run(_run())
    finally:
        srv.shutdown()


def test_manager_sha256_mismatch_fails_cleanly(tmp_path: Path):
    payloads = {"config.json": b"corrupted-bytes"}
    bad_spec = (ModelFileSpec(name="config.json", size=len(payloads["config.json"]), sha256="0" * 64),)
    srv, url = _make_server(payloads)
    try:
        mgr = TilvarManager(tmp_path, base_url=url, files=bad_spec)

        async def _run():
            mgr.start_install()
            st = await mgr.wait_install()
            assert st["installed"] is False
            assert st["state"] == "error"
            assert "SHA-256" in st["error"]
            assert not (mgr.model_dir / "config.json.part").exists()

        asyncio.run(_run())
    finally:
        srv.shutdown()


def test_ui_tilvar_endpoints_and_model_visibility(tmp_path: Path):
    payloads = {
        "config.json": b'{"vocab_size": 49152}',
        "tokenizer.json": b"tok-" * 500,
        "model.safetensors": b"wt-" * 500,
    }
    specs = _specs(payloads)
    srv, url = _make_server(payloads)
    try:
        cfg = AppConfig(
            server=ServerSettings(data_dir=str(tmp_path / "data")),
            security=SecuritySettings(require_api_key=False),
            default_model="tilvar",
            endpoints=[EndpointConfig(id="mock", type="mock", base_url="", auto_discover=False)],
        )
        store = ConfigStore(path=tmp_path / "config.yaml", config=cfg)
        db = Database(tmp_path / "test.db")
        app = create_app(store=store, db=db, start_mcp=False, configure_logging=False)
        # Point TilvarManager at local test HTTP server
        app.state.tilvar.tilvar_manager.base_url = url
        app.state.tilvar.tilvar_manager.files = specs
        app.state.tilvar.tilvar_manager.total_bytes = sum(s.size for s in specs)

        H = {"X-Tilvar-UI": "1"}
        with TestClient(app, client=("127.0.0.1", 50000)) as client:
            # Before install: tilvar status is present, model not in /v1/models
            m0 = client.get("/ui/api/models", headers=H).json()
            assert m0["tilvar"]["installed"] is False
            assert all(x["id"] != "tilvar" for x in m0["models"])
            v0 = client.get("/v1/models").json()
            assert all(x["id"] != "tilvar" for x in v0["data"])

            # Trigger install via UI API
            r = client.post("/ui/api/tilvar/install", headers=H, json={})
            assert r.status_code == 200
            import time
            for _ in range(100):
                st = client.get("/ui/api/tilvar/status", headers=H).json()
                if not st["installing"]:
                    break
                time.sleep(0.05)
            assert st["installed"] is True

            # After install: appears in both /ui/api/models (CaYaDev group) and /v1/models
            m1 = client.get("/ui/api/models?refresh=true", headers=H).json()
            assert m1["tilvar"]["installed"] is True
            tv_rows = [x for x in m1["models"] if x["id"] == "tilvar"]
            assert len(tv_rows) == 1
            assert tv_rows[0]["group"] == "CaYaDev"
            assert tv_rows[0]["tools"] is True
            assert tv_rows[0]["thinking"] is True

            v1 = client.get("/v1/models").json()
            assert any(x["id"] == "tilvar" for x in v1["data"])

            # Set default
            rd = client.post("/ui/api/tilvar/default", headers=H)
            assert rd.status_code == 200
            assert app.state.tilvar.config.default_model == "tilvar"

            # Remove
            rdel = client.delete("/ui/api/tilvar", headers=H)
            assert rdel.status_code == 200
            assert rdel.json()["installed"] is False
            m2 = client.get("/ui/api/models?refresh=true", headers=H).json()
            assert all(x["id"] != "tilvar" for x in m2["models"])
    finally:
        srv.shutdown()


def test_local_backend_errors_clearly_when_not_installed(tmp_path: Path):
    ep = EndpointConfig(id="tilvar-local", type="tilvar_local", base_url=str(tmp_path / "missing"))
    be = TilvarLocalBackend(ep)

    async def _run():
        assert await be.list_models() == []
        with pytest.raises(BackendError) as ei:
            async for _ in be.stream_chat("tilvar", [{"role": "user", "content": "Merhaba"}], None, {}):
                pass
        assert ei.value.status == 503
        assert "Tilvar modelini indir" in str(ei.value)

    asyncio.run(_run())
