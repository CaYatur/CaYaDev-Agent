"""Built-in catalog of well-known MCP servers (one-click add in Settings > MCP).

Every package/command below was checked on npm / PyPI (see README). Nothing is invented:
  npm : @modelcontextprotocol/server-filesystem, -memory, -sequential-thinking, @brave/brave-search-mcp-server, @playwright/mcp
  PyPI: mcp-server-time, mcp-server-fetch, mcp-server-git
  HTTP: GitHub's hosted MCP endpoint (https://api.githubcopilot.com/mcp/, needs a personal access token)
The old @modelcontextprotocol/server-github, -puppeteer and -brave-search npm packages are archived/deprecated and NOT used.
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from typing import Any, Callable

from .config import McpServerConfig

STARTUP_TIMEOUT = 120.0  # first run downloads the package (npx / uvx), so be generous

RUNTIME_HINTS = {
    "npx": "Node.js bulunamadı. https://nodejs.org adresinden Node.js (LTS) kurun, sonra uygulamayı yeniden başlatın.",
    "uvx": "uv bulunamadı. PowerShell'de 'winget install --id=astral-sh.uv -e' veya 'pip install uv' ile kurun, sonra uygulamayı yeniden başlatın.",
}


@dataclass
class PresetField:
    name: str
    label: str
    kind: str = "arg"      # arg: command-line argument | env: environment variable | header: HTTP header
    secret: bool = False
    required: bool = False
    default: str = ""
    env_name: str = ""     # for kind=env / header name for kind=header
    flag: str = ""         # for kind=arg: "--repository" (value follows as separate arg); empty = positional
    template: str = "{value}"  # header/env value template, e.g. "Bearer {value}"
    placeholder: str = ""


@dataclass
class Preset:
    id: str
    title: str
    description: str
    icon: str                       # key into the UI icon set
    runtime: str                    # npx | uvx | http
    command: str = ""
    args: list[str] = field(default_factory=list)
    url: str = ""
    sensitive: bool = True          # personal data / local access -> closed to external API keys
    fields: list[PresetField] = field(default_factory=list)
    auto_enable: bool = False       # enabled on first run when runtime exists and no config is needed
    note: str = ""
    category: str = "Diğer"         # Dosya | Web | Geliştirici | Veri | Diğer (MCP connect screen filter)

    @property
    def local(self) -> bool:
        """Runs on the user's PC through npx/uvx (shown in the connect screen); http presets are cloud services."""
        return self.runtime in ("npx", "uvx")

    @property
    def needs_config(self) -> bool:
        return any(f.required for f in self.fields)


PRESETS: list[Preset] = [
    Preset("time", "Zaman ve saat dilimi", "Saat dilimleri arasında dönüşüm ve güncel saat bilgisi (mcp-server-time).",
           "clock", "uvx", "uvx", ["mcp-server-time"], sensitive=False, auto_enable=True,
           fields=[PresetField("timezone", "Yerel saat dilimi", "arg", flag="--local-timezone", default="Europe/Istanbul")]),
    Preset("sequential-thinking", "Adım adım düşünme", "Karmaşık problemleri adımlara bölerek düşünme aracı (server-sequential-thinking).",
           "brain", "npx", "npx", ["-y", "@modelcontextprotocol/server-sequential-thinking"], sensitive=False, auto_enable=True),
    Preset("fetch", "Web sayfası getirme (fetch)", "URL içeriğini indirip metne/Markdown'a çevirir (mcp-server-fetch).",
           "globe", "uvx", "uvx", ["mcp-server-fetch"], sensitive=True, auto_enable=True,
           note="Bu sunucu Tilvar'ın SSRF korumasını kullanmaz (yerel ağ adreslerine erişebilir); bu yüzden 'kişisel/yerel' sayılır "
                "ve dış API anahtarlarına varsayılan olarak KAPALIDIR. Dış anahtarlar için url_reader aracı kullanılmalıdır."),
    Preset("memory", "Bellek (bilgi grafı)", "Kullanıcı hakkındaki bilgileri kalıcı bir bilgi grafında saklar (server-memory).",
           "brain", "npx", "npx", ["-y", "@modelcontextprotocol/server-memory"], sensitive=True,
           fields=[PresetField("memory_file", "Bellek dosyası yolu (opsiyonel)", "env", env_name="MEMORY_FILE_PATH", placeholder=r"D:\Veri\bellek.jsonl")]),
    Preset("filesystem", "Dosya sistemi", "Seçtiğiniz klasörde dosya okuma, yazma, arama ve listeleme (server-filesystem).",
           "folder", "npx", "npx", ["-y", "@modelcontextprotocol/server-filesystem"], sensitive=True,
           fields=[PresetField("folder", "İzin verilen klasör", "arg", required=True, placeholder=r"D:\Belgeler")]),
    Preset("git", "Git deposu", "Bir Git deposunda durum, fark, günlük ve dal bilgisi okuma/işlem (mcp-server-git).",
           "branch", "uvx", "uvx", ["mcp-server-git"], sensitive=True,
           fields=[PresetField("repo", "Depo klasörü", "arg", flag="--repository", required=True, placeholder=r"D:\Projeler\depom")]),
    Preset("brave-search", "Brave Search", "Brave arama API'si ile web, haber ve yerel arama (@brave/brave-search-mcp-server).",
           "search", "npx", "npx", ["-y", "@brave/brave-search-mcp-server"], sensitive=False,
           fields=[PresetField("api_key", "Brave API anahtarı", "env", secret=True, required=True, env_name="BRAVE_API_KEY")]),
    Preset("playwright", "Tarayıcı (Playwright)", "Gerçek bir tarayıcıyla sayfa gezme, tıklama ve ekran okuma (@playwright/mcp).",
           "browser", "npx", "npx", ["-y", "@playwright/mcp@latest", "--headless"], sensitive=True,
           note="İlk kullanımda tarayıcı indirmeniz gerekebilir: npx playwright install chromium. Yerel ağa erişebildiği için sadece yerel arayüze açıktır."),
    Preset("github", "GitHub", "GitHub'ın resmi barındırılan MCP sunucusu: depolar, issue ve PR'lar (api.githubcopilot.com).",
           "github", "http", url="https://api.githubcopilot.com/mcp/", sensitive=True,
           fields=[PresetField("token", "GitHub kişisel erişim anahtarı (PAT)", "header", secret=True, required=True,
                               env_name="Authorization", template="Bearer {value}")]),
]
PRESETS += [
    Preset("markitdown", "Dosyayı Markdown'a çevir", "PDF, Word, Excel, PowerPoint ve görselleri metne/Markdown'a çevirir (markitdown-mcp).",
           "file", "uvx", "uvx", ["markitdown-mcp"], sensitive=True,
           note="Yerel dosya yollarını okuyabilir; sadece yerel arayüze açıktır."),
    Preset("sqlite", "SQLite veritabanı", "Bir SQLite dosyasında sorgu çalıştırma ve tablo inceleme (mcp-server-sqlite).",
           "database", "uvx", "uvx", ["mcp-server-sqlite"], sensitive=True,
           fields=[PresetField("db_path", "Veritabanı dosyası", "arg", flag="--db-path", required=True, placeholder=r"D:\Veri\uygulama.db")]),
    Preset("excel", "Excel çalışma kitapları", "Excel dosyalarını Excel kurulu olmadan oluşturma, okuma ve düzenleme (excel-mcp-server).",
           "table", "uvx", "uvx", ["excel-mcp-server", "stdio"], sensitive=True,
           fields=[PresetField("excel_path", "Çalışma klasörü (opsiyonel)", "env", env_name="EXCEL_FILES_PATH", placeholder=r"D:\Belgeler\Excel")]),
    Preset("desktop-commander", "Terminal ve dosya düzenleme", "Terminal komutları çalıştırma ve dosyaları düzenleme (@wonderwhy-er/desktop-commander).",
           "terminal", "npx", "npx", ["-y", "@wonderwhy-er/desktop-commander@latest"], sensitive=True,
           note="Güçlü bir araçtır: bilgisayarınızda komut çalıştırabilir. Sadece güvendiğiniz modellerle kullanın."),
]
_CATEGORY = {"filesystem": "Dosya", "markitdown": "Dosya", "fetch": "Web", "brave-search": "Web", "playwright": "Web", "github": "Geliştirici",
             "git": "Geliştirici", "desktop-commander": "Geliştirici", "sequential-thinking": "Geliştirici",
             "sqlite": "Veri", "excel": "Veri", "memory": "Veri", "time": "Diğer"}
for _p in PRESETS:
    _p.category = _CATEGORY.get(_p.id, "Diğer")
CATEGORIES = ["Dosya", "Web", "Geliştirici", "Veri", "Diğer"]
BY_ID = {p.id: p for p in PRESETS}


def find_runtime(runtime: str, which: Callable[[str], str | None] = shutil.which) -> str | None:
    """Path of npx / uvx, or None. On Windows npx is npx.cmd (shutil.which resolves it via PATHEXT)."""
    if runtime == "http":
        return "-"
    names = {"npx": ["npx", "npx.cmd"], "uvx": ["uvx", "uvx.exe"]}.get(runtime, [runtime])
    for n in names:
        p = which(n)
        if p:
            return p
    return None


def detect_runtimes(which: Callable[[str], str | None] = shutil.which) -> dict[str, dict[str, Any]]:
    out = {}
    for rt in ("npx", "uvx"):
        p = find_runtime(rt, which)
        out[rt] = {"available": bool(p), "path": p or "", "hint": "" if p else RUNTIME_HINTS[rt]}
    out["http"] = {"available": True, "path": "", "hint": ""}
    return out


def preset_to_server(preset: Preset, values: dict[str, str] | None = None, enabled: bool = True) -> McpServerConfig:
    """Convert a preset (+ user supplied field values) to a config entry. Raises ValueError (Turkish) on missing fields."""
    values = values or {}
    args = list(preset.args)
    env: dict[str, str] = {}
    headers: dict[str, str] = {}
    for f in preset.fields:
        v = str(values.get(f.name, f.default) or "").strip()
        if not v:
            if f.required:
                raise ValueError(f"'{f.label}' alanı zorunlu.")
            continue
        if f.kind == "arg":
            if f.flag:
                args.extend([f.flag, v])
            else:
                args.append(v)
        elif f.kind == "env":
            env[f.env_name] = f.template.format(value=v)
        else:
            headers[f.env_name] = f.template.format(value=v)
    return McpServerConfig(name=preset.id, preset=preset.id, transport="http" if preset.runtime == "http" else "stdio",
                           command=preset.command, args=args, env=env, url=preset.url, headers=headers,
                           enabled=enabled, sensitive=preset.sensitive, timeout=STARTUP_TIMEOUT)


def default_first_run_servers(which: Callable[[str], str | None] = shutil.which) -> list[McpServerConfig]:
    """Safe, no-config presets whose runtime exists. Applied once (config.mcp_presets_initialized)."""
    out = []
    for p in PRESETS:
        if p.auto_enable and not p.needs_config and find_runtime(p.runtime, which):
            out.append(preset_to_server(p))
    return out


def resolve_launch(command: str, args: list[str], os_name: str | None = None, which: Callable[[str], str | None] = shutil.which) -> tuple[str, list[str]]:
    """Windows: npx/uvx are .cmd shims that cannot be spawned directly -> run through 'cmd /c'."""
    os_name = os_name or os.name
    if os_name == "nt":
        resolved = which(command) or command
        if resolved.lower().endswith((".cmd", ".bat")) or command.lower() in ("npx", "npm", "npx.cmd"):
            return "cmd", ["/c", command, *args]
        return resolved, args
    return command, args
