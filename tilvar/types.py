"""Shared data types for backends, adapters, tools and the agent loop."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON string (OpenAI format)

    def to_openai(self) -> dict:
        return {"id": self.id, "type": "function", "function": {"name": self.name, "arguments": self.arguments}}


@dataclass
class Source:
    url: str
    title: str = ""
    tool: str = ""

    def to_dict(self) -> dict:
        return {"url": self.url, "title": self.title or self.url, "tool": self.tool}


@dataclass
class BackendChunk:
    """One streamed piece from a model backend."""

    text: str = ""
    tool_calls: list[dict] = field(default_factory=list)  # native tool calls (complete), raw dicts
    done: bool = False
    finish_reason: str | None = None
    usage: dict[str, int] | None = None
    thinking: str = ""  # reasoning tokens (Ollama "thinking" field); never part of the answer
    notice: str = ""  # human readable status (e.g. "retrying"); no model content
    activity: bool = False  # a line arrived from the server (even without visible text)
    tool_progress: list[dict] | None = None  # partial native tool calls being built [{name, arguments}]
    silence: float | None = None  # seconds since the last line while the stream is open


@dataclass
class ResolvedModel:
    id: str
    endpoint_id: str
    backend_model: str
    adapter: str = "openai_tools"
    adapter_options: dict[str, Any] = field(default_factory=dict)
    options: dict[str, Any] = field(default_factory=dict)
    display_name: str = ""
    discovered: bool = False
    vision: bool | None = None


class BackendError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


class ToolsNotSupported(BackendError):
    pass


class ModelNotFound(BackendError):
    pass


class OutOfMemory(BackendError):
    pass


class ContextOverflow(BackendError):
    """The request does not fit the model's context window."""


class ToolCallParseError(BackendError):
    """The server could not parse the model's tool call (invalid JSON)."""


class StreamStalled(BackendError):
    """No data from the model for longer than the idle/first-token budget."""
