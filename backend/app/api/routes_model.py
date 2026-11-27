"""Endpoint ``GET /model/info`` (T3.7).

Menampilkan versi/metrik model ML, status LLM, dan statistik blocklist untuk
halaman Metodologi. Bentuk respons mengikuti ``04_API_SPEC.md §3``.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.analyzers.blocklist import blocklist_stats
from app.core.config import Settings, get_settings
from app.ml_runtime import get_ml_runtime

router = APIRouter(tags=["model"])


class ModelMetrics(BaseModel):
    """Metrik evaluasi model (null bila tidak tersedia)."""

    precision: float | None = None
    recall: float | None = None
    f1: float | None = None
    roc_auc: float | None = None


class ModelDataset(BaseModel):
    """Ringkasan dataset latih/uji."""

    source: str | None = None
    n_train: int | None = None
    n_test: int | None = None


class ModelDetail(BaseModel):
    """Info satu model; objek ini ``null`` bila model tidak dimuat."""

    version: str
    trained_on: str | None = None
    dataset: ModelDataset | None = None
    metrics: ModelMetrics | None = None


class LlmDetail(BaseModel):
    """Status provider LLM (fitur Should; ``none`` = nonaktif)."""

    provider: str
    model: str
    enabled: bool


class BlocklistDetail(BaseModel):
    """Statistik blocklist lokal."""

    entries: int
    updated_at: datetime | None = None


class ModelInfoResponse(BaseModel):
    """Respons ``GET /model/info``."""

    url_model: ModelDetail | None
    text_model: ModelDetail | None
    llm: LlmDetail
    blocklist: BlocklistDetail


@router.get("/model/info", response_model=ModelInfoResponse)
def model_info(settings: Annotated[Settings, Depends(get_settings)]) -> ModelInfoResponse:
    """Info model ML, LLM, dan blocklist.

    Selalu 200. Model yang belum tersedia dikembalikan sebagai ``null`` agar
    frontend bisa menampilkan status "belum tersedia" tanpa memperlakukan
    endpoint sebagai error.
    """
    info = get_ml_runtime().model_info()
    entries, updated_at = blocklist_stats()
    return ModelInfoResponse(
        url_model=info.get("url_model"),
        text_model=info.get("text_model"),
        llm=LlmDetail(
            provider=settings.llm_provider,
            model=settings.llm_model,
            enabled=settings.llm_provider != "none",
        ),
        blocklist=BlocklistDetail(entries=entries, updated_at=updated_at),
    )
