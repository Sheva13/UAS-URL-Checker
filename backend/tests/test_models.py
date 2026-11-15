"""Test T1.1: struktur model SQLAlchemy sesuai 05_DATABASE_ERD.md.

Test ini tidak menyentuh database — hanya memeriksa metadata model.
"""

from app.db.models import Base


def test_expected_tables_present() -> None:
    # Tabel Must sesuai ERD. `feedback` (Could/C2) sengaja belum ada.
    assert set(Base.metadata.tables) == {
        "scans",
        "indicators",
        "extracted_urls",
        "domain_cache",
    }


def test_feedback_not_created_in_mvp() -> None:
    assert "feedback" not in Base.metadata.tables


def test_scans_columns() -> None:
    cols = {c.name for c in Base.metadata.tables["scans"].columns}
    expected = {
        "id",
        "type",
        "input_preview",
        "input_hash",
        "target_url",
        "verdict",
        "risk_score",
        "scores",
        "ml_info",
        "llm_info",
        "email_details",
        "recommendations",
        "duration_ms",
        "created_at",
    }
    assert expected == cols


def test_indicators_columns_and_cascade_fk() -> None:
    table = Base.metadata.tables["indicators"]
    cols = {c.name for c in table.columns}
    assert cols == {
        "id",
        "scan_id",
        "code",
        "category",
        "severity",
        "weight",
        "title",
        "description",
        "evidence",
    }
    fk = next(iter(table.foreign_keys))
    assert fk.column.table.name == "scans"
    assert fk.ondelete == "CASCADE"


def test_extracted_urls_columns() -> None:
    cols = {c.name for c in Base.metadata.tables["extracted_urls"].columns}
    assert cols == {"id", "scan_id", "url", "risk_score", "verdict"}


def test_domain_cache_columns() -> None:
    cols = {c.name for c in Base.metadata.tables["domain_cache"].columns}
    assert cols == {"domain", "domain_age_days", "tls_info", "fetched_at"}


def test_check_constraints_present() -> None:
    scans_names = {c.name for c in Base.metadata.tables["scans"].constraints if c.name}
    assert {"ck_scans_type", "ck_scans_verdict", "ck_scans_risk_score"} <= scans_names
    ind_names = {c.name for c in Base.metadata.tables["indicators"].constraints if c.name}
    assert "ck_indicators_severity" in ind_names


def test_primary_key_types() -> None:
    """scans.id = UUID; indicators/extracted_urls.id = BigInteger; domain_cache.domain = Text."""
    from sqlalchemy import BigInteger, Text
    from sqlalchemy.dialects.postgresql import UUID as PGUUID

    assert isinstance(Base.metadata.tables["scans"].c.id.type, PGUUID)
    assert isinstance(Base.metadata.tables["indicators"].c.id.type, BigInteger)
    assert isinstance(Base.metadata.tables["extracted_urls"].c.id.type, BigInteger)
    assert isinstance(Base.metadata.tables["domain_cache"].c.domain.type, Text)


def test_extracted_urls_cascade_fk() -> None:
    table = Base.metadata.tables["extracted_urls"]
    fk = next(iter(table.foreign_keys))
    assert fk.column.table.name == "scans"
    assert fk.ondelete == "CASCADE"


def test_server_defaults() -> None:
    scans = Base.metadata.tables["scans"]
    assert scans.c.id.server_default is not None
    assert "gen_random_uuid" in str(scans.c.id.server_default.arg)
    assert "[]" in str(scans.c.recommendations.server_default.arg)
    assert scans.c.created_at.server_default is not None
    assert Base.metadata.tables["domain_cache"].c.fetched_at.server_default is not None
