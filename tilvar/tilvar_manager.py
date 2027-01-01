"""CaYaDev Tilvar yerel model yöneticisi: Hugging Face'ten indirme, SHA-256 doğrulama, iptal/devam ve kaldırma."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import httpx

from .tilvar_runtime import (
    WheelSpec,
    activate_runtime,
    check_runtime_imports,
    extract_wheel,
    get_runtime_wheels,
    is_frozen,
    is_runtime_installed,
    remove_runtime,
    runtime_dir_for,
    sha256_file,
    write_runtime_marker,
)

log = logging.getLogger("tilvar.manager")

DEFAULT_HF_BASE_URL = "https://huggingface.co/CaYatur/Tilvar/resolve/main"
MODEL_ID = "tilvar"
MODEL_VERSION = "v1"
MODEL_DISPLAY_NAME = "Tilvar v1"
MODEL_PARAMETER_SIZE = "183M"
MODEL_CONTEXT_LENGTH = 2048

CHUNK_BYTES = 128 * 1024
MAX_RETRIES = 3

_UNSET: Any = object()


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


def runtime_status(
    runtime_dir: Path | None = None,
    *,
    frozen: bool | None = None,
    wheels: tuple[WheelSpec, ...] | None = _UNSET,
) -> dict[str, Any]:
    """PyTorch + safetensors + tokenizers çalışma zamanı paketlerinin durumunu döndürür."""
    missing = check_runtime_imports(runtime_dir)
    device = None
    if not missing:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            device = "cpu"
    is_frz = is_frozen() if frozen is None else bool(frozen)
    rt_wheels = get_runtime_wheels() if wheels is _UNSET else wheels
    has_auto = bool(rt_wheels)
    hint = ""
    if missing:
        if is_frz:
            # Paketlenmiş .exe kullanıcılarına asla pip komutu gösterme.
            if not has_auto:
                hint = "Bu platform için otomatik Tilvar çalışma paketleri bulunamadı."
        elif not has_auto:
            hint = (
                "Tilvar'ı yerel çalıştırmak için eksik Python paketleri var: "
                + ", ".join(missing)
                + '. Kurmak için: pip install torch safetensors "tokenizers>=0.20,<1.0"'
            )
    return {"ready": not missing, "missing": missing, "device": device, "hint": hint}


def _sha256_file(path: Path) -> str:
    return sha256_file(path)


class TilvarManager:
    """CaYaDev Tilvar yerel model ve çalışma paketlerini indirir, doğrular, kaldırır ve durumunu bildirir."""

    def __init__(
        self,
        data_dir: Path,
        *,
        base_url: str | None = None,
        files: tuple[ModelFileSpec, ...] = TILVAR_FILES,
        runtime_dir: Path | None = None,
        runtime_wheels: tuple[WheelSpec, ...] | None = _UNSET,
        frozen: bool | None = None,
        on_change: Callable[[], None] | None = None,
        on_unload: Callable[[], None] | None = None,
    ):
        self.data_dir = Path(data_dir)
        self.model_dir = self.data_dir / "models" / "tilvar-v1"
        self.runtime_dir = Path(runtime_dir) if runtime_dir is not None else runtime_dir_for(self.data_dir)
        self.base_url = (base_url or os.environ.get("TILVAR_HF_BASE_URL") or DEFAULT_HF_BASE_URL).rstrip("/")
        self.files = files
        self.runtime_wheels: tuple[WheelSpec, ...] | None = (
            get_runtime_wheels() if runtime_wheels is _UNSET else runtime_wheels
        )
        self._frozen = is_frozen() if frozen is None else bool(frozen)
        self.model_bytes = sum(f.size for f in files)
        self.runtime_bytes = sum(w.size for w in self.runtime_wheels) if self.runtime_wheels else 0
        self.total_bytes = self.model_bytes
        self._active_total_bytes = self.model_bytes
        self._on_change = on_change
        self._on_unload = on_unload
        self._task: asyncio.Task | None = None
        self._cancel = asyncio.Event()
        self._state = "idle"  # idle | downloading | verifying | extracting | ready | cancelled | error
        self._phase = ""  # "" | "runtime" | "model"
        self._downloaded = 0
        self._current_file = ""
        self._error = ""

        # Önceden indirilmiş çalışma zamanı varsa başlangıçta sys.path / DLL yoluna ekle.
        if self.runtime_dir.is_dir():
            activate_runtime(self.runtime_dir)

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

    def is_runtime_installed(self) -> bool:
        return is_runtime_installed(self.runtime_dir, self.runtime_wheels)

    def needs_runtime_download(self) -> bool:
        if not self.runtime_wheels:
            return False
        rt = runtime_status(self.runtime_dir, frozen=self._frozen, wheels=self.runtime_wheels)
        return not rt["ready"]

    def _installing(self) -> bool:
        return self._task is not None and not self._task.done()

    def status(self) -> dict[str, Any]:
        installed = self.is_installed()
        installing = self._installing()
        rt = runtime_status(self.runtime_dir, frozen=self._frozen, wheels=self.runtime_wheels)
        rt_installed = self.is_runtime_installed()
        rt_needed = (not rt["ready"]) and bool(self.runtime_wheels)
        state = self._state
        if not installing:
            if installed and rt["ready"] and state not in ("error",):
                state = "ready"
            elif installed and not rt["ready"] and state == "ready":
                state = "idle"
            elif not installed and state == "ready":
                state = "idle"
        if installing:
            total = self._active_total_bytes
        else:
            total = (0 if installed else self.model_bytes) + (self.runtime_bytes if rt_needed else 0)
            if total == 0:
                total = self.model_bytes
        downloaded = total if (installed and rt["ready"] and not installing) else min(self._downloaded, total)
        pct = round((downloaded / total) * 100.0, 1) if total > 0 else 0.0
        return {
            "model_id": MODEL_ID,
            "version": MODEL_VERSION,
            "display_name": MODEL_DISPLAY_NAME,
            "parameter_size": MODEL_PARAMETER_SIZE,
            "context_length": MODEL_CONTEXT_LENGTH,
            "installed": installed,
            "installing": installing,
            "state": state,
            "phase": self._phase if installing else "",
            "percent": 100.0 if (installed and rt["ready"] and not installing) else pct,
            "downloaded_bytes": downloaded,
            "total_bytes": total,
            "size_bytes": self.model_bytes,
            "model_bytes": self.model_bytes,
            "runtime_bytes": self.runtime_bytes,
            "runtime_needed": rt_needed,
            "runtime_installed": rt_installed,
            "runtime_path": str(self.runtime_dir),
            "frozen": self._frozen,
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
        rt_needed = self.needs_runtime_download()
        if self.is_installed() and not force and not rt_needed:
            self._state = "ready"
            self._error = ""
            return self.status()
        install_rt = bool(self.runtime_wheels) and (force or rt_needed)
        install_model = force or not self.is_installed()
        self._cancel = asyncio.Event()
        self._error = ""
        self._state = "downloading"
        self._phase = "runtime" if install_rt else "model"
        self._current_file = ""
        self._downloaded = 0
        self._active_total_bytes = (self.runtime_bytes if install_rt else 0) + (
            self.model_bytes if install_model else 0
        )
        self._task = asyncio.create_task(
            self._run_install(force=force, install_runtime=install_rt, install_model=install_model)
        )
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

    async def remove(self, *, remove_runtime_dir: bool = False) -> dict[str, Any]:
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
        if remove_runtime_dir:
            remove_runtime(self.runtime_dir)
        self._state = "idle"
        self._phase = ""
        self._downloaded = 0
        self._current_file = ""
        self._error = ""
        if self._on_change:
            self._on_change()
        return self.status()

    async def remove_runtime_only(self) -> dict[str, Any]:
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
        remove_runtime(self.runtime_dir)
        self._state = "idle"
        self._phase = ""
        self._downloaded = 0
        self._current_file = ""
        self._error = ""
        if self._on_change:
            self._on_change()
        return self.status()

    async def _run_install(
        self,
        force: bool = False,
        install_runtime: bool = False,
        install_model: bool = True,
    ) -> None:
        try:
            completed_bytes = 0
            timeout = httpx.Timeout(connect=20.0, read=60.0, write=30.0, pool=10.0)
            async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
                if install_runtime and self.runtime_wheels:
                    completed_bytes = await self._install_runtime_wheels(client, completed_bytes, force=force)
                    if self._cancel.is_set():
                        self._state = "cancelled"
                        return
                if install_model:
                    completed_bytes = await self._install_model_files(client, completed_bytes, force=force)
                    if self._cancel.is_set():
                        self._state = "cancelled"
                        return
            self._state = "ready"
            self._phase = ""
            self._current_file = ""
            self._error = ""
            log.info(
                "CaYaDev Tilvar (%s) kurulumu tamamlandı (model=%s, runtime=%s)",
                MODEL_VERSION,
                self.model_dir,
                self.runtime_dir,
            )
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

    async def _install_runtime_wheels(
        self, client: httpx.AsyncClient, completed_bytes: int, *, force: bool
    ) -> int:
        assert self.runtime_wheels is not None
        self._phase = "runtime"
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        wheels_cache = self.runtime_dir / ".wheels"
        wheels_cache.mkdir(parents=True, exist_ok=True)
        if force:
            (self.runtime_dir / ".runtime.json").unlink(missing_ok=True)
        for wheel in self.runtime_wheels:
            if self._cancel.is_set():
                return completed_bytes
            part = wheels_cache / (wheel.filename + ".part")
            if force:
                part.unlink(missing_ok=True)
            await self._download_url(client, wheel.url, wheel.filename, wheel.size, part, completed_bytes)
            if self._cancel.is_set():
                return completed_bytes
            self._state = "verifying"
            self._current_file = wheel.filename
            digest = await asyncio.to_thread(_sha256_file, part)
            if digest != wheel.sha256:
                part.unlink(missing_ok=True)
                raise RuntimeError(
                    f"{wheel.filename} SHA-256 doğrulaması başarısız (beklenen {wheel.sha256[:12]}…, "
                    f"alınan {digest[:12]}…). Lütfen tekrar indirin."
                )
            self._state = "extracting"
            self._current_file = wheel.filename
            await asyncio.to_thread(extract_wheel, part, self.runtime_dir)
            part.unlink(missing_ok=True)
            completed_bytes += wheel.size
            self._downloaded = completed_bytes
        shutil.rmtree(wheels_cache, ignore_errors=True)
        write_runtime_marker(self.runtime_dir, self.runtime_wheels)
        activate_runtime(self.runtime_dir)
        log.info("Tilvar çalışma paketleri kuruldu ve etkinleştirildi: %s", self.runtime_dir)
        return completed_bytes

    async def _install_model_files(
        self, client: httpx.AsyncClient, completed_bytes: int, *, force: bool
    ) -> int:
        self._phase = "model"
        self.model_dir.mkdir(parents=True, exist_ok=True)
        if force and self.manifest_path.exists():
            self.manifest_path.unlink(missing_ok=True)
        for spec in self.files:
            if self._cancel.is_set():
                return completed_bytes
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
            url = f"{self.base_url}/{spec.name}"
            await self._download_url(client, url, spec.name, spec.size, part, completed_bytes)
            if self._cancel.is_set():
                return completed_bytes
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
        return completed_bytes

    async def _download_url(
        self,
        client: httpx.AsyncClient,
        url: str,
        label: str,
        expected_size: int,
        part: Path,
        base_bytes: int,
    ) -> None:
        last_err: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            if self._cancel.is_set():
                return
            self._state = "downloading"
            self._current_file = label
            existing = part.stat().st_size if part.is_file() else 0
            if existing > expected_size:
                part.unlink(missing_ok=True)
                existing = 0
            if existing == expected_size:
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
        raise RuntimeError(f"{label} indirilemedi ({last_err})")
