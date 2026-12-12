"""File tools bound to one conversation's project folder. NOT registered globally: they are attached
per request by the agent only when the chat UI conversation has a project_dir (or config explicitly enables
them for API keys with a fixed root)."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from .base import Tool, ToolContext, ToolResult
from ..project_fs import Sandbox, SandboxError

FILE_TOOL_NAMES = ["list_dir", "read_file", "search_files", "write_file", "edit_file", "make_dir", "download_file", "run_command"]


def _s(desc: str) -> dict:
    return {"type": "string", "description": desc}


class _ProjectTool(Tool):
    source = "project"
    sensitive = True

    def __init__(self, sb: Sandbox, cid: str, backup_root: Path):
        self.sb = sb
        self.cid = cid
        self.backup_root = backup_root


class ListDir(_ProjectTool):
    name = "list_dir"
    description = "Proje klasöründeki dosya ve klasörleri ağaç olarak listeler. path: göreli klasör (varsayılan '.'), depth: derinlik (1-5, varsayılan 2)."
    parameters = {"type": "object", "properties": {"path": _s("Göreli klasör yolu, ör. 'src'"), "depth": {"type": "integer", "description": "Derinlik 1-5"}}}

    async def run(self, args, ctx):
        return ToolResult(await asyncio.to_thread(self.sb.list_dir, args.get("path") or ".", args.get("depth") or 2))


class ReadFile(_ProjectTool):
    name = "read_file"
    description = "Proje klasöründeki bir metin dosyasını satır numaralarıyla okur. start_line/end_line ile aralık seçilebilir."
    parameters = {"type": "object", "properties": {"path": _s("Göreli dosya yolu"), "start_line": {"type": "integer"}, "end_line": {"type": "integer"}}, "required": ["path"]}

    async def run(self, args, ctx):
        return ToolResult(await asyncio.to_thread(self.sb.read_file, args.get("path"), args.get("start_line"), args.get("end_line")))


class SearchFiles(_ProjectTool):
    name = "search_files"
    description = "Proje klasöründe dosya adı (glob, ör. '*.py') ve/veya içerik (query, büyük/küçük harf duyarsız) arar."
    parameters = {"type": "object", "properties": {"query": _s("İçerikte aranacak metin"), "glob": _s("Dosya adı deseni"), "path": _s("Göreli başlangıç klasörü"), "regex": {"type": "boolean", "description": "query regex olarak yorumlansın"}}}

    async def run(self, args, ctx):
        return ToolResult(await asyncio.to_thread(self.sb.search_files, args.get("query") or "", args.get("glob") or "",
                                                  args.get("path") or ".", bool(args.get("regex"))))


class WriteFile(_ProjectTool):
    name = "write_file"
    description = "Proje klasöründe yeni dosya oluşturur veya var olan dosyanın tamamını değiştirir. Kısmi değişiklik için edit_file kullan."
    parameters = {"type": "object", "properties": {"path": _s("Göreli dosya yolu"), "content": _s("Dosyanın tam içeriği")}, "required": ["path", "content"]}

    def is_mutating(self, args):
        return True

    async def run(self, args, ctx):
        r = await asyncio.to_thread(self.sb.write_file, args.get("path"), args.get("content", ""), self.cid, self.backup_root)
        res = ToolResult(r["content"])
        res.file_change = r["change"]
        return res


class EditFile(_ProjectTool):
    name = "edit_file"
    description = "Dosyadaki birebir old_string metnini new_string ile değiştirir. old_string dosyada tam olarak bir kez geçmelidir (ya da replace_all=true)."
    parameters = {"type": "object", "properties": {"path": _s("Göreli dosya yolu"), "old_string": _s("Değiştirilecek birebir metin"), "new_string": _s("Yeni metin"), "replace_all": {"type": "boolean"}}, "required": ["path", "old_string", "new_string"]}

    def is_mutating(self, args):
        return True

    async def run(self, args, ctx):
        r = await asyncio.to_thread(self.sb.edit_file, args.get("path"), args.get("old_string"), args.get("new_string", ""),
                                    self.cid, self.backup_root, bool(args.get("replace_all")))
        res = ToolResult(r["content"])
        res.file_change = r["change"]
        return res


class MakeDir(_ProjectTool):
    name = "make_dir"
    description = "Proje klasörü içinde yeni klasör oluşturur (üst klasörler dahil)."
    parameters = {"type": "object", "properties": {"path": _s("Göreli klasör yolu")}, "required": ["path"]}

    def is_mutating(self, args):
        return True

    async def run(self, args, ctx):
        r = await asyncio.to_thread(self.sb.make_dir, args.get("path"))
        return ToolResult(r["content"])


from .download_file import DownloadFile
from .run_command import RunCommand

_CLASSES = [ListDir, ReadFile, SearchFiles, WriteFile, EditFile, MakeDir, DownloadFile, RunCommand]

# ToolResult gets an optional attribute for UI metadata
if not hasattr(ToolResult, "file_change"):
    ToolResult.file_change = None  # type: ignore[attr-defined]


def project_tools(root: str, cid: str, backup_root: Path, app_config_path: Any = None, data_dir: Any = None) -> dict[str, Tool]:
    sb = Sandbox(root, app_config_path, data_dir)
    return {c.name: c(sb, cid, backup_root) for c in _CLASSES}


async def _guard(tool_run, args, ctx):
    try:
        return await tool_run(args, ctx)
    except SandboxError as e:
        return ToolResult(f"Hata: {e}", is_error=True)
    except OSError as e:
        return ToolResult(f"Hata: dosya işlemi başarısız ({e.strerror or type(e).__name__}).", is_error=True)


def _wrap(cls):
    orig = cls.run

    async def run(self, args, ctx):
        return await _guard(lambda a, c: orig(self, a, c), args, ctx)
    cls.run = run


for _c in _CLASSES:
    _wrap(_c)
