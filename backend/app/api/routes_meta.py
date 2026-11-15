"""Endpoint meta (health, dsb). Lihat 04_API_SPEC.md §1 & §3.

Pada skeleton (T0.2) komponen db/ml/blocklist belum terhubung, jadi statusnya
"unknown". Fase 1 dst. akan mengisi status komponen nyata. `status` sengaja "ok"
selama belum ada komponen yang gagal (lihat 04_API_SPEC.md §3).
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings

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


@router.get("/health", response_model=HealthResponse)
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Status komponen sistem. `status` = ok | degraded (503 bila DB gagal)."""
    llm_status = "disabled" if settings.llm_provider == "none" else settings.llm_provider
    return HealthResponse(
        status="ok",
        components=HealthComponents(
            db="unknown",
            ml="unknown",
            llm=llm_status,
            blocklist="unknown",
        ),
    )
