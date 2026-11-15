"""initial schema: scans, indicators, extracted_urls, domain_cache

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-15

Sesuai 05_DATABASE_ERD.md. Tabel `feedback` (Could/C2) sengaja belum dibuat.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # gen_random_uuid() disediakan pgcrypto (di Postgres modern juga ada built-in).
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "scans",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("input_preview", sa.Text(), nullable=False),
        sa.Column("input_hash", sa.Text(), nullable=False),
        sa.Column("verdict", sa.Text(), nullable=False),
        sa.Column("risk_score", sa.Integer(), nullable=False),
        sa.Column("scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ml_info", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("llm_info", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("email_details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "recommendations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("type IN ('url','email','message')", name="ck_scans_type"),
        sa.CheckConstraint("verdict IN ('safe','suspicious','phishing')", name="ck_scans_verdict"),
        sa.CheckConstraint("risk_score BETWEEN 0 AND 100", name="ck_scans_risk_score"),
    )
    op.create_index("ix_scans_created_at", "scans", [sa.text("created_at DESC")])
    op.create_index("ix_scans_type_verdict", "scans", ["type", "verdict"])

    op.create_table(
        "indicators",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("scan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "severity IN ('info','low','medium','high','critical')",
            name="ck_indicators_severity",
        ),
    )
    op.create_index("ix_indicators_scan", "indicators", ["scan_id"])

    op.create_table(
        "extracted_urls",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("scan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("risk_score", sa.Integer(), nullable=False),
        sa.Column("verdict", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_extracted_scan", "extracted_urls", ["scan_id"])

    op.create_table(
        "domain_cache",
        sa.Column("domain", sa.Text(), nullable=False),
        sa.Column("domain_age_days", sa.Integer(), nullable=True),
        sa.Column("tls_info", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("domain"),
    )


def downgrade() -> None:
    op.drop_table("domain_cache")
    op.drop_index("ix_extracted_scan", table_name="extracted_urls")
    op.drop_table("extracted_urls")
    op.drop_index("ix_indicators_scan", table_name="indicators")
    op.drop_table("indicators")
    op.drop_index("ix_scans_type_verdict", table_name="scans")
    op.drop_index("ix_scans_created_at", table_name="scans")
    op.drop_table("scans")
