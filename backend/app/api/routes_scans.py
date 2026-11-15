"""Endpoint riwayat & statistik (T1.4): GET /scans, /scans/{id}, DELETE, /stats, ekspor."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app import schemas
from app.core.errors import ValidationError
from app.db import crud
from app.db.session import get_db

router = APIRouter(tags=["scans"])


@router.get("/scans", response_model=schemas.ScanListResponse)
def list_scans(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    type_: str | None = Query(None, alias="type"),
    verdict: str | None = Query(None),
    q: str | None = Query(None),
) -> schemas.ScanListResponse:
    """Daftar riwayat dengan filter type/verdict/q + paginasi."""
    total, items = crud.list_scans(
        db, limit=limit, offset=offset, type_=type_, verdict=verdict, q=q
    )
    return schemas.ScanListResponse(total=total, items=[crud.to_list_item(s) for s in items])


@router.get("/stats", response_model=schemas.StatsResponse)
def stats(db: Annotated[Session, Depends(get_db)]) -> schemas.StatsResponse:
    """Ringkasan jumlah scan per verdict & tipe."""
    return crud.get_stats(db)


@router.get("/scans/{scan_id}", response_model=schemas.ScanResult)
def get_scan(scan_id: UUID, db: Annotated[Session, Depends(get_db)]) -> schemas.ScanResult:
    """Detail satu scan."""
    return crud.to_scan_result(crud.get_scan(db, scan_id))


@router.delete("/scans/{scan_id}", status_code=204)
def delete_scan(scan_id: UUID, db: Annotated[Session, Depends(get_db)]) -> None:
    """Hapus scan beserta indikator & extracted_urls (cascade)."""
    crud.delete_scan(db, scan_id)


@router.get("/scans/{scan_id}/export")
def export_scan(
    scan_id: UUID, db: Annotated[Session, Depends(get_db)], format: str = Query("json")
) -> JSONResponse:
    """Ekspor ScanResult sebagai unduhan. Saat ini hanya `format=json`.

    `format` lain (mis. `pdf`, Could) belum didukung -> 422 (bukan diam-diam
    mengembalikan JSON yang membingungkan klien).
    """
    if format.lower() != "json":
        raise ValidationError(
            f"format '{format}' belum didukung. Gunakan format=json.",
        )
    result = crud.to_scan_result(crud.get_scan(db, scan_id))
    return JSONResponse(
        content=result.model_dump(mode="json", by_alias=True),
        headers={"Content-Disposition": f'attachment; filename="phishlens-{scan_id}.json"'},
    )
