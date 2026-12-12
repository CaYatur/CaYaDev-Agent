# PyInstaller spec: pyinstaller packaging/cayadev-agent.spec --noconfirm
# Çıktı: dist/CaYaDev Agent/CaYaDev Agent.exe (onedir)
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent

hidden = []
for pkg in ("tilvar", "uvicorn", "ddgs", "mcp", "webview"):
    hidden += collect_submodules(pkg, filter=lambda n: not any(x in n for x in (".gtk", ".qt", ".cocoa", ".android", ".tests", "mcp.cli")))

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
    excludes=["tkinter", "_tkinter", "matplotlib", "numpy", "pandas", "PyQt5", "PyQt6", "PySide2", "PySide6",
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
