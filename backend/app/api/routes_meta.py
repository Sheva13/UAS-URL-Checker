"""Endpoint meta (health, dsb). Lihat 04_API_SPEC.md §1 & §3.

`/health` melakukan pemeriksaan ringan: DB (best-effort), status ML, LLM, blocklist.
Pemeriksaan DB tidak pernah membuat endpoint crash (kegagalan -> "unknown").
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.db.session import engine
from app.ml_runtime import get_ml_runtime

router = APIRouter(tags=["meta"])


class HealthComponents(BaseModel):
    """Status tiap komponen sistem."""

    db: str
    ml: str
    llm: str
    blocklist: str


class HealthResponse(BaseModel):
    """Skema respons GET /health sesuai 04_API_SPEC.md §3."""

    status: Literal["ok", "degraded"]
    components: HealthComponents


def _db_status() -> str:
    """Cek koneksi DB singkat. Kegagalan apa pun -> 'unknown' (tidak crash)."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "unknown"


@router.get("/health", response_model=HealthResponse)
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Status komponen sistem.

    `status` = `degraded` bila komponen **non-kritis** bermasalah (DB tak terjangkau
    atau model ML belum tersedia). Komponen non-kritis tidak menggagalkan endpoint;
    503 khusus DB hanya relevan bila DB benar-benar diperlukan (lihat 04_API_SPEC §3).
    """
    llm_status = "disabled" if settings.llm_provider == "none" else settings.llm_provider
    db_status = _db_status()
    ml = get_ml_runtime()
    # getattr menjaga kompatibilitas dengan runtime lama/fake yang hanya punya `available`.
    url_ok = getattr(ml, "url_available", ml.available)
    text_ok = getattr(ml, "text_available", ml.available)
    if url_ok and text_ok:
        ml_status = "ok"
    elif url_ok or text_ok:
        ml_status = "partial"
    else:
        ml_status = "unavailable"

    degraded = db_status != "ok" or ml_status != "ok"
    return HealthResponse(
        status="degraded" if degraded else "ok",
        components=HealthComponents(
            db=db_status,
            ml=ml_status,
            llm=llm_status,
            blocklist="ok",
        ),
    )
