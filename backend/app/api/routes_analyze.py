"""Endpoint analisis (T2.6/T4.2/T4.5). Rate limit diterapkan per-router."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app import analyzer, schemas
from app.core.config import Settings, get_settings
from app.core.errors import (
    PayloadTooLargeError,
    ServiceUnavailableError,
    UnsupportedMediaTypeError,
    ValidationError,
)
from app.core.ratelimit import rate_limit
from app.db import crud
from app.db.session import get_db

router = APIRouter(tags=["analyze"], dependencies=[Depends(rate_limit)])


def _save_and_return(draft, db: Session) -> schemas.ScanResult:
    """Simpan draft ke DB lalu bungkus sebagai ScanResult. DB gagal -> 503."""
    try:
        scan = crud.create_scan(db, draft)
    except Exception as exc:  # noqa: BLE001 - apapun kegagalan DB -> 503 terstruktur
        raise ServiceUnavailableError("Gagal menyimpan hasil analisis.") from exc
    return crud.to_scan_result(scan)


@router.post("/analyze/url", response_model=schemas.ScanResult)
def analyze_url(
    body: schemas.AnalyzeUrlRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> schemas.ScanResult:
    """Analisis URL (rule + intel + ML) lalu simpan."""
    draft = analyzer.scan_url(body.url, settings=settings, db=db, use_llm=body.use_llm)
    return _save_and_return(draft, db)


@router.post("/analyze/message", response_model=schemas.ScanResult)
def analyze_message(
    body: schemas.AnalyzeMessageRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> schemas.ScanResult:
    """Analisis pesan teks (rule + ekstraksi URL + ML teks) lalu simpan."""
    draft = analyzer.scan_message(body.text, settings=settings, db=db, use_llm=body.use_llm)
    return _save_and_return(draft, db)


@router.post("/analyze/email", response_model=schemas.ScanResult)
def analyze_email(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(description="File email .eml")],
    use_llm: bool = True,
) -> schemas.ScanResult:
    """Analisis file `.eml`. Batas ukuran -> 413, bukan .eml -> 415."""
    name = (file.filename or "").lower()
    if not name.endswith(".eml"):
        raise UnsupportedMediaTypeError("File harus berformat .eml")

    raw = file.file.read(settings.max_eml_bytes + 1)
    if raw is None:
        raw = b""
    if len(raw) > settings.max_eml_bytes:
        raise PayloadTooLargeError(f"Ukuran file melebihi batas {settings.max_eml_bytes} byte.")
    if not raw:
        raise ValidationError("File email kosong atau tidak dapat dibaca.")

    draft = analyzer.scan_email(raw, settings=settings, db=db, use_llm=use_llm)
    return _save_and_return(draft, db)
