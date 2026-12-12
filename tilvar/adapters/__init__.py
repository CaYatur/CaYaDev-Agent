"""Tool-call parsing adapters (swappable per model).

An adapter decides HOW tools are offered to a model and HOW its tool calls are
read back. Register new adapters with @register_adapter("name") and pick them
per model in config.yaml (models[].adapter / endpoints[].adapter).
"""
from .base import ParsedTurn, StreamParser, ToolCallAdapter, get_adapter, list_adapters, register_adapter
from . import openai_tools, tagged_json  # noqa: F401  (register built-in adapters)

__all__ = ["ParsedTurn", "StreamParser", "ToolCallAdapter", "get_adapter", "list_adapters", "register_adapter"]
