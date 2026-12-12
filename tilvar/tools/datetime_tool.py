"""Date & time tool."""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .base import Tool, ToolContext, ToolResult, register_tool

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


@register_tool
class DateTimeTool(Tool):
    name = "datetime"
    description = ("Şu anki tarih ve saati verir (varsayılan saat dilimi Europe/Istanbul). İsteğe bağlı olarak iki tarih "
                   "arasındaki gün farkını hesaplar.")
    parameters = {"type": "object", "properties": {
        "timezone": {"type": "string", "description": "IANA saat dilimi, örn. Europe/Istanbul"},
        "date_from": {"type": "string", "description": "Gün farkı için başlangıç tarihi (YYYY-AA-GG)"},
        "date_to": {"type": "string", "description": "Gün farkı için bitiş tarihi (YYYY-AA-GG)"},
    }}

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        tzname = args.get("timezone") or ctx.options.get("timezone", "Europe/Istanbul")
        try:
            tz = ZoneInfo(tzname)
        except (ZoneInfoNotFoundError, ValueError):
            return ToolResult(content=f"Hata: bilinmeyen saat dilimi: {tzname}", is_error=True)
        now = datetime.now(tz)
        text = (f"Şu an: {now.day} {AYLAR[now.month - 1]} {now.year} {GUNLER[now.weekday()]}, "
                f"saat {now:%H:%M:%S} ({tzname}, UTC{now:%z}). ISO: {now.isoformat(timespec='seconds')}")
        if args.get("date_from") or args.get("date_to"):
            try:
                d1 = date.fromisoformat(args.get("date_from") or now.date().isoformat())
                d2 = date.fromisoformat(args.get("date_to") or now.date().isoformat())
                text += f"\n{d1.isoformat()} ile {d2.isoformat()} arası: {(d2 - d1).days} gün."
            except ValueError:
                return ToolResult(content="Hata: tarih biçimi YYYY-AA-GG olmalı.", is_error=True)
        return ToolResult(content=text)
