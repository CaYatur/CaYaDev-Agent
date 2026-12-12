import asyncio
import os
import sys
from pathlib import Path

import pytest

from tilvar.project_fs import Sandbox, SandboxError, restore_backup


@pytest.fixture
def proj(tmp_path):
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    (root / "src" / "main.py").write_bytes(b"\xef\xbb\xbf" + "x = 1\r\ny = 1\r\nz = 2\r\n".encode())
    (root / ".env").write_text("SECRET=1")
    (root / ".env.local").write_text("SECRET=2")
    (root / "cert.pem").write_text("-----")
    (root / "id_rsa").write_text("key")
    (tmp_path / "outside.txt").write_text("outside")
    return root


ESCAPES = ["../outside.txt", "..\\outside.txt", "src/../../outside.txt", "/etc/passwd", "C:\\Windows\\win.ini",
           "D:/other", "C:foo", "\\\\server\\share\\x", "//server/share/x", "src/main.py:stream", "\\\\?\\C:\\x"]


@pytest.mark.parametrize("p", ESCAPES)
def test_sandbox_escape_rejected(proj, p):
    sb = Sandbox(proj)
    with pytest.raises(SandboxError):
        sb.resolve(p)
    with pytest.raises(SandboxError):
        sb.read_file(p)


def test_symlink_escape_rejected(proj, tmp_path):
    link = proj / "link.txt"
    dlink = proj / "outdir"
    try:
        os.symlink(tmp_path / "outside.txt", link)
        os.symlink(tmp_path, dlink, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink not permitted")
    sb = Sandbox(proj)
    with pytest.raises(SandboxError):
        sb.read_file("link.txt")
    with pytest.raises(SandboxError):
        sb.read_file("outdir/outside.txt")
    with pytest.raises(SandboxError):
        sb.write_file("outdir/new.txt", "x", "c1", tmp_path / "bk")
    assert not (tmp_path / "new.txt").exists()
    assert "link.txt" not in sb.list_dir(".", 2)


@pytest.mark.skipif(os.name != "nt", reason="junctions are Windows only")
def test_junction_escape_rejected(proj, tmp_path):
    import subprocess
    subprocess.run(["cmd", "/c", "mklink", "/J", str(proj / "junc"), str(tmp_path)], check=True, capture_output=True)
    sb = Sandbox(proj)
    with pytest.raises(SandboxError):
        sb.read_file("junc/outside.txt")


def test_inside_paths_ok(proj):
    sb = Sandbox(proj)
    assert sb.resolve("src/main.py").name == "main.py"
    assert sb.resolve("./src/../src/main.py".replace("../", "")).name == "main.py"
    assert "x = 1" in sb.read_file("src/main.py")


@pytest.mark.parametrize("p", [".env", ".env.local", "cert.pem", "id_rsa"])
def test_denylist(proj, p, tmp_path):
    sb = Sandbox(proj)
    with pytest.raises(SandboxError):
        sb.read_file(p)
    with pytest.raises(SandboxError):
        sb.write_file(p, "x", "c1", tmp_path / "bk")
    res = sb.search_files(query="SECRET")
    assert p not in res or "SECRET" not in res
    assert "SECRET=1" not in res


def test_app_config_denylist(tmp_path):
    root = tmp_path / "app"
    root.mkdir()
    cfg = root / "config.yaml"
    cfg.write_text("a: 1")
    sb = Sandbox(root, app_config_path=cfg)
    with pytest.raises(SandboxError):
        sb.read_file("config.yaml")
    (root / "data").mkdir()
    (root / "data" / "x.txt").write_text("db")
    sb2 = Sandbox(root, data_dir=root / "data")
    with pytest.raises(SandboxError):
        sb2.read_file("data/x.txt")


def test_edit_uniqueness_and_preserve_bom_crlf(proj, tmp_path):
    sb = Sandbox(proj)
    bk = tmp_path / "bk"
    with pytest.raises(SandboxError, match="benzersiz"):
        sb.edit_file("src/main.py", "= 1", "= 5", "c1", bk)
    with pytest.raises(SandboxError, match="bulunamadı"):
        sb.edit_file("src/main.py", "nope", "x", "c1", bk)
    r = sb.edit_file("src/main.py", "z = 2", "z = 3", "c1", bk)
    raw = (proj / "src" / "main.py").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert b"z = 3\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")
    assert "-z = 2" in r["change"]["diff"] and "+z = 3" in r["change"]["diff"]
    sb.edit_file("src/main.py", "= 1", "= 7", "c1", bk, replace_all=True)
    assert (proj / "src" / "main.py").read_bytes().count(b"= 7") == 2


def test_backup_and_undo(proj, tmp_path):
    sb = Sandbox(proj)
    bk = tmp_path / "bk"
    original = (proj / "src" / "main.py").read_bytes()
    r = sb.edit_file("src/main.py", "z = 2", "z = 9", "conv1", bk)
    bid = r["change"]["backup"]
    assert (bk / bid / "src" / "main.py").read_bytes() == original
    assert (proj / "src" / "main.py").read_bytes() != original
    restore_backup(bk, bid, str(proj))
    assert (proj / "src" / "main.py").read_bytes() == original
    # new file: undo removes it
    r2 = sb.write_file("new/hello.txt", "selam\n", "conv1", bk)
    assert (proj / "new" / "hello.txt").read_text() == "selam\n"
    restore_backup(bk, r2["change"]["backup"], str(proj))
    assert not (proj / "new" / "hello.txt").exists()
    with pytest.raises(SandboxError):
        restore_backup(bk, "../x", str(proj))
    with pytest.raises(SandboxError):
        restore_backup(bk, bid, str(tmp_path))


def test_list_ignores_and_binary(proj):
    (proj / "node_modules").mkdir()
    (proj / "node_modules" / "a.js").write_text("hidden_marker")
    (proj / "img.bin").write_bytes(b"\x89PNG\x00\x00")
    sb = Sandbox(proj)
    out = sb.list_dir(".", 3)
    assert "node_modules/ (içerik atlandı)" in out and "hidden_marker" not in out
    with pytest.raises(SandboxError):
        sb.read_file("img.bin")
    assert "main.py" in sb.search_files(glob="*.py")
    assert "src/main.py:3" in sb.search_files(query="z = 2")


def test_tools_not_registered_globally():
    from tilvar.tools import ToolRegistry
    from tilvar.tools.project_files import FILE_TOOL_NAMES
    reg = ToolRegistry()
    assert not (set(FILE_TOOL_NAMES) & set(reg.all()))
