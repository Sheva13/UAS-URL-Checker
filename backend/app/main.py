"""Titik masuk aplikasi FastAPI PhishLens.

Merakit app: konfigurasi, CORS, router /api/v1, dan penangan error terpusat.
Jalankan dev: `cd backend && uvicorn app.main:app --reload`
"""

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import routes_analyze, routes_meta, routes_model, routes_scans
from app.core.config import get_settings
from app.core.errors import AppError

API_PREFIX = "/api/v1"
log = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Buat dan konfigurasi instance FastAPI."""
    settings = get_settings()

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
    application.include_router(routes_model.router, prefix=API_PREFIX)
    application.include_router(routes_analyze.router, prefix=API_PREFIX)
    application.include_router(routes_scans.router, prefix=API_PREFIX)

    @application.exception_handler(AppError)
    async def _handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        """Error aplikasi terstruktur (tanpa stack trace)."""
        return JSONResponse(
            status_code=exc.http_status,
            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )

    @application.exception_handler(RequestValidationError)
    async def _handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        """Validasi request -> 422 dengan format error standar."""
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Input tidak valid.",
                    # jsonable_encoder: objek di ctx (mis. ValueError) tidak selalu
                    # bisa di-serialize JSON -> amankan agar handler tidak error.
                    "details": jsonable_encoder(exc.errors()),
                }
            },
        )

    @application.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
        """Jaring pengaman terakhir: log detail, kirim pesan generik tanpa stack trace."""
        log.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "Terjadi kesalahan internal.",
                    "details": [],
                }
            },
        )

    return application


app = create_app()
