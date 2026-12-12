"""Personal notes (SENSITIVE example tool).

Because sensitive=True it is available to the local chat UI only; external API
keys cannot use it unless explicitly allowed (see security settings).
"""
from __future__ import annotations

import time

from .base import Tool, ToolContext, ToolResult, register_tool


@register_tool
class PersonalNotesTool(Tool):
    name = "personal_notes"
    description = "Kullanıcının kişisel notlarını kaydeder, listeler veya içinde arama yapar."
    parameters = {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["ekle", "listele", "ara"]},
        "text": {"type": "string", "description": "Eklenecek not ya da aranacak kelime"},
    }, "required": ["action"]}
    sensitive = True

    def is_mutating(self, args):
        return args.get("action") == "ekle"

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        db = ctx.services.get("db")
        if db is None:
            return ToolResult(content="Hata: veritabanı yok.", is_error=True)
        action, text = args.get("action"), (args.get("text") or "").strip()
        if action == "ekle":
            if not text:
                return ToolResult(content="Hata: not metni boş.", is_error=True)
            db.execute("INSERT INTO notes (text, created_at) VALUES (?, ?)", (text, time.time()))
            return ToolResult(content="Not kaydedildi.")
        if action == "ara":
            rows = db.query("SELECT text FROM notes WHERE text LIKE ? ORDER BY id DESC LIMIT 20", (f"%{text}%",))
        else:
            rows = db.query("SELECT text FROM notes ORDER BY id DESC LIMIT 20")
        return ToolResult(content="\n".join(f"- {r['text']}" for r in rows) or "Not bulunamadı.")
