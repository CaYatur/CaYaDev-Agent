"""CaYaDev Tilvar yerel çalışma zamanı (PyTorch CPU + safetensors + tokenizers) tekerlek yöneticisi.

Paketlenmiş Windows .exe sürümünde (veya çalışma paketleri eksik ortamlarda) pip/terminal
gerektirmeden sabitlenmiş PyPI wheel dosyalarını indirir, SHA-256 ile doğrular, uygulama veri
klasörüne açar ve sys.path / DLL arama yoluna ekler.
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import logging
import os
import platform
import shutil
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger("tilvar.runtime")

# Windows os.add_dll_directory tutamaçları GC ile serbest bırakılırsa yol kaldırılır; burada tutulur.
_DLL_DIR_HANDLES: list[Any] = []
_ADDED_DLL_DIRS: set[str] = set()

RUNTIME_MARKER = ".runtime.json"


@dataclass(frozen=True)
class WheelSpec:
    package: str
    version: str
    filename: str
    url: str
    size: int
    sha256: str


# Sabitlenmiş, SHA-256 doğrulamalı PyPI wheel listeleri (cp312 / win_amd64 — CPU-only PyTorch).
# PyPI Windows torch wheel'i zaten CPU-only derlemedir.
_CP312_WIN_AMD64_WHEELS: tuple[WheelSpec, ...] = (
    WheelSpec(
        package="torch",
        version="2.16.0",
        filename="torch-2.16.0-cp312-cp312-win_amd64.whl",
        url="https://files.pythonhosted.org/packages/42/8d/a341a018b7f9d8ec5b67ae629936ace318968cd58b7cd0687388ca8adec0/torch-2.16.0-cp312-cp312-win_amd64.whl",
        size=132153894,
        sha256="72066914976cd55cb3a56e4f82674f01683fcfb1e53d3403565ee5720b93d893",
    ),
    WheelSpec(
        package="safetensors",
        version="0.8.0",
        filename="safetensors-0.8.0-cp310-abi3-win_amd64.whl",
        url="https://files.pythonhosted.org/packages/1b/6d/3fba214c1e5e0f69991677ec3bc17023f0421776975e1de0c682dca475e2/safetensors-0.8.0-cp310-abi3-win_amd64.whl",
        size=355540,
        sha256="096ec1a98435df7beb08853bb5aa9081a84f23d0adc67ed1a0a10550f608373f",
    ),
    WheelSpec(
        package="tokenizers",
        version="0.23.3",
        filename="tokenizers-0.23.3-cp310-abi3-win_amd64.whl",
        url="https://files.pythonhosted.org/packages/d1/6c/24f074c9a0efb98e61b20aafe6b2641922d5db24e447d5d6daffd9e17555/tokenizers-0.23.3-cp310-abi3-win_amd64.whl",
        size=2872101,
        sha256="1f0823bb00c5fdc98e487354d54dd55a03848d61a1a0bf29a68c77f24f3b26c3",
    ),
    WheelSpec(
        package="typing-extensions",
        version="4.16.0",
        filename="typing_extensions-4.16.0-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl",
        size=45571,
        sha256="481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8",
    ),
    WheelSpec(
        package="filelock",
        version="4.7.0",
        filename="filelock-4.7.0-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/98/67/9a25620cfe8714d1cbc824dfa137726f51c3f96907d03481d59dc4b9a826/filelock-4.7.0-py3-none-any.whl",
        size=250968,
        sha256="4683ff145006a0a568ae9ebcacedab5b7c36974ff1852beb8d24eb543b68769b",
    ),
    WheelSpec(
        package="sympy",
        version="1.14.0",
        filename="sympy-1.14.0-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/a2/09/77d55d46fd61b4a135c444fc97158ef34a095e5681d0a6c10b75bf356191/sympy-1.14.0-py3-none-any.whl",
        size=6299353,
        sha256="e091cc3e99d2141a0ba2847328f5479b05d94a6635cb96148ccb3f34671bd8f5",
    ),
    WheelSpec(
        package="mpmath",
        version="1.3.0",
        filename="mpmath-1.3.0-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/43/e3/7d92a15f894aa0c9c4b49b8ee9ac9850d6e63b03c9c32c0367a13ae62209/mpmath-1.3.0-py3-none-any.whl",
        size=536198,
        sha256="a0b2b9fe80bbcd81a6647ff13108738cfb482d481d826cc0e02f5b35e5c88d2c",
    ),
    WheelSpec(
        package="networkx",
        version="3.7",
        filename="networkx-3.7-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/7e/cd/fe58041e9011f307c490e3e17dd48cc516448f7c698a3f2d9d9d65d7e6a8/networkx-3.7-py3-none-any.whl",
        size=2142205,
        sha256="e3fd2c13a7814cee3746340d8d7f8598a67f16a58bf47fb7f8793fab6efca1b0",
    ),
    WheelSpec(
        package="jinja2",
        version="3.1.6",
        filename="jinja2-3.1.6-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/jinja2-3.1.6-py3-none-any.whl",
        size=134899,
        sha256="85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67",
    ),
    WheelSpec(
        package="MarkupSafe",
        version="3.0.4",
        filename="markupsafe-3.0.4-cp312-cp312-win_amd64.whl",
        url="https://files.pythonhosted.org/packages/3f/bf/62495e180b7000aaf30000fff849e933f74264638057176cf46852500adc/markupsafe-3.0.4-cp312-cp312-win_amd64.whl",
        size=14303,
        sha256="11935df9bf455ed0c04eb87bcd720f02b1fe5e02128a9430f23aed6f93336fc7",
    ),
    WheelSpec(
        package="fsspec",
        version="2026.9.0",
        filename="fsspec-2026.9.0-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/6c/c0/a98505f18594f1bce828bb159cec0fcf9860562f1a2c85913409fc8f3d9e/fsspec-2026.9.0-py3-none-any.whl",
        size=221738,
        sha256="8dd6e646e99ea382bd85f97a45e6b526a442d79423a7dc673f1e2756d05fcb5f",
    ),
    WheelSpec(
        package="setuptools",
        version="84.2.1",
        filename="setuptools-84.2.1-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/ef/55/6dc6d6bb953bdfc52519a0059592c52b6e3b8ad51cf8256dffceb55b0610/setuptools-84.2.1-py3-none-any.whl",
        size=876263,
        sha256="ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2",
    ),
    WheelSpec(
        package="packaging",
        version="26.4",
        filename="packaging-26.4-py3-none-any.whl",
        url="https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl",
        size=140049,
        sha256="81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2",
    ),
)

RUNTIME_MANIFESTS: dict[tuple[str, str], tuple[WheelSpec, ...]] = {
    ("cp312", "win_amd64"): _CP312_WIN_AMD64_WHEELS,
}


def is_frozen() -> bool:
    """PyInstaller ile paketlenmiş exe içinde çalışıp çalışmadığını döndürür."""
    return bool(getattr(sys, "frozen", False))


def current_runtime_tag() -> tuple[str, str]:
    """Çalışan Python yorumlayıcısının (py_tag, plat_tag) ikilisini hesaplar."""
    py_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    mach = (platform.machine() or "").lower()
    if sys.platform == "win32":
        if mach in ("amd64", "x86_64", "x64"):
            plat = "win_amd64"
        elif mach in ("arm64", "aarch64"):
            plat = "win_arm64"
        else:
            plat = "win32"
    elif sys.platform == "darwin":
        plat = "macosx_arm64" if mach in ("arm64", "aarch64") else "macosx_x86_64"
    else:
        plat = f"linux_{mach or 'x86_64'}"
    return py_tag, plat


def get_runtime_wheels(tag: tuple[str, str] | None = None) -> tuple[WheelSpec, ...] | None:
    """Verilen (veya mevcut) yorumlayıcı etiketi için sabitlenmiş wheel manifestini döndürür."""
    t = tag or current_runtime_tag()
    return RUNTIME_MANIFESTS.get(t)


def runtime_dir_for(data_dir: Path, tag: tuple[str, str] | None = None) -> Path:
    """Uygulama veri klasörü altındaki Tilvar çalışma zamanı klasörünü döndürür."""
    py_tag, _ = tag or current_runtime_tag()
    py_short = py_tag.replace("cp", "py", 1) if py_tag.startswith("cp") else py_tag
    return Path(data_dir) / "runtime" / f"tilvar-{py_short}"


def is_runtime_installed(runtime_dir: Path, wheels: tuple[WheelSpec, ...] | None = None) -> bool:
    """Çalışma zamanı klasörünün eksiksiz kurulu olup olmadığını doğrular."""
    marker = runtime_dir / RUNTIME_MARKER
    if not marker.is_file():
        return False
    try:
        meta = json.loads(marker.read_text(encoding="utf-8"))
    except Exception:
        return False
    if not isinstance(meta, dict):
        return False
    if wheels:
        recorded = meta.get("wheels") or {}
        for w in wheels:
            rec = recorded.get(w.filename)
            if not isinstance(rec, dict) or rec.get("sha256") != w.sha256:
                return False
    return True


def write_runtime_marker(runtime_dir: Path, wheels: tuple[WheelSpec, ...]) -> None:
    """Kurulum doğrulama işaretçisini atomik olarak yazar."""
    runtime_dir.mkdir(parents=True, exist_ok=True)
    py_tag, plat_tag = current_runtime_tag()
    meta = {
        "py_tag": py_tag,
        "plat_tag": plat_tag,
        "installed_at": time.time(),
        "wheels": {
            w.filename: {"package": w.package, "version": w.version, "size": w.size, "sha256": w.sha256}
            for w in wheels
        },
    }
    tmp = runtime_dir / (RUNTIME_MARKER + ".tmp")
    tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    tmp.replace(runtime_dir / RUNTIME_MARKER)


def activate_runtime(runtime_dir: Path) -> bool:
    """İndirilen çalışma zamanı klasörünü sys.path ve Windows DLL arama yoluna ekler."""
    if not runtime_dir or not runtime_dir.is_dir():
        return False
    rt_str = str(runtime_dir.resolve())
    added = False
    if rt_str not in sys.path:
        sys.path.insert(0, rt_str)
        added = True
    if hasattr(os, "add_dll_directory"):
        candidates = [
            runtime_dir,
            runtime_dir / "torch" / "lib",
            runtime_dir / "torch" / "bin",
        ]
        for cand in candidates:
            if not cand.is_dir():
                continue
            c_str = str(cand.resolve())
            if c_str not in _ADDED_DLL_DIRS:
                try:
                    handle = os.add_dll_directory(c_str)
                    _DLL_DIR_HANDLES.append(handle)
                    _ADDED_DLL_DIRS.add(c_str)
                    added = True
                except OSError as e:
                    log.debug("add_dll_directory atlandı (%s): %s", c_str, e)
            # PATH yedeklemesi (bazı uzantı DLL'leri LoadLibrary ile PATH'e bakabilir)
            cur_path = os.environ.get("PATH", "")
            parts = cur_path.split(os.pathsep) if cur_path else []
            if c_str not in parts:
                os.environ["PATH"] = c_str + (os.pathsep + cur_path if cur_path else "")
    if added:
        importlib.invalidate_caches()
    return True


def extract_wheel(wheel_path: Path, dest_dir: Path) -> int:
    """Bir .whl (zip) arşivini yol kaçışına karşı güvenli şekilde dest_dir içine açar."""
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    extracted = 0
    with zipfile.ZipFile(wheel_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if not name or name.endswith("/"):
                continue
            # .data/purelib veya .data/platlib nadiren bulunur; standart wheel köküne çıkar.
            target = (dest_root / name).resolve()
            if not target.is_relative_to(dest_root):
                raise RuntimeError(f"Güvensiz wheel dosya yolu reddedildi: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=256 * 1024)
            extracted += 1
    return extracted


def remove_runtime(runtime_dir: Path) -> bool:
    """Çalışma zamanı klasörünü temizler; kilitli DLL varsa bile işaretçiyi önce siler."""
    if not runtime_dir.exists():
        return False
    marker = runtime_dir / RUNTIME_MARKER
    try:
        marker.unlink(missing_ok=True)
    except OSError:
        pass
    rt_str = str(runtime_dir.resolve())
    while rt_str in sys.path:
        sys.path.remove(rt_str)
    importlib.invalidate_caches()
    shutil.rmtree(runtime_dir, ignore_errors=True)
    return not runtime_dir.exists()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def check_runtime_imports(runtime_dir: Path | None = None) -> list[str]:
    """Eksik Tilvar çalışma paketlerinin listesini döndürür."""
    if runtime_dir is not None and runtime_dir.is_dir():
        activate_runtime(runtime_dir)
    needed = [("torch", "torch"), ("safetensors", "safetensors"), ("tokenizers", "tokenizers>=0.20,<1.0")]
    return [pkg for mod, pkg in needed if importlib.util.find_spec(mod) is None]
