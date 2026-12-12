"""Multimodal helpers: image data URLs, text-file attachments, content-array handling."""
from __future__ import annotations

import base64
import binascii
import re
from typing import Any

IMAGE_MIMES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_TEXT_FILE_BYTES = 200 * 1024
MAX_ATTACHMENTS = 10
_DATA_URL = re.compile(r"^data:([\w.+/-]+);base64,(.*)$", re.S)


class AttachmentError(ValueError):
    """User-facing (Turkish) attachment validation error."""


def parse_data_url(url: str) -> tuple[str, str]:
    """Returns (mime, base64) of an image data URL; validates type and size."""
    m = _DATA_URL.match(url or "")
    if not m:
        raise AttachmentError("Resimler data: URL biçiminde (base64) gönderilmeli; uzak adresler desteklenmiyor.")
    mime, b64 = m.group(1).lower(), m.group(2).strip()
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in IMAGE_MIMES:
        raise AttachmentError("Desteklenmeyen resim türü. PNG, JPEG, WEBP veya GIF kullanın.")
    try:
        raw = base64.b64decode(b64, validate=False)
    except (binascii.Error, ValueError) as e:
        raise AttachmentError("Resim verisi çözümlenemedi.") from e
    if len(raw) > MAX_IMAGE_BYTES:
        raise AttachmentError("Resim çok büyük (en fazla 10 MB).")
    return mime, b64


def image_urls(content: Any) -> list[str]:
    if not isinstance(content, list):
        return []
    out = []
    for p in content:
        if isinstance(p, dict) and p.get("type") == "image_url":
            iu = p.get("image_url")
            out.append(iu.get("url", "") if isinstance(iu, dict) else str(iu or ""))
    return out


def messages_have_images(messages: list[dict]) -> bool:
    return any(image_urls(m.get("content")) for m in messages if m.get("role") == "user")


def file_block(name: str, content: str) -> str:
    size = len(content.encode("utf-8"))
    return f"\n\n--- Ek dosya: {name} ({size} bayt) ---\n{content}\n--- Dosya sonu: {name} ---"


def clean_files(files: Any) -> list[dict]:
    """Validate text attachments coming from the UI: [{name, content}]."""
    out = []
    if not files:
        return out
    if not isinstance(files, list) or len(files) > MAX_ATTACHMENTS:
        raise AttachmentError(f"En fazla {MAX_ATTACHMENTS} dosya eklenebilir.")
    for f in files:
        name = str((f or {}).get("name") or "dosya")[:120]
        content = (f or {}).get("content")
        if not isinstance(content, str):
            raise AttachmentError(f"'{name}' dosyası okunamadı.")
        if "\x00" in content:
            raise AttachmentError(f"'{name}' ikili (binary) bir dosya; sadece metin dosyaları eklenebilir.")
        if len(content.encode("utf-8")) > MAX_TEXT_FILE_BYTES:
            raise AttachmentError(f"'{name}' çok büyük (en fazla 200 KB).")
        out.append({"name": name, "content": content})
    return out


def clean_images(images: Any) -> list[dict]:
    """Validate image attachments from the UI: [{name, data_url}]."""
    out = []
    if not images:
        return out
    if not isinstance(images, list) or len(images) > MAX_ATTACHMENTS:
        raise AttachmentError(f"En fazla {MAX_ATTACHMENTS} resim eklenebilir.")
    for im in images:
        name = str((im or {}).get("name") or "resim")[:120]
        parse_data_url(str((im or {}).get("data_url") or ""))
        out.append({"name": name, "data_url": im["data_url"]})
    return out


def build_user_content(text: str, files: list[dict], images: list[dict], with_images: bool = True) -> Any:
    """Text + file blocks (+ image parts as OpenAI content array)."""
    body = text + "".join(file_block(f["name"], f["content"]) for f in files)
    if not images:
        return body
    if not with_images:
        return body + "".join(f"\n[Resim eklendi: {i['name']}]" for i in images)
    return [{"type": "text", "text": body}] + [{"type": "image_url", "image_url": {"url": i["data_url"]}} for i in images]
