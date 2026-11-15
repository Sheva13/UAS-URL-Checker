"""Titik masuk aplikasi FastAPI PhishLens.

Merakit app: konfigurasi, CORS, dan router /api/v1.
Jalankan dev: `cd backend && uvicorn app.main:app --reload`
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_meta
from app.core.config import get_settings

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    """Buat dan konfigurasi instance FastAPI."""
    settings = get_settings()

    # Fallback ke INFO bila LOG_LEVEL tidak dikenal, agar startup tidak crash.
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(level=log_level)

    application = FastAPI(
        title="PhishLens API",
        description="Deteksi phishing untuk URL, email (.eml), dan pesan teks.",
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    application.include_router(routes_meta.router, prefix=API_PREFIX)

    return application


app = create_app()
