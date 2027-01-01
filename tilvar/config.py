"""Single-file configuration (config.yaml) with pydantic models.

The whole app reads its settings from one YAML file. The settings UI writes
changes back to the same file (a .bak copy of the previous version is kept).
"""
from __future__ import annotations

import os
import shutil
import threading
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, field_validator

ROOT_DIR = Path(__file__).resolve().parent.parent
EXAMPLE_CONFIG = ROOT_DIR / "config.example.yaml"


class AppSettings(BaseModel):
    """Product branding shown in the UI (page title, header, empty state, system prompt)."""

    name: str = "CaYaDev Agent"
    tagline: str = "Araçlarını kendi çalıştıran Türkçe yapay zekâ ajanı"


class ServerSettings(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8800
    data_dir: str = "data"
    log_level: str = "INFO"
    # CORS origins allowed for the /v1 API (browser based external callers).
    cors_origins: list[str] = Field(default_factory=list)
    debug: bool = False  # debug/test mode: the mock model is shown in the model picker


class EndpointConfig(BaseModel):
    """A model server (Ollama, llama.cpp server, any OpenAI compatible server, Tilvar on llama-server, or mock)."""

    id: str
    type: Literal["ollama", "openai", "tilvar", "tilvar_local", "mock"] = "ollama"
    base_url: str = "http://localhost:11434"
    api_key: str = ""  # only for type=openai servers that need it
    enabled: bool = True
    # List the models installed on the server automatically (Ollama: /api/tags, OpenAI: /models)
    auto_discover: bool = True
    discover_prefix: str = ""  # optional prefix for discovered model ids, e.g. "ollama/"
    adapter: str = "auto"  # default tool-call adapter for discovered models (auto = chosen from /api/show "tools")
    vision: bool | None = None  # default for discovered models (None = auto-detect)
    timeout: float = 300.0  # legacy (ignored): total timeouts were replaced by the idle-based ones below
    # --- Idle-based timeouts (a slow prefill / cold model load is not a hang) ---
    connect_timeout: float = 10.0  # TCP connect
    first_token_timeout: float = 300.0  # wait for the FIRST chunk: model load + prompt prefill
    idle_timeout: float = 120.0  # max silence between two chunks while streaming
    max_retries: int = 3  # connection errors / 5xx / model loading (only before any output was delivered)
    retry_backoff: float = 1.5  # seconds; doubles each attempt
    keep_alive: str = "15m"  # Ollama: keep the model loaded
    num_ctx: int = 8192  # context window we ask Ollama for (capped by the model's own limit)
    warmup_on_start: bool = False  # load the default model at startup
    warmup_on_select: bool = True  # load a model when it is selected in the UI
    think: bool | None = None  # None = off for thinking models; true = let reasoning models think (shown folded)
    options: dict[str, Any] = Field(default_factory=dict)  # default generation options


class ModelConfig(BaseModel):
    """A manually defined model. id is the public name (/v1/models, UI)."""

    id: str
    endpoint: str
    model: str  # model name on the backend server (e.g. qwen2.5:3b)
    display_name: str = ""
    adapter: str = "auto"  # auto | openai_tools | tagged_json | tilvar_template
    adapter_options: dict[str, Any] = Field(default_factory=dict)
    vision: bool | None = None  # None = auto-detect (Ollama /api/show), true/false = force
    options: dict[str, Any] = Field(default_factory=dict)  # temperature, num_ctx, ...
    enabled: bool = True


class AgentSettings(BaseModel):
    max_steps: int = 8
    timeout_seconds: float = 1800.0  # overall agent deadline (large; idle timeouts handle real stalls)
    tool_timeout_seconds: float = 30.0
    max_tool_result_chars: int = 12000
    download_max_bytes: int = 100 * 1024 * 1024  # download_file size cap; 0 = unlimited
    command_timeout_seconds: float = 120.0  # run_command timeout
    auto_run_commands: bool = False  # run_command without per-command approval (dangerous patterns still ask)
    # merge: default system prompt + caller's system message
    # caller_only: if the caller sends a system message use only that
    # off: never add the default system prompt
    system_prompt_mode: Literal["merge", "caller_only", "off"] = "merge"
    system_prompt: str = ""  # empty = built-in Turkish prompt (tilvar/prompts.py)
    parallel_tool_calls: bool = True
    # --- Ollama robustness ---
    max_output_tokens: int = 8192  # num_predict per step (0 = unlimited); cut-off answers are auto-continued
    max_continuations: int = 3  # done_reason=length -> "continue" turns, stitched together
    context_threshold: float = 0.75  # compact when the estimated prompt exceeds this share of num_ctx
    keep_recent_steps: int = 2  # tool steps kept verbatim when folding
    summarize: bool = True  # summarise older turns with the model itself
    chitchat_no_tools: bool = True  # do not offer tools for plain greetings
    max_offered_tools: int = 12  # trim the tool list to the relevant ones when more exist
    loop_limit: int = 3  # identical tool call this many times (nothing changed in between) -> stop calling tools
    keepalive_seconds: float = 10.0  # SSE keepalive comments to clients
    # questions about specific names / recent facts: force = run web_search first, nudge = only a hint, off
    auto_search: Literal["force", "nudge", "off"] = "force"


class ToolSettings(BaseModel):
    enabled: bool = True
    options: dict[str, Any] = Field(default_factory=dict)


class McpServerConfig(BaseModel):
    name: str
    transport: Literal["stdio", "http"] = "stdio"
    command: str = ""
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    cwd: str = ""
    url: str = ""
    headers: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    # MCP servers often touch personal data (files, mail, calendar), so they are
    # treated as sensitive by default: only the local chat UI can use them.
    sensitive: bool = True
    preset: str = ""  # id of the catalog preset this entry came from
    timeout: float = 30.0


class SecuritySettings(BaseModel):
    require_api_key: bool = True
    default_rate_limit_per_minute: int = 60
    # Even if a key lists a sensitive tool, it is refused unless this is true.
    allow_sensitive_tools_for_api_keys: bool = False
    # Project-folder file tools are local chat UI only. Set true AND project_files_api_root to expose them to /v1 API keys.
    project_files_for_api_keys: bool = False
    project_files_api_root: str = ""
    # Who counts as "local" for the chat UI and settings (/ui/api/*).
    local_networks: list[str] = Field(default_factory=lambda: ["127.0.0.1/32", "::1/128"])
    # URL reader (SSRF protection)
    url_reader_allowed_ports: list[int] = Field(default_factory=lambda: [80, 443, 8080, 8443])
    url_reader_max_bytes: int = 3_000_000
    url_reader_timeout_seconds: float = 15.0
    url_reader_max_redirects: int = 5
    # Extra networks the URL reader may reach. Keep empty! Only for fake-IP VPN/proxy setups
    # (e.g. Clash TUN mode resolves everything to 198.18.0.0/15).
    url_reader_allow_networks: list[str] = Field(default_factory=list)


class BotSettings(BaseModel):
    """Botlar modu. Limits are wide on purpose; at a limit the task is PAUSED (never killed)."""

    enabled: bool = True
    concurrency: int = 1  # parallel model generations across all bots (1 = one Ollama generation at a time)
    max_parallel: int = 2  # hard cap incl. the extra slot used only by bots with "Paralel çalışabilir"
    limit_enabled: bool = True
    max_messages_per_task: int = 100  # inter-bot messages per root task (missing/None/0 -> 100; use limit_enabled to disable)

    @field_validator("max_messages_per_task", mode="before")
    @classmethod
    def _default_limit(cls, v):
        try:
            v = int(v) if v is not None else 0
        except (TypeError, ValueError):
            v = 0
        return v if v >= 1 else 100
    continue_allowance: int = 50  # "Devam et" grants this many more messages
    loop_detection: bool = True
    loop_rounds: int = 3  # near-identical messages between the same pair with no tool/file progress
    loop_similarity: float = 0.9
    max_depth: int = 12  # delegation depth
    wait_timeout_seconds: float = 3600.0  # send_to_bot(wait=true)
    run_timeout_seconds: float = 3600.0  # one bot turn
    pair_allowlist: list[list[str]] = Field(default_factory=list)  # [["arastirmaci","yazar"]] -> no limit between them
    expose_api: bool = False  # list bots as "bot:<slug>" models on /v1


class OllamaSettings(BaseModel):
    max_parallel: int = 1  # Sohbet answers generated at the same time; the rest wait in a queue ("Sırada")


class AppConfig(BaseModel):
    app: AppSettings = Field(default_factory=AppSettings)
    server: ServerSettings = Field(default_factory=ServerSettings)
    default_model: str = ""
    endpoints: list[EndpointConfig] = Field(default_factory=list)
    models: list[ModelConfig] = Field(default_factory=list)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    tools: dict[str, ToolSettings] = Field(default_factory=dict)
    mcp_servers: list[McpServerConfig] = Field(default_factory=list)
    mcp_presets_initialized: bool = False  # first-run auto-enable of safe presets done
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    bots: BotSettings = Field(default_factory=BotSettings)
    ollama: OllamaSettings = Field(default_factory=OllamaSettings)

    def endpoint(self, endpoint_id: str) -> EndpointConfig | None:
        return next((e for e in self.endpoints if e.id == endpoint_id), None)

    def tool_settings(self, name: str) -> ToolSettings:
        return self.tools.get(name) or ToolSettings()

    def data_path(self) -> Path:
        p = Path(self.server.data_dir)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    def secret_values(self) -> list[str]:
        """Secrets from the config, used by the log redactor."""
        out = [e.api_key for e in self.endpoints if e.api_key]
        for m in self.mcp_servers:
            out.extend(v for v in m.env.values() if v)
            out.extend(v for v in m.headers.values() if v)
        for t in self.tools.values():
            for k, v in t.options.items():
                if isinstance(v, str) and v and ("key" in k.lower() or "token" in k.lower()):
                    out.append(v)
        return [s for s in out if len(s) >= 6]


class ConfigStore:
    """Loads/saves config.yaml; thread safe; keeps a .bak of the previous file."""

    def __init__(self, path: str | Path | None = None, config: AppConfig | None = None):
        self.path = Path(path or os.environ.get("TILVAR_CONFIG") or ROOT_DIR / "config.yaml")
        self._lock = threading.RLock()
        self._listeners: list = []
        if config is not None:
            self.config = config
            self._persist = False
        else:
            self._persist = True
            if not self.path.exists() and EXAMPLE_CONFIG.exists():
                shutil.copy(EXAMPLE_CONFIG, self.path)
            self.config = self._load()

    def _load(self) -> AppConfig:
        if not self.path.exists():
            return AppConfig()
        with open(self.path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        return AppConfig.model_validate(raw)

    def reload(self) -> AppConfig:
        with self._lock:
            self.config = self._load()
            return self.config

    def save(self, new_config: AppConfig) -> None:
        with self._lock:
            self.config = new_config
            if self._persist:
                if self.path.exists():
                    shutil.copy(self.path, self.path.with_suffix(self.path.suffix + ".bak"))
                tmp = self.path.with_suffix(".tmp")
                data = new_config.model_dump(mode="json")
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write("# Yapılandırma - ayarlar ekranı bu dosyayı günceller.\n")
                    f.write("# Açıklamalı örnek için config.example.yaml dosyasına bakın.\n")
                    yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
                os.replace(tmp, self.path)
        for cb in list(self._listeners):
            cb(new_config)

    def on_change(self, cb) -> None:
        self._listeners.append(cb)
