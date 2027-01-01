"""Model registry: manual models from config + models auto-discovered on endpoints."""
from __future__ import annotations

import asyncio
import logging
import time

from ..config import AppConfig, EndpointConfig
from ..types import BackendError, ResolvedModel
from .base import ChatBackend
from .mock import MockBackend
from .ollama import OllamaBackend
from .openai_compat import OpenAICompatBackend
from .tilvar_llamacpp import TilvarLlamaCppBackend
from .tilvar_local import TilvarLocalBackend

log = logging.getLogger("tilvar.models")

_BACKENDS = {"ollama": OllamaBackend, "openai": OpenAICompatBackend, "tilvar": TilvarLlamaCppBackend, "tilvar_local": TilvarLocalBackend, "mock": MockBackend}

_BUILTIN_TILVAR_EP = EndpointConfig(id="tilvar-local", type="tilvar_local", base_url="", auto_discover=True, num_ctx=2048)


def create_backend(ep: EndpointConfig, tilvar_manager=None) -> ChatBackend:
    if ep.type == "tilvar_local":
        return TilvarLocalBackend(ep, manager=tilvar_manager)
    return _BACKENDS[ep.type](ep)


class ModelRegistry:
    def __init__(self, config_getter, cache_seconds: float = 30.0, tilvar_manager=None):
        self._cfg = config_getter
        self.cache_seconds = cache_seconds
        self._tilvar_manager = tilvar_manager
        self._discovered: dict[str, tuple[float, list[str]]] = {}
        self._status: dict[str, str] = {}
        self._overrides: dict[str, ChatBackend] = {}  # tests can inject backends
        self._info: dict[tuple[str, str], tuple[float, dict]] = {}
        self._details: dict[str, dict[str, dict]] = {}  # endpoint -> model name -> /api/tags details

    @property
    def config(self) -> AppConfig:
        return self._cfg()

    def set_backend(self, endpoint_id: str, backend: ChatBackend) -> None:
        self._overrides[endpoint_id] = backend

    def backend_for(self, endpoint_id: str) -> ChatBackend:
        if endpoint_id in self._overrides:
            return self._overrides[endpoint_id]
        ep = self.config.endpoint(endpoint_id)
        if ep is None and endpoint_id == _BUILTIN_TILVAR_EP.id and self._tilvar_manager is not None:
            ep = _BUILTIN_TILVAR_EP
        if ep is None:
            raise BackendError(f"Uç nokta bulunamadı: {endpoint_id}", 404)
        return create_backend(ep, tilvar_manager=self._tilvar_manager)

    def invalidate(self) -> None:
        self._discovered.clear()

    async def _discover(self, ep: EndpointConfig, force: bool = False) -> list[str]:
        cached = self._discovered.get(ep.id)
        if cached and not force and time.time() - cached[0] < self.cache_seconds:
            return cached[1]
        try:
            be = self.backend_for(ep.id)
            if hasattr(be, "list_models_detailed"):
                det = await asyncio.wait_for(be.list_models_detailed(), timeout=5)
                self._details[ep.id] = {d["name"]: d for d in det}
                names = [d["name"] for d in det]
            else:
                names = await asyncio.wait_for(be.list_models(), timeout=5)
            self._status[ep.id] = "ok"
        except Exception as e:  # endpoint down: just no discovered models
            names = []
            self._status[ep.id] = f"ulaşılamadı: {type(e).__name__}"
            log.warning("Model listesi alınamadı (%s, %s): %s", ep.id, ep.base_url, e)
        self._discovered[ep.id] = (time.time(), names)
        return names

    async def model_info(self, m: ResolvedModel) -> dict:
        """{"capabilities": [...], "context_length": int|None}; cached 10 min (short negative cache on failure)."""
        ep = self.config.endpoint(m.endpoint_id)
        if ep is None and m.endpoint_id == _BUILTIN_TILVAR_EP.id and self._tilvar_manager is not None:
            ep = _BUILTIN_TILVAR_EP
        if ep is None:
            return {"capabilities": [], "context_length": None}
        if ep.type == "mock":
            caps = ["completion", "tools"] + (["vision"] if "vision" in m.id else [])
            return {"capabilities": caps, "context_length": 32768 if "bigctx" in m.id else None}
        key = (ep.id, m.backend_model)
        hit = self._info.get(key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        try:
            info = await asyncio.wait_for(self.backend_for(ep.id).model_info(m.backend_model), timeout=8)
            ok = True
        except Exception as e:
            log.warning("Model bilgisi alınamadı (%s): %s", m.backend_model, type(e).__name__)
            info, ok = {"capabilities": [], "context_length": None, "unknown": True}, False
        self._info[key] = (time.time() if ok else time.time() - 570, info)
        return info

    async def loaded(self) -> list[dict]:
        """Models resident in Ollama with their context length: [{"id", "context_length"}] (UI ids)."""
        out = []
        models = await self.list_models()
        for ep in self.config.endpoints:
            if ep.type != "ollama" or not ep.enabled:
                continue
            be = self.backend_for(ep.id)
            if not hasattr(be, "loaded_models"):
                continue
            try:
                rows = await asyncio.wait_for(be.loaded_models(), timeout=4)
            except Exception:
                continue
            for r in rows:
                ids = [m.id for m in models if m.endpoint_id == ep.id and m.backend_model == r["name"]]
                out.append({"id": ids[0] if ids else r["name"], "name": r["name"], "context_length": r.get("context_length")})
        return out

    async def supports_vision(self, m: ResolvedModel) -> bool:
        """Config flag first; otherwise ask the backend (Ollama /api/show capabilities), cached."""
        if m.vision is not None:
            return m.vision
        return "vision" in (await self.model_info(m))["capabilities"]

    async def warm_up(self, m: ResolvedModel, num_ctx: int | None = None) -> bool:
        ep = self.config.endpoint(m.endpoint_id)
        if ep is None and m.endpoint_id == _BUILTIN_TILVAR_EP.id and self._tilvar_manager is not None:
            ep = _BUILTIN_TILVAR_EP
        if ep is None:
            return False
        info = await self.model_info(m)
        want = int(num_ctx or m.options.get("num_ctx") or ep.num_ctx or 8192)
        mx = info.get("context_length")
        ctx = min(want, mx) if mx else want
        return await self.backend_for(ep.id).warm_up(m.backend_model, num_ctx=ctx)

    def endpoint_status(self) -> dict[str, str]:
        return dict(self._status)

    async def list_models(self, force: bool = False) -> list[ResolvedModel]:
        cfg = self.config
        out: list[ResolvedModel] = []
        seen: set[str] = set()
        for m in cfg.models:
            ep = cfg.endpoint(m.endpoint)
            if not m.enabled or ep is None or not ep.enabled:
                continue
            out.append(ResolvedModel(id=m.id, endpoint_id=m.endpoint, backend_model=m.model, adapter=m.adapter,
                                     adapter_options=m.adapter_options, options=m.options,
                                     display_name=m.display_name or m.id, vision=m.vision))
            seen.add(m.id)
        eps = [e for e in cfg.endpoints if e.enabled and e.auto_discover]
        if self._tilvar_manager is not None and not any(e.type == "tilvar_local" for e in cfg.endpoints):
            eps = [_BUILTIN_TILVAR_EP] + eps
        results = await asyncio.gather(*(self._discover(e, force) for e in eps))
        for ep, names in zip(eps, results):
            for n in names:
                mid = f"{ep.discover_prefix}{n}"
                if mid in seen:
                    continue
                seen.add(mid)
                disp = "Tilvar v1" if ep.type == "tilvar_local" else f"{n} ({ep.id})"
                out.append(ResolvedModel(id=mid, endpoint_id=ep.id, backend_model=n, adapter=ep.adapter,
                                         display_name=disp, discovered=True, vision=ep.vision))
        return out

    def details(self, m: ResolvedModel) -> dict:
        return self._details.get(m.endpoint_id, {}).get(m.backend_model, {})

    async def resolve(self, model_id: str | None) -> ResolvedModel:
        model_id = model_id or self.config.default_model
        if model_id and ":" not in model_id:  # "qwen3" means "qwen3:latest" in Ollama
            for m in await self.list_models():
                if m.id == model_id:
                    return m
            for m in await self.list_models():
                if m.id == model_id + ":latest":
                    return m
        models = await self.list_models()
        for m in models:
            if m.id == model_id:
                return m
        models = await self.list_models(force=True)
        for m in models:
            if m.id == model_id:
                return m
        if not model_id and models:
            return models[0]
        raise BackendError(f"Model bulunamadı: {model_id}. Kullanılabilir modeller: GET /v1/models", 404)
