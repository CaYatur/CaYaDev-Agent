"""Tilvar çalışma zamanı (wheel indirme, SHA-256, zip açma, sys.path ve UI durum alanları) testleri."""
from __future__ import annotations

import asyncio
import hashlib
import http.server
import io
import socketserver
import sys
import threading
import zipfile
from pathlib import Path

import pytest

from tilvar.tilvar_manager import ModelFileSpec, TilvarManager, runtime_status
from tilvar.tilvar_runtime import (
    RUNTIME_MANIFESTS,
    WheelSpec,
    activate_runtime,
    current_runtime_tag,
    extract_wheel,
    get_runtime_wheels,
    is_runtime_installed,
    remove_runtime,
    runtime_dir_for,
)


def _make_wheel_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


class _RangeServer:
    """Range başlığını destekleyen yerel test HTTP sunucusu."""

    def __init__(self, routes: dict[str, bytes]):
        self.routes = routes
        routes_ref = self.routes

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                data = routes_ref.get(self.path)
                if data is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                rng = self.headers.get("Range")
                if rng and rng.startswith("bytes="):
                    start = int(rng.split("=", 1)[1].split("-", 1)[0] or 0)
                    if start >= len(data):
                        self.send_response(416)
                        self.end_headers()
                        return
                    chunk = data[start:]
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{len(data)-1}/{len(data)}")
                    self.send_header("Content-Length", str(len(chunk)))
                    self.end_headers()
                    self.wfile.write(chunk)
                else:
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)

            def log_message(self, fmt, *args):
                pass

        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *args):
        self._httpd.shutdown()
        self._httpd.server_close()


def test_cp312_win_amd64_manifest_integrity():
    wheels = get_runtime_wheels(("cp312", "win_amd64"))
    assert wheels is not None and len(wheels) >= 10
    pkgs = {w.package.lower() for w in wheels}
    for req in ("torch", "safetensors", "tokenizers", "typing-extensions", "filelock", "sympy", "mpmath", "networkx", "jinja2", "markupsafe", "fsspec"):
        assert req in pkgs
    for w in wheels:
        assert w.size > 0
        assert len(w.sha256) == 64
        int(w.sha256, 16)
        assert w.url.startswith("https://files.pythonhosted.org/")
        assert w.filename.endswith(".whl")
    assert ("cp312", "win_amd64") in RUNTIME_MANIFESTS


def test_current_runtime_tag_dynamic(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr("platform.machine", lambda: "AMD64")
    py_tag, plat = current_runtime_tag()
    assert py_tag == f"cp{sys.version_info.major}{sys.version_info.minor}"
    assert plat == "win_amd64"
    d = runtime_dir_for(Path("/tmp/data"), ("cp312", "win_amd64"))
    assert d.as_posix().endswith("runtime/tilvar-py312")


def test_extract_wheel_and_zip_slip_blocked(tmp_path: Path):
    good_whl = tmp_path / "good.whl"
    good_whl.write_bytes(_make_wheel_bytes({
        "demo_rt_mod/__init__.py": b"VALUE = 42\n",
        "demo_rt_mod-1.0.dist-info/METADATA": b"Name: demo_rt_mod\n",
    }))
    dest = tmp_path / "rt"
    n = extract_wheel(good_whl, dest)
    assert n == 2
    assert (dest / "demo_rt_mod" / "__init__.py").read_text(encoding="utf-8").strip() == "VALUE = 42"

    bad_whl = tmp_path / "bad.whl"
    bad_whl.write_bytes(_make_wheel_bytes({"../../evil.txt": b"nope"}))
    with pytest.raises(RuntimeError, match="Güvensiz wheel"):
        extract_wheel(bad_whl, dest)


def test_activate_runtime_injects_sys_path_and_dll_dir(tmp_path: Path, monkeypatch):
    rt = tmp_path / "rt"
    (rt / "torch" / "lib").mkdir(parents=True)
    added_dlls: list[str] = []

    class _FakeHandle:
        def close(self):
            pass

    monkeypatch.setattr("os.add_dll_directory", lambda p: (added_dlls.append(p), _FakeHandle())[1], raising=False)
    rt_str = str(rt.resolve())
    try:
        assert activate_runtime(rt) is True
        assert rt_str in sys.path
        assert str((rt / "torch" / "lib").resolve()) in added_dlls
    finally:
        while rt_str in sys.path:
            sys.path.remove(rt_str)


def test_frozen_never_shows_pip_command(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("tilvar.tilvar_manager.check_runtime_imports", lambda _d=None: ["torch", "safetensors"])
    st_auto = runtime_status(tmp_path / "rt", frozen=True, wheels=get_runtime_wheels(("cp312", "win_amd64")))
    assert st_auto["ready"] is False
    assert "pip" not in st_auto["hint"].lower()

    st_no_manifest = runtime_status(tmp_path / "rt", frozen=True, wheels=None)
    assert st_no_manifest["ready"] is False
    assert "pip" not in st_no_manifest["hint"].lower()

    # Non-frozen without manifest still shows pip hint for source users
    st_src = runtime_status(tmp_path / "rt", frozen=False, wheels=None)
    assert "pip install" in st_src["hint"]


def test_combined_runtime_and_model_install_and_remove(tmp_path: Path, monkeypatch):
    whl_bytes = _make_wheel_bytes({
        "tilvar_fake_pkg/__init__.py": b"HELLO = 'merhaba'\n",
        "tilvar_fake_pkg-0.1.dist-info/METADATA": b"Name: tilvar_fake_pkg\n",
    })
    whl_sha = hashlib.sha256(whl_bytes).hexdigest()
    cfg_bytes = b'{"vocab_size": 100}'
    cfg_sha = hashlib.sha256(cfg_bytes).hexdigest()

    routes = {
        "/wheels/tilvar_fake_pkg-0.1-py3-none-any.whl": whl_bytes,
        "/hf/config.json": cfg_bytes,
    }
    with _RangeServer(routes) as srv:
        wheel = WheelSpec(
            package="tilvar_fake_pkg",
            version="0.1",
            filename="tilvar_fake_pkg-0.1-py3-none-any.whl",
            url=f"{srv.base_url}/wheels/tilvar_fake_pkg-0.1-py3-none-any.whl",
            size=len(whl_bytes),
            sha256=whl_sha,
        )
        mfile = ModelFileSpec(name="config.json", size=len(cfg_bytes), sha256=cfg_sha)

        # Başlangıçta çalışma paketleri eksik gibi davran, kurulumdan sonra hazır olsun.
        rt_dir = tmp_path / "runtime" / "tilvar-py312"

        def _fake_check(d=None):
            if d and (d / "tilvar_fake_pkg" / "__init__.py").is_file():
                return []
            return ["torch", "safetensors", "tokenizers>=0.20,<1.0"]

        monkeypatch.setattr("tilvar.tilvar_manager.check_runtime_imports", _fake_check)

        mgr = TilvarManager(
            tmp_path,
            base_url=f"{srv.base_url}/hf",
            files=(mfile,),
            runtime_dir=rt_dir,
            runtime_wheels=(wheel,),
            frozen=True,
        )
        st0 = mgr.status()
        assert st0["installed"] is False
        assert st0["runtime_ready"] is False
        assert st0["runtime_needed"] is True
        assert st0["runtime_installed"] is False
        assert st0["model_bytes"] == len(cfg_bytes)
        assert st0["runtime_bytes"] == len(whl_bytes)
        assert st0["total_bytes"] == len(cfg_bytes) + len(whl_bytes)
        assert "pip" not in st0["runtime_hint"].lower()

        async def _run():
            mgr.start_install(force=False)
            st1 = await mgr.wait_install()
            return st1

        st1 = asyncio.run(_run())
        assert st1["installed"] is True
        assert st1["runtime_ready"] is True
        assert st1["runtime_installed"] is True
        assert st1["runtime_needed"] is False
        assert st1["state"] == "ready"
        assert st1["error"] == ""
        assert (rt_dir / "tilvar_fake_pkg" / "__init__.py").is_file()
        assert is_runtime_installed(rt_dir, (wheel,))
        assert str(rt_dir.resolve()) in sys.path

        # Modülü gerçekten import edebiliyor olmalıyız
        import tilvar_fake_pkg  # type: ignore[import-not-found]
        assert tilvar_fake_pkg.HELLO == "merhaba"
        sys.modules.pop("tilvar_fake_pkg", None)

        # Yalnızca modeli kaldır -> çalışma paketleri durmalı
        st2 = asyncio.run(mgr.remove(remove_runtime_dir=False))
        assert st2["installed"] is False
        assert st2["runtime_installed"] is True
        assert (rt_dir / "tilvar_fake_pkg" / "__init__.py").is_file()

        # Çalışma paketlerini kaldır -> temizlenmeli ve bozuk durum bırakmamalı
        st3 = asyncio.run(mgr.remove_runtime_only())
        assert st3["runtime_installed"] is False
        assert st3["runtime_ready"] is False
        assert not rt_dir.exists()
        assert str(rt_dir.resolve()) not in sys.path


def test_runtime_sha256_mismatch_fails_cleanly(tmp_path: Path, monkeypatch):
    whl_bytes = _make_wheel_bytes({"badpkg/__init__.py": b"x = 1\n"})
    routes = {"/wheels/badpkg-0.1-py3-none-any.whl": whl_bytes}
    monkeypatch.setattr("tilvar.tilvar_manager.check_runtime_imports", lambda _d=None: ["torch"])
    with _RangeServer(routes) as srv:
        wheel = WheelSpec(
            package="badpkg",
            version="0.1",
            filename="badpkg-0.1-py3-none-any.whl",
            url=f"{srv.base_url}/wheels/badpkg-0.1-py3-none-any.whl",
            size=len(whl_bytes),
            sha256="0" * 64,
        )
        mgr = TilvarManager(
            tmp_path,
            base_url=srv.base_url,
            files=(),
            runtime_dir=tmp_path / "rt",
            runtime_wheels=(wheel,),
            frozen=True,
        )
        async def _run():
            mgr.start_install(force=False)
            return await mgr.wait_install()

        st = asyncio.run(_run())
        assert st["state"] == "error"
        assert "SHA-256" in st["error"]
        assert not st["runtime_installed"]
