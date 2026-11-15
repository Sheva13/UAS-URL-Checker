"""Model SQLAlchemy (SQLAlchemy 2.0) — sesuai 05_DATABASE_ERD.md.

Catatan scope:
- Tabel Must: scans, indicators, extracted_urls, domain_cache.
- Tabel `feedback` (dokumen menandai "Could (C2)") sengaja BELUM dibuat agar
  scope MVP tetap ketat; akan ditambahkan bila fitur feedback diminta.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base declarative untuk semua model."""


class Scan(Base):
    """Satu hasil analisis (URL/email/pesan)."""

    __tablename__ = "scans"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    input_preview: Mapped[str] = mapped_column(Text, nullable=False)
    input_hash: Mapped[str] = mapped_column(Text, nullable=False)  # SHA-256 input asli
    # URL utuh (tanpa masking) khusus type=url, karena URL adalah objek analisis.
    target_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    verdict: Mapped[str] = mapped_column(Text, nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    scores: Mapped[dict] = mapped_column(JSONB, nullable=False)  # {rule, ml, intel, llm_adjust}
    ml_info: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    llm_info: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    email_details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    recommendations: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    indicators: Mapped[list["Indicator"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    extracted_urls: Mapped[list["ExtractedUrl"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("type IN ('url','email','message')", name="ck_scans_type"),
        CheckConstraint("verdict IN ('safe','suspicious','phishing')", name="ck_scans_verdict"),
        CheckConstraint("risk_score BETWEEN 0 AND 100", name="ck_scans_risk_score"),
    )


# Index untuk scans (created_at DESC & pencarian type+verdict).
Index("ix_scans_created_at", Scan.created_at.desc())
Index("ix_scans_type_verdict", Scan.type, Scan.verdict)


class Indicator(Base):
    """Satu indikator/alasan yang terpicu pada sebuah scan."""

    __tablename__ = "indicators"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    scan_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(Text, nullable=False)  # URL_TYPOSQUAT, EML_SPF_FAIL
    category: Mapped[str] = mapped_column(Text, nullable=False)  # url|email|message|intel|ml
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    weight: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)

    scan: Mapped["Scan"] = relationship(back_populates="indicators")

    __table_args__ = (
        CheckConstraint(
            "severity IN ('info','low','medium','high','critical')",
            name="ck_indicators_severity",
        ),
        Index("ix_indicators_scan", "scan_id"),
    )


class ExtractedUrl(Base):
    """URL yang diekstrak dari email/pesan, beserta hasil analisisnya."""

    __tablename__ = "extracted_urls"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    scan_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    verdict: Mapped[str] = mapped_column(Text, nullable=False)

    scan: Mapped["Scan"] = relationship(back_populates="extracted_urls")

    __table_args__ = (
        CheckConstraint("verdict IN ('safe','suspicious','phishing')", name="ck_extracted_verdict"),
        Index("ix_extracted_scan", "scan_id"),
    )


class DomainCache(Base):
    """Cache hasil WHOIS/TLS per domain (TTL 24 jam dicek di kode, bukan constraint)."""

    __tablename__ = "domain_cache"

    domain: Mapped[str] = mapped_column(Text, primary_key=True)
    domain_age_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tls_info: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
