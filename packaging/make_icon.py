"""cayadev-mark.svg -> packaging/cayadev.ico (16..256 px). Gerekenler: pip install cairosvg pillow"""
import io
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
svg = (ROOT / "tilvar" / "static" / "cayadev-mark.svg").read_bytes()
png = cairosvg.svg2png(bytestring=svg, output_width=512, output_height=512)
img = Image.open(io.BytesIO(png)).convert("RGBA")
out = ROOT / "packaging" / "cayadev.ico"
img.save(out, sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
img.resize((256, 256), Image.LANCZOS).save(ROOT / "packaging" / "cayadev-256.png")
print(out, out.stat().st_size)
