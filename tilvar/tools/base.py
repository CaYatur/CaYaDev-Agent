"""Tool interface, registration and the per-request tool set."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..types import Source

_BUILTIN: dict[str, type["Tool"]] = {}


def register_tool(cls: type["Tool"]) -> type["Tool"]:
    _BUILTIN[cls.name] = cls
    return cls


def builtin_tool_classes() -> dict[str, type["Tool"]]:
    return dict(_BUILTIN)


@dataclass
class ToolContext:
    principal: Any
    config: Any  # AppConfig
    options: dict[str, Any] = field(default_factory=dict)  # tools.<name>.options from config
    services: dict[str, Any] = field(default_factory=dict)  # db, etc.


@dataclass
class ToolResult:
    content: str
    sources: list[Source] = field(default_factory=list)
    is_error: bool = False


class Tool(ABC):
    name: str = ""
    description: str = ""
    parameters: dict[str, Any] = {"type": "object", "properties": {}}
    sensitive: bool = False  # touches personal data -> closed to external API keys by default
    source: str = "builtin"
    default_enabled: bool = True
    options_schema: list[dict] = []  # fields editable in the settings UI: name, label, type(text|secret|select), choices, default

    def is_mutating(self, args: dict) -> bool:
        """True if this call changes something (resets loop detection memory). Default: read-only."""
        return False

    def schema(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                                                  "parameters": self.parameters}}

    @abstractmethod
    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult: ...


class ToolRegistry:
    """All server tools (built-ins + MCP). Enabled state comes from config."""

    def __init__(self):
        self.builtin: dict[str, Tool] = {name: cls() for name, cls in _BUILTIN.items()}
        self.mcp_tools: dict[str, Tool] = {}

    def all(self) -> dict[str, Tool]:
        return {**self.builtin, **self.mcp_tools}

    def get(self, name: str) -> Tool | None:
        return self.all().get(name)

    def is_enabled(self, tool: Tool, config) -> bool:
        if tool.source == "builtin":
            st = config.tools.get(tool.name)
            return st.enabled if st is not None else tool.default_enabled
        return True  # MCP tools: enabled at server level
