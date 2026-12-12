"""TEMPLATE (not registered): adapter for Tilvar's own special-token format.

Tilvar is still training, so its tool-call token format is NOT hard-coded
anywhere. When it is final:

1. Copy this file (e.g. tilvar_native.py), uncomment @register_adapter.
2. Implement prepare() (how tools / tool results are rendered into the prompt,
   or return tools unchanged if your Ollama Modelfile TEMPLATE handles them),
   stream_parser() (hide special tokens from streamed text) and parse().
3. Import the module in tilvar/adapters/__init__.py.
4. In config.yaml: models[].adapter: tilvar_native

Tip: if the format is simply "marker + JSON + marker", the existing
tagged_json adapter with adapter_options is enough - no code needed.
"""
from __future__ import annotations

from .base import ParsedTurn, StreamParser, ToolCallAdapter  # noqa: F401


# @register_adapter("tilvar_native")
class TilvarNativeAdapter(ToolCallAdapter):
    @property
    def native_tools(self) -> bool:
        return False  # tools rendered into the prompt by prepare()

    def prepare(self, messages, tools):
        raise NotImplementedError("Tilvar özel token formatı henüz tanımlanmadı.")

    def stream_parser(self) -> StreamParser:
        return StreamParser()

    def parse(self, text, native_tool_calls) -> ParsedTurn:
        raise NotImplementedError("Tilvar özel token formatı henüz tanımlanmadı.")
