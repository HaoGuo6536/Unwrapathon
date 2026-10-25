"""Serve a run snapshot on loopback with optional live, verified questions."""

import argparse
import os
from pathlib import Path
from threading import Thread

import uvicorn

from unwrapathon.config import Settings, load_env, require_openai_key
from unwrapathon.log import get_logger
from unwrapathon.paths import processed_dir
from unwrapathon.report.api import create_app

logger = get_logger(__name__)


def _load_ask_embedder(app) -> None:
    try:
        from unwrapathon.embed.model import Embedder

        model_name = app.state.run.meta.embedding_model
        if model_name is None:
            raise ValueError("run has no embedding model")
        embedder = Embedder(model_name, fallback=None)
        embedder.load()
        app.state.ask_embedder = embedder
    except Exception as exc:  # noqa: BLE001 -- read endpoints remain available.
        logger.warning("Question model unavailable (%s); rehearsed questions remain available",
                       type(exc).__name__)
    finally:
        app.state.ask_model_loading = False


def main(argv: list[str] | None = None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--offline", action="store_true", help="Do not construct a live client")
    parser.add_argument("--no-ask-model", action="store_true", help="Do not load the question embedder")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")
    if not args.offline:
        require_openai_key()
    target = args.run if args.run is not None else processed_dir(args.dataset) / "run.json"
    settings = Settings()
    client = None
    if not args.offline:
        try:
            from unwrapathon.label.client import make_sync_client, resolve_provider

            client = make_sync_client(resolve_provider(settings), settings)
        except Exception as exc:  # noqa: BLE001 -- missing keys must not prevent serving cards.
            logger.warning("Live questions unavailable (%s); rehearsed questions remain available",
                           type(exc).__name__)
    app = create_app(target, client=client, settings=settings, offline=args.offline)
    # Without a client only rehearsed answers work, so the question model is not needed.
    if client is not None and not args.no_ask_model:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        app.state.ask_model_loading = True
        Thread(target=_load_ask_embedder, args=(app,), name="ask-model-loader", daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
