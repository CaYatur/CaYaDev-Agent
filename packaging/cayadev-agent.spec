# PyInstaller spec: pyinstaller packaging/cayadev-agent.spec --noconfirm
# Çıktı: dist/CaYaDev Agent/CaYaDev Agent.exe (onedir)
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent

hidden = []
for pkg in ("tilvar", "uvicorn", "ddgs", "mcp", "webview"):
    hidden += collect_submodules(pkg, filter=lambda n: not any(x in n for x in (".gtk", ".qt", ".cocoa", ".android", ".tests", "mcp.cli")))

# Dinamik olarak indirilen PyTorch/sympy/networkx/setuptools/tokenizers paketlerinin
# ihtiyaç duyabileceği tüm Python standart kütüphanesi modüllerini (tkinter ve test hariç) dahil et.
_STDLIB_SKIP = {
    "tkinter", "_tkinter", "turtle", "turtledemo", "idlelib", "test", "antigravity", "this",
    "ensurepip", "venv",
    # Yalnızca Unix modülleri (Windows derlemesinde yok)
    "curses", "_curses", "_curses_panel", "fcntl", "grp", "nis", "ossaudiodev", "posix",
    "pwd", "readline", "resource", "spwd", "syslog", "termios", "tty", "crypt", "pty",
    "pipes", "_posixsubprocess", "_posixshmem", "_dbm", "_gdbm", "dbm",
}
_STDLIB_DEEP = (
    "unittest", "email", "http", "urllib", "xml", "logging", "multiprocessing",
    "concurrent", "ctypes", "importlib", "json", "collections", "asyncio",
    "sqlite3", "html", "encodings", "pathlib", "re", "zoneinfo", "wsgiref",
)
for _m in sorted(sys.stdlib_module_names):
    if _m in _STDLIB_SKIP or _m.startswith("_test"):
        continue
    hidden.append(_m)
for _pkg in _STDLIB_DEEP:
    try:
        hidden += collect_submodules(_pkg, filter=lambda n: ".test" not in n and ".tests" not in n)
    except Exception:
        pass
hidden = sorted(set(hidden))

datas = [
    (str(ROOT / "tilvar" / "static"), "tilvar/static"),
    (str(ROOT / "config.example.yaml"), "."),
    (str(ROOT / "LICENSE"), "."),
]
datas += collect_data_files("webview")
datas += collect_data_files("tzdata")
datas += collect_data_files("ddgs")

a = Analysis(
    [str(ROOT / "desktop" / "launcher.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "_tkinter", "matplotlib", "pandas", "PyQt5", "PyQt6", "PySide2", "PySide6",
              "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
_ver = ROOT / "packaging" / "version_info.txt"
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CaYaDev Agent",
    icon=str(ROOT / "packaging" / "cayadev.ico"),
    console=False,
    debug=False,
    strip=False,
    upx=False,
    version=str(_ver) if _ver.exists() else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="CaYaDev Agent")
