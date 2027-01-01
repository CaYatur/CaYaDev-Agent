r"""CaYaDev Agent masaüstü uygulaması.

FastAPI sunucusunu arka planda (127.0.0.1) başlatır ve arayüzü kendi penceresinde
(pywebview + Microsoft Edge WebView2) açar. Veriler ve ayarlar:
    %LOCALAPPDATA%\CaYaDev Agent   (CAYADEV_HOME ortam değişkeniyle değiştirilebilir)

Çalıştırma (kaynak koddan):  python -m desktop      veya   python desktop/launcher.py
Ortam değişkenleri: CAYADEV_HOME (veri klasörü), CAYADEV_PORT (sabit port), CAYADEV_DEBUG=1 (geliştirici araçları)
"""
from __future__ import annotations

import sys

# PyInstaller ile paketlenmiş uygulamada sys.executable bu exe'dir. Uygulama kendi içinden
# "python -c <kod>" çalıştırmak isterse (ör. yedek klasör seçici) exe tekrar açılmasın:
# kodu bu süreçte çalıştırıp çık.
if getattr(sys, "frozen", False) and len(sys.argv) >= 3 and sys.argv[1] == "-c":
    _code = sys.argv[2]
    sys.argv = ["-c", *sys.argv[3:]]
    try:
        exec(compile(_code, "<string>", "exec"), {"__name__": "__main__"})
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001
        sys.exit(1)
    sys.exit(0)

import json
import logging
import os
import re
import socket
import threading
import time
import urllib.request
from pathlib import Path

APP_NAME = "CaYaDev Agent"
APP_ID = "CaYaDevAgent"
DEFAULT_DESKTOP_PORT = 8810  # 8800 = geliştirme sunucusu; masaüstü uygulaması onunla çakışmasın
FROZEN = getattr(sys, "frozen", False)
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

log = logging.getLogger("cayadev.desktop")


# ---------------------------------------------------------------- yollar
def app_home() -> Path:
    env = os.environ.get("CAYADEV_HOME")
    if env:
        p = Path(env)
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
        p = Path(base) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def _setup_logging(home: Path) -> None:
    logs = home / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    f = open(logs / "desktop.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    # Pencereli exe'de stdout/stderr yoktur (None); print/uvicorn çökmesin diye dosyaya yönlendir.
    if sys.stdout is None or FROZEN:
        sys.stdout = f
    if sys.stderr is None or FROZEN:
        sys.stderr = f
    h = logging.StreamHandler(f)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    log.propagate = False


def _example_config() -> Path | None:
    for p in (BUNDLE_DIR / "config.example.yaml", Path(__file__).resolve().parent.parent / "config.example.yaml"):
        if p.exists():
            return p
    return None


def _yaml_path(p: Path) -> str:
    return "'" + str(p).replace("'", "''") + "'"


def ensure_config(home: Path) -> Path:
    """config.yaml yoksa örnekten oluştur; data_dir her zaman mutlak ve home altında olsun."""
    cfg = home / "config.yaml"
    data = home / "data"
    data.mkdir(parents=True, exist_ok=True)
    if not cfg.exists():
        ex = _example_config()
        text = ex.read_text(encoding="utf-8") if ex else "server:\n  host: 127.0.0.1\n  port: 8810\n  data_dir: data\n"
        text = re.sub(r"(?m)^(\s*port:\s*)8800\b", r"\g<1>%d" % DEFAULT_DESKTOP_PORT, text, count=1)
        text = re.sub(r"(?m)^(\s*data_dir:\s*)[^#\n]*", lambda m: m.group(1) + _yaml_path(data) + "  ", text, count=1)
        text = _pick_first_model(text)
        cfg.write_text(text, encoding="utf-8")
        log.info("İlk çalıştırma: %s oluşturuldu", cfg)
    else:
        import yaml
        try:
            raw = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001
            raw = {}
        dd = str(((raw.get("server") or {}).get("data_dir")) or "data")
        if not Path(dd).is_absolute():
            # göreli yol uygulama klasörüne (Program dosyaları) gider; home altına sabitle
            abs_dd = (home / dd).resolve()
            text = cfg.read_text(encoding="utf-8")
            new, n = re.subn(r"(?m)^(\s*data_dir:\s*)[^#\n]*", lambda m: m.group(1) + _yaml_path(abs_dd) + "  ", text, count=1)
            if n:
                cfg.write_text(new, encoding="utf-8")
                log.info("data_dir mutlak yola çevrildi: %s", abs_dd)
    return cfg


PREFERRED_MODELS = ("qwen3.5:4b", "qwen3:4b", "qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b", "qwen3.5:9b", "gemma3:4b", "llama3.1:8b")


def _pick_first_model(text: str) -> str:
    """İlk çalıştırmada varsayılan modeli Ollama'da gerçekten yüklü olan bir modele ayarla."""
    m = re.search(r"(?m)^\s*model:\s*([^\s#]+)", text)
    alias_target = m.group(1).strip("'\"") if m else ""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as r:
            names = [x.get("name", "") for x in json.loads(r.read().decode("utf-8")).get("models", [])]
    except Exception:  # noqa: BLE001
        return text
    names = [n for n in names if n and "embed" not in n.lower()]
    if not names or alias_target in names:
        return text
    pick = next((p for p in PREFERRED_MODELS if p in names), names[0])
    log.info("Varsayılan model: %s (Ollama'da yüklü)", pick)
    if m:
        text = text[:m.start(1)] + pick + text[m.end(1):]
        text = text.replace("geçici: " + alias_target, "geçici: " + pick)
    return text


# ---------------------------------------------------------------- tek örnek
_mutex = None


def acquire_single_instance() -> bool:
    global _mutex
    if sys.platform != "win32":
        return True
    import ctypes
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = ctypes.c_void_p
    _mutex = k.CreateMutexW(None, False, "Local\\" + APP_ID + "SingleInstance")
    return k.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def focus_existing_window() -> bool:
    if sys.platform != "win32":
        return False
    import ctypes
    u = ctypes.windll.user32
    for _ in range(20):  # ilk örnek henüz pencere açıyor olabilir
        h = u.FindWindowW(None, APP_NAME)
        if h:
            u.ShowWindow(h, 9)  # SW_RESTORE
            u.SetForegroundWindow(h)
            return True
        time.sleep(0.25)
    return False


def message_box(text: str, title: str = APP_NAME, flags: int = 0x10) -> int:
    if sys.platform == "win32":
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None, text, title, flags | 0x40000)  # MB_TOPMOST
    print(text, file=sys.stderr)
    return 0


# ---------------------------------------------------------------- sunucu
def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def choose_port(preferred: int) -> int:
    if preferred and _port_free(preferred):
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, cfg_path: Path):
        os.environ["TILVAR_CONFIG"] = str(cfg_path)
        import uvicorn

        from tilvar.app import create_app
        from tilvar.config import ConfigStore

        self.store = ConfigStore(path=cfg_path)
        env_port = os.environ.get("CAYADEV_PORT")
        preferred = int(env_port) if env_port and env_port.isdigit() else int(self.store.config.server.port or DEFAULT_DESKTOP_PORT)
        if preferred == 8800 and not env_port:
            preferred = DEFAULT_DESKTOP_PORT
        self.port = choose_port(preferred)
        self.app = create_app(self.store)
        self.uv = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_config=None,
                                                loop="asyncio", timeout_graceful_shutdown=5))
        self.thread = threading.Thread(target=self._run, name="cayadev-server", daemon=True)
        self.error: BaseException | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def _run(self) -> None:
        try:
            self.uv.run()
        except BaseException as e:  # noqa: BLE001
            self.error = e
            log.exception("Sunucu durdu")

    def start(self) -> None:
        log.info("Sunucu başlatılıyor: %s", self.url)
        self.thread.start()

    def wait_ready(self, timeout: float = 90.0) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.error is not None or not self.thread.is_alive():
                return False
            try:
                with urllib.request.urlopen(self.url + "health", timeout=2) as r:
                    if r.status == 200:
                        return True
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.2)
        return False

    def active_runs(self) -> int:
        try:
            st = self.app.state.tilvar
            n = sum(1 for ev in st.runs.values() if not ev.is_set())
            n += sum(1 for ev in getattr(st.bots, "ui_runs", {}).values() if not ev.is_set())
            return n
        except Exception:  # noqa: BLE001
            return 0

    def stop(self, timeout: float = 12.0) -> None:
        log.info("Sunucu kapatılıyor")
        self.uv.should_exit = True
        self.thread.join(timeout)
        if self.thread.is_alive():
            self.uv.force_exit = True
            self.thread.join(3)


# ---------------------------------------------------------------- pencere
SPLASH = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#0b0b0c;color:#a1a1aa;font-family:'Segoe UI',Inter,sans-serif}
.w{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px}
.l{width:64px;height:64px;border-radius:14px;overflow:hidden}
.t{color:#f4f4f5;font-size:18px;font-weight:600;letter-spacing:.2px}
.b{width:160px;height:3px;background:#1d1d20;border-radius:2px;overflow:hidden}
.b i{display:block;width:40%;height:100%;background:#dc2626;animation:m 1.1s ease-in-out infinite}
@keyframes m{0%{transform:translateX(-100%)}100%{transform:translateX(250%)}}
.s{font-size:13px}
</style></head><body><div class="w"><div class="l">__LOGO__</div><div class="t">CaYaDev Agent</div>
<div class="b"><i></i></div><div class="s">Başlatılıyor...</div></div></body></html>"""


def _logo_svg() -> str:
    for p in (BUNDLE_DIR / "tilvar" / "static" / "cayadev-mark.svg",
              Path(__file__).resolve().parent.parent / "tilvar" / "static" / "cayadev-mark.svg"):
        if p.exists():
            s = p.read_text(encoding="utf-8")
            return re.sub(r'width="[^"]+" height="[^"]+"', 'width="64" height="64" viewBox="0 0 198.8 198.8"', s, count=1)
    return ""



def _run_smoke_tilvar(home: Path, args: list[str]) -> int:
    """Paketlenmiş .exe içinde Tilvar çalışma paketleri + model indirme ve çıkarım doğrulaması."""
    import asyncio
    import traceback

    report_path = None
    if "--smoke-report" in args:
        idx = args.index("--smoke-report")
        if idx + 1 < len(args):
            report_path = Path(args[idx + 1])
    skip_model = "--smoke-runtime-only" in args
    result: dict = {
        "ok": False,
        "frozen": FROZEN,
        "python": sys.version,
        "home": str(home),
    }
    try:
        from tilvar.tilvar_manager import TilvarManager
        from tilvar.tilvar_runtime import current_runtime_tag, activate_runtime

        result["tag"] = list(current_runtime_tag())
        data_dir = home / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        mgr = TilvarManager(data_dir)
        result["initial_status"] = mgr.status()

        async def _do():
            if skip_model:
                # Yalnızca çalışma paketlerini indir ve aç
                mgr._cancel = asyncio.Event()
                await mgr._run_install(force=False, install_runtime=True, install_model=False)
                return mgr.status()
            mgr.start_install(force=False)
            return await mgr.wait_install()

        t0 = time.time()
        final_st = asyncio.run(_do())
        result["install_seconds"] = round(time.time() - t0, 2)
        result["final_status"] = final_st
        if final_st.get("error"):
            raise RuntimeError(f"Kurulum hatası: {final_st['error']}")

        activate_runtime(mgr.runtime_dir)
        import torch
        import safetensors
        import tokenizers

        result["versions"] = {
            "torch": getattr(torch, "__version__", "?"),
            "safetensors": getattr(safetensors, "__version__", "?"),
            "tokenizers": getattr(tokenizers, "__version__", "?"),
        }
        result["cuda"] = bool(torch.cuda.is_available())
        # Basit tensör doğrulaması
        x = torch.tensor([1.0, 2.0, 3.0])
        result["tensor_sum"] = float(x.sum().item())

        if not skip_model:
            from tilvar.backends.tilvar_local import TilvarLocalBackend
            from tilvar.config import EndpointConfig

            ep = EndpointConfig(id="tilvar-local", type="tilvar_local", base_url="", auto_discover=True, num_ctx=2048)
            backend = TilvarLocalBackend(ep, manager=mgr)
            t1 = time.time()
            _, _, _, dev = backend._get_loaded()
            result["load_seconds"] = round(time.time() - t1, 2)
            result["device"] = dev

            async def _gen():
                parts = []
                toks = 0
                t2 = time.time()
                async for ch in backend.stream_chat(
                    "tilvar",
                    [{"role": "user", "content": "Merhaba, sen kimsin?"}],
                    None,
                    {"max_tokens": 32, "temperature": 0.0},
                ):
                    if ch.text:
                        parts.append(ch.text)
                    if isinstance(ch.usage, dict) and ch.usage.get("completion_tokens"):
                        toks = int(ch.usage["completion_tokens"])
                gen_s = max(time.time() - t2, 1e-6)
                return "".join(parts).strip(), toks, gen_s

            text, toks, gen_s = asyncio.run(_gen())
            result["generation"] = {
                "tokens": toks,
                "seconds": round(gen_s, 3),
                "tok_per_s": round(toks / gen_s, 1) if toks else 0.0,
                "text": text,
            }
            if not text:
                raise RuntimeError("Tilvar boş metin üretti")

        result["ok"] = True
        log.info("Tilvar smoke testi BAŞARILI: %s", json.dumps(result, ensure_ascii=False))
    except Exception as e:
        result["error"] = str(e)
        result["traceback"] = traceback.format_exc()
        log.exception("Tilvar smoke testi BAŞARISIZ")
    finally:
        payload = json.dumps(result, indent=2, ensure_ascii=False)
        if report_path is not None:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(payload, encoding="utf-8")
        try:
            print(payload)
        except Exception:
            pass
    return 0 if result["ok"] else 1


def main() -> int:
    import multiprocessing
    multiprocessing.freeze_support()
    home = app_home()
    _setup_logging(home)
    if "--smoke-tilvar" in sys.argv:
        return _run_smoke_tilvar(home, sys.argv[1:])
    log.info("---- %s başlıyor (frozen=%s, home=%s)", APP_NAME, FROZEN, home)

    if not acquire_single_instance():
        log.info("Zaten açık; mevcut pencere öne getiriliyor")
        focus_existing_window()
        return 0

    try:
        import webview
    except Exception as e:  # noqa: BLE001
        log.exception("pywebview yüklenemedi")
        message_box("Pencere bileşeni yüklenemedi: %s\n\nMicrosoft Edge WebView2 Runtime kurulu olmalı." % e)
        return 1

    cfg_path = ensure_config(home)
    try:
        server = Server(cfg_path)
    except Exception as e:  # noqa: BLE001
        log.exception("Sunucu hazırlanamadı")
        message_box("CaYaDev Agent başlatılamadı:\n%s\n\nAyrıntılar: %s" % (e, home / "logs" / "desktop.log"))
        return 1
    server.start()
    (home / "instance.json").write_text(json.dumps({"pid": os.getpid(), "port": server.port}), encoding="utf-8")

    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    window = webview.create_window(APP_NAME, html=SPLASH.replace("__LOGO__", _logo_svg()), width=1280, height=840,
                                   min_size=(720, 520), background_color="#0b0b0c", text_select=True)

    def on_closing():
        n = server.active_runs()
        if n:
            r = message_box("Devam eden %d cevap var. Kapatırsan yarıda kalacak.\n\nYine de kapatılsın mı?" % n,
                            flags=0x4 | 0x30 | 0x100)  # YESNO | WARNING | DEFBUTTON2
            if r != 6:  # IDYES
                return False
        return True

    window.events.closing += on_closing

    def boot():
        if server.wait_ready():
            log.info("Hazır: %s", server.url)
            window.load_url(server.url)
        else:
            err = server.error or "zaman aşımı"
            log.error("Sunucu hazır olmadı: %s", err)
            window.load_html("<body style='background:#0b0b0c;color:#f4f4f5;font-family:Segoe UI;padding:40px'>"
                             "<h3>Sunucu başlatılamadı</h3><p style='color:#a1a1aa'>%s</p><p style='color:#71717a'>Log: %s</p></body>"
                             % (str(err).replace("<", "&lt;"), home / "logs"))

    storage = home / "webview"
    storage.mkdir(exist_ok=True)
    debug = os.environ.get("CAYADEV_DEBUG") == "1"
    try:
        webview.start(boot, gui="edgechromium" if sys.platform == "win32" else None, debug=debug,
                      private_mode=False, storage_path=str(storage))
    finally:
        server.stop()
        try:
            (home / "instance.json").unlink()
        except OSError:
            pass
        log.info("Kapandı")
    return 0


if __name__ == "__main__":
    code = main()
    logging.shutdown()
    os._exit(code)
