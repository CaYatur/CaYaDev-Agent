"""Adapter interface + registry."""
from __future__ import annotations

import json
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..types import ToolCall

_REGISTRY: dict[str, type["ToolCallAdapter"]] = {}


def register_adapter(name: str):
    def deco(cls):
        cls.name = name
        _REGISTRY[name] = cls
        return cls
    return deco


def get_adapter(name: str, options: dict[str, Any] | None = None) -> "ToolCallAdapter":
    cls = _REGISTRY.get(name)
    if cls is None:
        raise KeyError(f"Bilinmeyen araç ayrıştırma adapter'ı: {name}. Mevcut: {', '.join(sorted(_REGISTRY))}")
    return cls(options or {})


def list_adapters() -> list[str]:
    return ["auto"] + sorted(_REGISTRY)


def new_call_id() -> str:
    return "call_" + uuid.uuid4().hex[:24]


def normalize_arguments(args: Any) -> str:
    if args is None:
        return "{}"
    if isinstance(args, str):
        s = args.strip() or "{}"
        try:
            return json.dumps(json.loads(s), ensure_ascii=False)
        except json.JSONDecodeError:
            return s  # leave invalid JSON; the agent reports the error to the model
    return json.dumps(args, ensure_ascii=False)


@dataclass
class ParsedTurn:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class StreamParser:
    """Filters streamed text: returns what is safe to show the user now.

    Default: everything is visible. Adapters whose tool calls live inside the
    text (special tokens, tags) hold back text that may be a tool call.
    """

    def feed(self, text: str) -> str:
        return text

    def finish(self) -> str:
        return ""


class ToolCallAdapter(ABC):
    name: str = "base"

    def __init__(self, options: dict[str, Any]):
        self.options = options
        self.known: set[str] = set()  # names of the tools on offer (helps tolerant parsing)

    @property
    def native_tools(self) -> bool:
        """True -> tools are sent in the API's "tools" field (backend does the formatting)."""
        return True

    def prepare(self, messages: list[dict], tools: list[dict]) -> tuple[list[dict], list[dict] | None]:
        """Convert OpenAI-format messages/tools to what the backend should receive."""
        return messages, (tools or None)

    def stream_parser(self) -> StreamParser:
        return StreamParser()

    @abstractmethod
    def parse(self, text: str, native_tool_calls: list[dict]) -> ParsedTurn:
        """Turn the model's full output of one step into content + tool calls."""
