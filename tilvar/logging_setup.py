"""Logging with secret redaction (API keys, Authorization headers, tokens, MCP env secrets)."""
from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_PATTERNS = [
    re.compile(r"tlv_[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-+/=]{6,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret|password|authorization|x-api-key)[\"']?\s*[:=]\s*[\"']?)([^\s\"',}]{4,})"),
]
_EXTRA_SECRETS: set[str] = set()


def register_secrets(values) -> None:
    for v in values:
        if v and len(v) >= 6:
            _EXTRA_SECRETS.add(v)


def redact(text: str) -> str:
    if not text:
        return text
    for s in sorted(_EXTRA_SECRETS, key=len, reverse=True):
        if s in text:
            text = text.replace(s, "***")
    text = _PATTERNS[0].sub("tlv_***", text)
    text = _PATTERNS[1].sub(lambda m: m.group(1) + "***", text)
    text = _PATTERNS[2].sub("sk-***", text)
    text = _PATTERNS[3].sub(lambda m: m.group(1) + "***", text)
    return text


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        record.msg = redact(msg)
        record.args = None
        return True


def setup_logging(data_dir: Path, level: str = "INFO") -> None:
    log_dir = Path(data_dir) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(level.upper())
    for h in list(root.handlers):
        if getattr(h, "_tilvar", False):
            root.removeHandler(h)
    fh = RotatingFileHandler(log_dir / "tilvar.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    sh = logging.StreamHandler()
    for h in (fh, sh):
        h.setFormatter(fmt)
        h.addFilter(RedactingFilter())
        h._tilvar = True  # type: ignore[attr-defined]
        root.addHandler(h)
    # make sure uvicorn/httpx loggers also go through the redactor
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "httpx", "mcp"):
        lg = logging.getLogger(name)
        lg.handlers = []
        lg.propagate = True
    logging.getLogger("httpx").setLevel("WARNING")
