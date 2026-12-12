"""packaging/version_info.txt üretir (exe dosya özellikleri). Kullanım: python packaging/make_version.py 1.0.0"""
import sys
from pathlib import Path

v = (sys.argv[1] if len(sys.argv) > 1 else "1.0.0").lstrip("v")
parts = [int(x) for x in (v.split("-")[0].split(".") + ["0", "0", "0"])[:4]]
t = tuple(parts)
text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041F04B0', [
      StringStruct('CompanyName', 'CaYaDev'),
      StringStruct('FileDescription', 'CaYaDev Agent'),
      StringStruct('FileVersion', '{v}'),
      StringStruct('InternalName', 'CaYaDev Agent'),
      StringStruct('LegalCopyright', 'Copyright (c) 2026 Cagan Turgut / CaYaDev'),
      StringStruct('OriginalFilename', 'CaYaDev Agent.exe'),
      StringStruct('ProductName', 'CaYaDev Agent'),
      StringStruct('ProductVersion', '{v}')])]),
    VarFileInfo([VarStruct('Translation', [1055, 1200])])
  ]
)
"""
out = Path(__file__).resolve().parent / "version_info.txt"
out.write_text(text, encoding="utf-8")
print(out)
