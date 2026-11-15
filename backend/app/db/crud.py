"""CRUD scan (T1.4). Semua query lewat ORM/parameterized (anti SQL injection)."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import schemas
from app.analyzer import ScanDraft
from app.core.errors import NotFoundError
from app.db.models import ExtractedUrl, Indicator, Scan


def create_scan(db: Session, draft: ScanDraft) -> Scan:
    """Simpan ScanDraft + indikator + extracted_urls dalam satu transaksi."""
    scan = Scan(
        type=draft.type,
        input_preview=draft.input_preview,
        input_hash=draft.input_hash,
        target_url=draft.target_url,
        verdict=draft.verdict,
        risk_score=draft.risk_score,
        scores=draft.scores,
        ml_info=draft.ml_info or None,
        llm_info=draft.llm_info or None,
        email_details=draft.email_details,
        recommendations=draft.recommendations,
        duration_ms=draft.duration_ms,
    )
    scan.indicators = [
        Indicator(
            code=i.code,
            category=i.category,
            severity=i.severity,
            weight=i.weight,
            title=i.title,
            description=i.description,
            evidence=i.evidence,
        )
        for i in draft.indicators
    ]
    scan.extracted_urls = [
        ExtractedUrl(url=e["url"], risk_score=e["risk_score"], verdict=e["verdict"])
        for e in draft.extracted_urls
    ]
    db.add(scan)
    db.commit()
    db.refresh(scan)  # ambil server defaults (id UUID, created_at)
    return scan


def get_scan(db: Session, scan_id) -> Scan:
    """Ambil satu scan atau raise NotFoundError."""
    scan = db.get(Scan, scan_id)
    if scan is None:
        raise NotFoundError("Scan tidak ditemukan.")
    return scan


def delete_scan(db: Session, scan_id) -> None:
    """Hapus scan (indikator & extracted_urls ikut terhapus via cascade)."""
    scan = db.get(Scan, scan_id)
    if scan is None:
        raise NotFoundError("Scan tidak ditemukan.")
    db.delete(scan)
    db.commit()


def list_scans(
    db: Session,
    *,
    limit: int = 20,
    offset: int = 0,
    type_: str | None = None,
    verdict: str | None = None,
    q: str | None = None,
) -> tuple[int, list[Scan]]:
    """Daftar scan dengan filter & paginasi. Kembalikan (total, items)."""
    stmt = select(Scan)
    count_stmt = select(func.count(Scan.id))
    if type_:
        stmt = stmt.where(Scan.type == type_)
        count_stmt = count_stmt.where(Scan.type == type_)
    if verdict:
        stmt = stmt.where(Scan.verdict == verdict)
        count_stmt = count_stmt.where(Scan.verdict == verdict)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Scan.input_preview.ilike(like))
        count_stmt = count_stmt.where(Scan.input_preview.ilike(like))
    total = int(db.execute(count_stmt).scalar() or 0)
    stmt = stmt.order_by(Scan.created_at.desc()).limit(limit).offset(offset)
    items = list(db.execute(stmt).scalars())
    return total, items


def get_stats(db: Session) -> schemas.StatsResponse:
    """Ringkasan jumlah scan per verdict dan per tipe."""
    total = int(db.execute(select(func.count(Scan.id))).scalar() or 0)
    by_verdict = {"safe": 0, "suspicious": 0, "phishing": 0}
    for v, c in db.execute(select(Scan.verdict, func.count(Scan.id)).group_by(Scan.verdict)):
        by_verdict[v] = int(c)
    by_type = {"url": 0, "email": 0, "message": 0}
    for t, c in db.execute(select(Scan.type, func.count(Scan.id)).group_by(Scan.type)):
        by_type[t] = int(c)
    return schemas.StatsResponse(total=total, by_verdict=by_verdict, by_type=by_type)


def _as_dt(value) -> datetime:
    """Fallback datetime (client hanya melihat; DB selalu mengisi created_at)."""
    return value or datetime.now()


def to_scan_result(scan: Scan) -> schemas.ScanResult:
    """Ubah model DB -> skema respons ScanResult (kontrak 04_API_SPEC.md)."""
    ml_info = scan.ml_info or {}
    llm_info = scan.llm_info or {}
    return schemas.ScanResult(
        id=scan.id,
        type=scan.type,
        created_at=_as_dt(scan.created_at),
        input_preview=scan.input_preview,
        target_url=scan.target_url,
        verdict=scan.verdict,
        risk_score=scan.risk_score,
        scores=schemas.Scores(
            **{k: (scan.scores or {}).get(k) for k in ("rule", "ml", "intel", "llm_adjust")}
        ),
        indicators=[
            schemas.IndicatorOut(
                id=i.code,
                category=i.category,
                severity=i.severity,
                weight=i.weight,
                title=i.title,
                description=i.description,
                evidence=i.evidence,
            )
            for i in scan.indicators
        ],
        ml=schemas.MlInfo(
            available=bool(ml_info.get("available", False)),
            model_version=ml_info.get("model_version"),
            probability=ml_info.get("probability"),
        ),
        extracted_urls=[
            schemas.ExtractedUrlOut(url=e.url, risk_score=e.risk_score, verdict=e.verdict)
            for e in scan.extracted_urls
        ],
        llm=schemas.LlmInfo(
            enabled=bool(llm_info.get("enabled", False)),
            provider=llm_info.get("provider", "none"),
            scam_type=llm_info.get("scam_type"),
            explanation=llm_info.get("explanation"),
            recommendations=llm_info.get("recommendations", []) or [],
            error=llm_info.get("error"),
        ),
        recommendations=scan.recommendations or [],
        email=schemas.EmailDetails(**scan.email_details) if scan.email_details else None,
        duration_ms=scan.duration_ms,
    )


def to_list_item(scan: Scan) -> schemas.ScanListItem:
    """Ubah model DB -> item ringkas untuk riwayat."""
    return schemas.ScanListItem(
        id=scan.id,
        type=scan.type,
        verdict=scan.verdict,
        risk_score=scan.risk_score,
        input_preview=scan.input_preview,
        created_at=_as_dt(scan.created_at),
    )
