"""Validate and gently repair tool arguments against the tool's JSON schema."""
from __future__ import annotations

import json
from typing import Any

from ..toolparse import repair_json


def signature(name: str, schema: dict | None) -> str:
    props = (schema or {}).get("properties", {}) or {}
    req = set((schema or {}).get("required", []) or [])
    parts = []
    for k, v in props.items():
        t = v.get("type", "any") if isinstance(v, dict) else "any"
        if isinstance(t, list):
            t = "|".join(map(str, t))
        parts.append(f"{k}: {t}{'*' if k in req else ''}")
    return f"{name}({', '.join(parts)})"


def _coerce(value: Any, spec: dict) -> tuple[Any, str | None]:
    t = spec.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), None)
    if t is None:
        return value, None
    if t == "string":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value), None
        if isinstance(value, bool):
            return str(value).lower(), None
        return (value, None) if isinstance(value, str) else (value, "metin bekleniyordu")
    if t == "integer":
        if isinstance(value, bool):
            return value, "tam sayı bekleniyordu"
        if isinstance(value, float) and value.is_integer():
            return int(value), None
        if isinstance(value, str):
            try:
                return int(value.strip()), None
            except ValueError:
                pass
        return (value, None) if isinstance(value, int) else (value, "tam sayı bekleniyordu")
    if t == "number":
        if isinstance(value, str):
            try:
                f = float(value.strip().replace(",", "."))
                return (int(f) if f.is_integer() else f), None
            except ValueError:
                pass
        return (value, None) if isinstance(value, (int, float)) and not isinstance(value, bool) else (value, "sayı bekleniyordu")
    if t == "boolean":
        if isinstance(value, str) and value.strip().lower() in ("true", "false", "evet", "hayır"):
            return value.strip().lower() in ("true", "evet"), None
        return (value, None) if isinstance(value, bool) else (value, "true/false bekleniyordu")
    if t == "array":
        if isinstance(value, str):
            r = repair_json(value)
            if isinstance(r, list):
                return r, None
        if not isinstance(value, list):
            return [value], None
        return value, None
    if t == "object":
        if isinstance(value, str):
            r = repair_json(value)
            if isinstance(r, dict):
                return r, None
        return (value, None) if isinstance(value, dict) else (value, "nesne bekleniyordu")
    return value, None


def coerce_and_validate(name: str, schema: dict | None, args: dict) -> tuple[dict, str | None]:
    """Returns (args, None) or (args, turkish_error_with_signature)."""
    schema = schema or {}
    props = schema.get("properties") or {}
    if not props:
        return args, None
    out: dict[str, Any] = {}
    problems: list[str] = []
    for k, v in args.items():
        spec = props.get(k)
        if spec is None:
            if schema.get("additionalProperties") is True:
                out[k] = v
            continue  # unknown keys are dropped (harmless slip)
        if not isinstance(spec, dict):
            out[k] = v
            continue
        nv, err = _coerce(v, spec)
        if err is None and "enum" in spec and nv not in spec["enum"]:
            err = "izin verilen değerler: " + ", ".join(map(str, spec["enum"]))
        if err:
            problems.append(f"'{k}': {err} (gelen: {json.dumps(v, ensure_ascii=False)[:60]})")
        out[k] = nv
    for k in schema.get("required", []) or []:
        if k not in out:
            problems.append(f"'{k}' zorunlu ama eksik")
    if problems:
        return out, (f"Hata: '{name}' aracı için geçersiz argüman: " + "; ".join(problems) +
                     f". Aracı düzeltilmiş argümanlarla tekrar çağır. Beklenen: {signature(name, schema)}")
    return out, None
