from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from flask import Flask, g, request
from waitress import serve

from routes.web import web
from src.retrieval import warm_corpus_cache

PROJECT_ROOT = Path(__file__).resolve().parent

def create_app(dataset_dir: Path | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        DATASET_DIR=dataset_dir or PROJECT_ROOT / "dataset",
        TEMPLATES_AUTO_RELOAD=True,
    )
    for folder in ("pdf", "docx", "txt"):
        (app.config["DATASET_DIR"] / folder).mkdir(parents=True, exist_ok=True)
    app.register_blueprint(web)

    @app.template_filter("num_id")
    def _format_num_id(value: float | int, decimals: int = 4) -> str:
        return f"{float(value):.{decimals}f}".replace(".", ",")

    @app.before_request
    def _track_request_start() -> None:
        g.request_started_at = time.perf_counter()

    @app.after_request
    def _log_request(response):
        if not app.testing and request.path != "/favicon.ico":
            elapsed = time.perf_counter() - getattr(g, "request_started_at", time.perf_counter())
            query = request.args.get("q")
            target = f"{request.path}?q={query!r}" if query else request.path
            app.logger.info("%s %s -> %s (%.3fs)", request.method, target, response.status_code, elapsed)
        return response

    return app

app = create_app()

def _preload_corpus(dataset_dir: Path) -> None:
    started = time.perf_counter()
    print("[Revio] Memuat indeks korpus dataset...", flush=True)
    try:
        state = warm_corpus_cache(dataset_dir)
        elapsed = time.perf_counter() - started
        print(
            f"[Revio] Indeks siap: {len(state['valid_documents'])} dokumen valid "
            f"({len(state['errors'])} gagal) dalam {elapsed:.2f} detik.",
            flush=True,
        )
    except Exception as exc:
        print(f"[Revio] Gagal memuat indeks korpus: {exc}", flush=True)

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    print("[Revio] Menjalankan server di http://127.0.0.1:5000 ...", flush=True)
    print("[Revio] Buka http://127.0.0.1:5000 di browser (Tekan Ctrl+C untuk berhenti).", flush=True)
    threading.Thread(
        target=_preload_corpus,
        args=(app.config["DATASET_DIR"],),
        daemon=True,
    ).start()
    serve(app, host="127.0.0.1", port=5000, threads=4)
