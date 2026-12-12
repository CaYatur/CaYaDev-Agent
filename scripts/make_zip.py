"""Paketleme: python scripts/make_zip.py [--name CaYaDev-Agent] [--out ../paket.zip]

Zip içindeki üst klasör adı --name ile ayarlanır. venv, önbellek, data/ ve config.yaml dahil edilmez.
"""
import argparse
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", "data", "node_modules", ".git"}
SKIP_FILES = {"config.yaml", "config.yaml.bak"}

ap = argparse.ArgumentParser()
ap.add_argument("--name", default="CaYaDev-Agent", help="zip içindeki üst klasör adı")
ap.add_argument("--out", default=None, help="çıktı zip yolu (varsayılan: ../<name>.zip)")
args = ap.parse_args()
out = Path(args.out) if args.out else ROOT.parent / (args.name + ".zip")
n = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), ROOT)
            if rel in SKIP_FILES or f.endswith((".pyc", ".tmp")):
                continue
            z.write(os.path.join(d, f), f"{args.name}/{rel}")
            n += 1
print(f"{out}: {n} dosya, üst klasör: {args.name}")
