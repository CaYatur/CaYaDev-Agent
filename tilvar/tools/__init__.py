"""Server-side tools. Every module in this package is imported automatically;
a module registers its tool(s) with @register_tool. See README "Yeni araç ekleme".
"""
import importlib
import pkgutil

from .base import Tool, ToolContext, ToolResult, ToolRegistry, builtin_tool_classes, register_tool

for _m in pkgutil.iter_modules(__path__):
    if not _m.name.startswith("_") and _m.name not in ("base", "ssrf"):
        importlib.import_module(f"{__name__}.{_m.name}")

__all__ = ["Tool", "ToolContext", "ToolResult", "ToolRegistry", "builtin_tool_classes", "register_tool"]
