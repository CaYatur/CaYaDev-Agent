"""Start Tilvar: python -m tilvar [--host H] [--port P] [--config PATH] [--demo]

Terminal chat: python -m tilvar chat [--model ID] [--think] [--no-tools] [--config PATH]
"""
from __future__ import annotations

import argparse
import os
import sys


def main() -> None:
    if sys.version_info < (3, 11):
        sys.exit("Tilvar için Python 3.11 veya üstü gerekli.")
    if len(sys.argv) > 1 and sys.argv[1] == "chat":
        from .cli_chat import main as chat_main
        chat_main(sys.argv[2:])
        return
    ap = argparse.ArgumentParser(prog="tilvar", description="Tilvar ajan sunucusu ve sohbet arayüzü")
    ap.add_argument("--config", help="Yapılandırma dosyası (varsayılan: config.yaml)")
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    ap.add_argument("--demo", action="store_true", help="Varsayılan modeli sahte (mock) model yap; Ollama gerekmez")
    args = ap.parse_args()
    if args.config:
        os.environ["TILVAR_CONFIG"] = args.config

    import uvicorn

    from .app import create_app
    from .config import ConfigStore, EndpointConfig, ModelConfig

    store = ConfigStore()
    if args.demo:
        cfg = store.config
        if not any(e.type == "mock" for e in cfg.endpoints):
            cfg.endpoints.append(EndpointConfig(id="mock", type="mock", base_url="", auto_discover=False))
        if not any(m.id == "tilvar-mock" for m in cfg.models):
            ep = next(e.id for e in cfg.endpoints if e.type == "mock")
            cfg.models.append(ModelConfig(id="tilvar-mock", endpoint=ep, model="tilvar-mock",
                                          display_name="Sahte model (mock)"))
        cfg.default_model = "tilvar-mock"
        cfg.server.debug = True
    host = args.host or store.config.server.host
    port = args.port or store.config.server.port
    app = create_app(store)
    print(f"\n  {store.config.app.name} çalışıyor:  http://{'127.0.0.1' if host in ('0.0.0.0', '::') else host}:{port}\n"
          f"  OpenAI uyumlu API: http://{host}:{port}/v1\n")
    uvicorn.run(app, host=host, port=port, log_config=None, loop="asyncio")


if __name__ == "__main__":
    main()
