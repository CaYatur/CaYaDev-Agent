"""CaYaDev Tilvar yerel model yöneticisi: Hugging Face'ten indirme, SHA-256 doğrulama, iptal/devam ve kaldırma."""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import logging
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import httpx

log = logging.getLogger("tilvar.manager")

DEFAULT_HF_BASE_URL = "https://huggingface.co/CaYatur/Tilvar/resolve/main"
MODEL_ID = "tilvar"
MODEL_VERSION = "v1"
MODEL_DISPLAY_NAME = "Tilvar v1"
MODEL_PARAMETER_SIZE = "183M"
MODEL_CONTEXT_LENGTH = 2048

CHUNK_BYTES = 128 * 1024
MAX_RETRIES = 3


@dataclass(frozen=True)
class ModelFileSpec:
    name: str
    size: int
    sha256: str


# Resmi CaYatur/Tilvar (v1, Apache-2.0) dosyaları ve SHA-256 özetleri.
TILVAR_FILES: tuple[ModelFileSpec, ...] = (
    ModelFileSpec(
        name="config.json",
        size=673,
        sha256="2e58a553cf43937f2487a43c09faaa8e8a70dc852e9227a340f6d6cc0e5f1545",
    ),
    ModelFileSpec(
        name="tokenizer.json",
        size=3581499,
        sha256="d35815ea3078a62fffb8ccd699f99839c4b4d0cae948abdc2438d3034714e9cf",
    ),
    ModelFileSpec(
        name="model.safetensors",
        size=731460272,
        sha256="146f839986e4fbcc4f6f01370b7205f9515bb228e47033339d209e65461da709",
    ),
)

TOTAL_SIZE_BYTES = sum(f.size for f in TILVAR_FILES)


def runtime_status() -> dict[str, Any]:
    """PyTorch + safetensors + tokenizers çalışma zamanı paketlerinin durumunu döndürür."""
    needed = [("torch", "torch"), ("safetensors", "safetensors"), ("tokenizers", "tokenizers>=0.20,<1.0")]
    missing = [pkg for mod, pkg in needed if importlib.util.find_spec(mod) is None]
    device = None
    if not missing:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            device = "cpu"
    hint = ""
    if missing:
        hint = (
            "Tilvar'ı yerel çalıştırmak için eksik Python paketleri var: "
            + ", ".join(missing)
            + '. Kurmak için: pip install torch safetensors "tokenizers>=0.20,<1.0"'
        )
    return {"ready": not missing, "missing": missing, "device": device, "hint": hint}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


class TilvarManager:
    """CaYaDev Tilvar yerel dosyalarını indirir, doğrular, kaldırır ve durumunu bildirir."""

    def __init__(
        self,
        data_dir: Path,
        *,
        base_url: str | None = None,
        files: tuple[ModelFileSpec, ...] = TILVAR_FILES,
        on_change: Callable[[], None] | None = None,
        on_unload: Callable[[], None] | None = None,
    ):
        self.model_dir = Path(data_dir) / "models" / "tilvar-v1"
        self.base_url = (base_url or os.environ.get("TILVAR_HF_BASE_URL") or DEFAULT_HF_BASE_URL).rstrip("/")
        self.files = files
        self.total_bytes = sum(f.size for f in files)
        self._on_change = on_change
        self._on_unload = on_unload
        self._task: asyncio.Task | None = None
        self._cancel = asyncio.Event()
        self._state = "idle"  # idle | downloading | verifying | ready | cancelled | error
        self._downloaded = 0
        self._current_file = ""
        self._error = ""

    @property
    def manifest_path(self) -> Path:
        return self.model_dir / ".installed.json"

    def is_installed(self) -> bool:
        if not self.manifest_path.is_file():
            return False
        for spec in self.files:
            p = self.model_dir / spec.name
            if not p.is_file() or p.stat().st_size != spec.size:
                return False
        return True

    def _installing(self) -> bool:
        return self._task is not None and not self._task.done()

    def status(self) -> dict[str, Any]:
        installed = self.is_installed()
        installing = self._installing()
        rt = runtime_status()
        state = self._state
        if not installing:
            if installed and state not in ("error",):
                state = "ready"
            elif not installed and state == "ready":
                state = "idle"
        downloaded = self.total_bytes if (installed and not installing) else min(self._downloaded, self.total_bytes)
        pct = round((downloaded / self.total_bytes) * 100.0, 1) if self.total_bytes > 0 else 0.0
        return {
            "model_id": MODEL_ID,
            "version": MODEL_VERSION,
            "display_name": MODEL_DISPLAY_NAME,
            "parameter_size": MODEL_PARAMETER_SIZE,
            "context_length": MODEL_CONTEXT_LENGTH,
            "installed": installed,
            "installing": installing,
            "state": state,
            "percent": 100.0 if (installed and not installing) else pct,
            "downloaded_bytes": downloaded,
            "total_bytes": self.total_bytes,
            "size_bytes": self.total_bytes,
            "current_file": self._current_file if installing else "",
            "error": self._error,
            "runtime_ready": rt["ready"],
            "missing_packages": rt["missing"],
            "runtime_hint": rt["hint"],
            "device": rt["device"],
            "path": str(self.model_dir),
            "source_url": "https://huggingface.co/CaYatur/Tilvar",
        }

    def start_install(self, force: bool = False) -> dict[str, Any]:
        if self._installing():
            return self.status()
        if self.is_installed() and not force:
            self._state = "ready"
            self._error = ""
            return self.status()
        self._cancel = asyncio.Event()
        self._error = ""
        self._state = "downloading"
        self._current_file = ""
        self._downloaded = 0
        self._task = asyncio.create_task(self._run_install(force=force))
        return self.status()

    async def wait_install(self) -> dict[str, Any]:
        if self._task is not None:
            await self._task
        return self.status()

    def cancel(self) -> dict[str, Any]:
        if self._installing():
            self._cancel.set()
            self._state = "cancelled"
        return self.status()

    async def remove(self) -> dict[str, Any]:
        if self._installing():
            self._cancel.set()
            try:
                await asyncio.wait_for(self._task, timeout=10)
            except Exception:
                if self._task and not self._task.done():
                    self._task.cancel()
        if self._on_unload:
            try:
                self._on_unload()
            except Exception as e:
                log.warning("Tilvar bellekten boşaltılırken hata: %s", e)
        if self.model_dir.exists():
            shutil.rmtree(self.model_dir, ignore_errors=True)
        self._state = "idle"
        self._downloaded = 0
        self._current_file = ""
        self._error = ""
        if self._on_change:
            self._on_change()
        return self.status()

    async def _run_install(self, force: bool = False) -> None:
        try:
            self.model_dir.mkdir(parents=True, exist_ok=True)
            if force and self.manifest_path.exists():
                self.manifest_path.unlink(missing_ok=True)
            completed_bytes = 0
            timeout = httpx.Timeout(connect=20.0, read=60.0, write=30.0, pool=10.0)
            async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
                for spec in self.files:
                    if self._cancel.is_set():
                        self._state = "cancelled"
                        return
                    dest = self.model_dir / spec.name
                    part = self.model_dir / (spec.name + ".part")
                    if not force and dest.is_file() and dest.stat().st_size == spec.size:
                        self._state = "verifying"
                        self._current_file = spec.name
                        digest = await asyncio.to_thread(_sha256_file, dest)
                        if digest == spec.sha256:
                            completed_bytes += spec.size
                            self._downloaded = completed_bytes
                            continue
                    if force:
                        dest.unlink(missing_ok=True)
                        part.unlink(missing_ok=True)
                    await self._download_one(client, spec, part, completed_bytes)
                    if self._cancel.is_set():
                        self._state = "cancelled"
                        return
                    self._state = "verifying"
                    self._current_file = spec.name
                    digest = await asyncio.to_thread(_sha256_file, part)
                    if digest != spec.sha256:
                        part.unlink(missing_ok=True)
                        raise RuntimeError(
                            f"{spec.name} SHA-256 doğrulaması başarısız (beklenen {spec.sha256[:12]}…, "
                            f"alınan {digest[:12]}…). Lütfen tekrar indirin."
                        )
                    part.replace(dest)
                    completed_bytes += spec.size
                    self._downloaded = completed_bytes
            manifest = {
                "model_id": MODEL_ID,
                "version": MODEL_VERSION,
                "installed_at": time.time(),
                "files": {s.name: {"size": s.size, "sha256": s.sha256} for s in self.files},
            }
            tmp_m = self.model_dir / ".installed.json.tmp"
            tmp_m.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            tmp_m.replace(self.manifest_path)
            self._state = "ready"
            self._current_file = ""
            self._error = ""
            log.info("CaYaDev Tilvar (%s) başarıyla indirildi ve doğrulandı: %s", MODEL_VERSION, self.model_dir)
            if self._on_change:
                self._on_change()
        except asyncio.CancelledError:
            self._state = "cancelled"
            raise
        except Exception as e:
            if self._cancel.is_set():
                self._state = "cancelled"
            else:
                self._state = "error"
                self._error = str(e)
                log.warning("Tilvar indirme/kurulum hatası: %s", e)

    async def _download_one(
        self, client: httpx.AsyncClient, spec: ModelFileSpec, part: Path, base_bytes: int
    ) -> None:
        url = f"{self.base_url}/{spec.name}"
        last_err: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            if self._cancel.is_set():
                return
            self._state = "downloading"
            self._current_file = spec.name
            existing = part.stat().st_size if part.is_file() else 0
            if existing > spec.size:
                part.unlink(missing_ok=True)
                existing = 0
            if existing == spec.size:
                self._downloaded = base_bytes + existing
                return
            headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}
            try:
                async with client.stream("GET", url, headers=headers) as resp:
                    if resp.status_code == 416:
                        part.unlink(missing_ok=True)
                        existing = 0
                        continue
                    resp.raise_for_status()
                    if resp.status_code == 200 and existing > 0:
                        existing = 0
                    mode = "ab" if (resp.status_code == 206 and existing > 0) else "wb"
                    written = existing
                    self._downloaded = base_bytes + written
                    with part.open(mode) as fh:
                        async for chunk in resp.aiter_bytes(CHUNK_BYTES):
                            if self._cancel.is_set():
                                return
                            if not chunk:
                                continue
                            fh.write(chunk)
                            written += len(chunk)
                            self._downloaded = base_bytes + written
                return
            except (httpx.HTTPError, OSError) as e:
                last_err = e
                if attempt < MAX_RETRIES and not self._cancel.is_set():
                    await asyncio.sleep(1.5 * attempt)
        raise RuntimeError(f"{spec.name} indirilemedi ({last_err})")
