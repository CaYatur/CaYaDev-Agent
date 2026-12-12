"""Thinking-effort handling for Ollama `think` (bool | "low" | "medium" | "high").

Support comes from /api/show capabilities ("thinking"). Two kinds of models exist:
  levels : gpt-oss family. Takes "low" | "medium" | "high" and can NOT be fully switched off (false is ignored),
           so "low" is the minimum and the UI shows no "Kapalı" option.
  toggle : every other thinking model (Qwen3, DeepSeek-R1, ...): think true / false.
"""
from __future__ import annotations

from typing import Any

LEVEL_MODELS = ("gpt-oss",)
LEVELS = ["low", "medium", "high"]
_OFF = {"off", "none", "false", "0", "no", "kapali", "kapalı", "disabled"}
_ON = {"on", "true", "1", "yes", "acik", "açık", "enabled"}


def think_mode(backend_model: str, caps: list[str] | None) -> str | None:
    """"levels" | "toggle" | None (model cannot think / unknown)."""
    if not caps or "thinking" not in caps:
        return None
    name = (backend_model or "").lower()
    return "levels" if any(k in name for k in LEVEL_MODELS) else "toggle"


def think_choices(mode: str | None) -> list[str]:
    """Values the UI offers: levels -> low/medium/high; toggle -> off/on; none -> []."""
    return {"levels": list(LEVELS), "toggle": ["off", "on"]}.get(mode or "", [])


def normalize_think(value: Any, mode: str | None) -> bool | str | None:
    """Map any user/API value to what Ollama accepts for this model; None = do not send the parameter."""
    if mode is None or value is None:
        return None
    v = value.strip().lower() if isinstance(value, str) else value
    off = v is False or (isinstance(v, str) and v in _OFF)
    on = v is True or (isinstance(v, str) and v in _ON)
    if mode == "levels":
        if isinstance(v, str) and v in LEVELS:
            return v
        if off:
            return "low"  # gpt-oss cannot be disabled; lowest effort is the closest
        if on:
            return "medium"
        return None
    if off:
        return False
    if on or (isinstance(v, str) and v in LEVELS):
        return True
    return None


def effort_to_think(effort: Any) -> bool | str | None:
    """OpenAI `reasoning_effort` (none|minimal|low|medium|high) -> raw think value (normalised per model later)."""
    if effort is None:
        return None
    e = str(effort).strip().lower()
    if e in _OFF:
        return False
    if e == "minimal":
        return "low"
    if e in LEVELS:
        return e
    return None


def think_to_effort(value: Any) -> str | None:
    """For OpenAI-compatible backends: raw think value -> reasoning_effort."""
    if value is False:
        return "none"
    if value is True:
        return "medium"
    if isinstance(value, str) and value in LEVELS:
        return value
    return None
