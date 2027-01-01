"""FastAPI application: OpenAI-compatible API (/v1), chat UI API (/ui/api) and static UI."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from html import escape

from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .agent import Agent
from .auth import ApiKeyStore, RateLimiter
from .backends.registry import ModelRegistry
from .backends.tilvar_local import unload_local_model
from .tilvar_manager import TilvarManager
from .config import ConfigStore
from .db import Database
from .logging_setup import register_secrets, setup_logging
from .mcp_manager import McpManager
from .tools import ToolRegistry

STATIC_DIR = Path(__file__).resolve().parent / "static"
log = logging.getLogger("tilvar")


class AppState:
    def __init__(self, store: ConfigStore, db: Database | None = None, start_mcp: bool = True):
        self.store = store
        cfg = store.config
        self.db = db or Database(cfg.data_path() / "tilvar.db")
        self.keys = ApiKeyStore(self.db)
        self.limiter = RateLimiter()
        self.tilvar_manager = TilvarManager(cfg.data_path(), on_unload=unload_local_model)
        self.models = ModelRegistry(lambda: self.store.config, tilvar_manager=self.tilvar_manager)
        self.tilvar_manager._on_change = self.models.invalidate
        self.tools = ToolRegistry()
        self.mcp = McpManager(self.tools)
        self.agent = Agent(lambda: self.store.config, self.models, self.tools, services={"db": self.db, "config_path": self.store.path})
        self.start_mcp = start_mcp
        self.runs: dict[str, asyncio.Event] = {}  # running chat id -> cancel event (Stop button)
        self.run_bufs: dict = {}  # run id -> RunBuf (UI answers keep running server-side; clients re-attach)
        from .api_ui import mark_interrupted_runs
        mark_interrupted_runs(self.db)
        from .bots import BotManager
        self.bots = BotManager(self)
        register_secrets(cfg.secret_values())
        store.on_change(lambda c: (register_secrets(c.secret_values()), self.models.invalidate()))

    @property
    def config(self):
        return self.store.config


def create_app(store: ConfigStore | None = None, db: Database | None = None, start_mcp: bool = True,
               configure_logging: bool = True) -> FastAPI:
    store = store or ConfigStore()
    if configure_logging:
        setup_logging(store.config.data_path(), store.config.server.log_level)
    state = AppState(store, db, start_mcp)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if state.start_mcp:
            if not state.config.mcp_presets_initialized:
                from .mcp_presets import default_first_run_servers
                cfg = state.config.model_copy(deep=True)
                names = {m.name for m in cfg.mcp_servers}
                cfg.mcp_servers += [s for s in default_first_run_servers() if s.name not in names]
                cfg.mcp_presets_initialized = True
                state.store.save(cfg)
                log.info("İlk çalıştırma: hazır MCP sunucuları eklendi: %s", ", ".join(s.name for s in cfg.mcp_servers))
            if state.config.mcp_servers:
                await state.mcp.start(state.config.mcp_servers, wait=False)
        warm_task = None
        if any(e.enabled and e.type == "ollama" and e.warmup_on_start for e in state.config.endpoints):
            async def _warm():
                try:
                    m = await state.models.resolve(None)
                    ep = state.config.endpoint(m.endpoint_id)
                    if ep is not None and ep.type == "ollama" and ep.warmup_on_start:
                        ok = await state.models.warm_up(m)
                        log.info("Model ısıtma (%s): %s", m.id, "tamam" if ok else "başarısız")
                except Exception as e:  # noqa: BLE001
                    log.warning("Model ısıtma atlandı: %s", e)
            warm_task = asyncio.create_task(_warm())
        log.info("%s %s hazır.", state.config.app.name, __version__)
        yield
        if warm_task:
            warm_task.cancel()
        await state.mcp.stop()

    app = FastAPI(title=state.config.app.name, version=__version__, lifespan=lifespan, docs_url="/docs", redoc_url=None)
    app.state.tilvar = state
    if state.config.server.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=state.config.server.cors_origins,
                           allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

    from .api_openai import router as openai_router
    from .api_ui import router as ui_router
    app.include_router(openai_router)
    app.include_router(ui_router)
    from .api_img import router as img_router
    app.include_router(img_router)
    from .api_bots import router as bots_router
    app.include_router(bots_router)

    @app.exception_handler(Exception)
    async def unhandled(request, exc):
        log.exception("Beklenmeyen hata: %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"error": {"message": "Sunucu hatası oluştu.", "type": "server_error"}})

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": __version__}

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def index():
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        app_cfg = state.config.app
        html = html.replace("{{APP_NAME}}", escape(app_cfg.name)).replace("{{APP_TAGLINE}}", escape(app_cfg.tagline))
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    return app
