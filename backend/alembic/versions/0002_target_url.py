"""add target_url to scans + check verdict on extracted_urls

Revision ID: 0002_target_url
Revises: 0001_initial
Create Date: 2026-11-15

- scans.target_url: URL utuh (tanpa masking) untuk type=url (objek analisis).
- extracted_urls: tambah CHECK verdict agar konsisten enum.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_target_url"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("scans", sa.Column("target_url", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_extracted_verdict",
        "extracted_urls",
        "verdict IN ('safe','suspicious','phishing')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_extracted_verdict", "extracted_urls", type_="check")
    op.drop_column("scans", "target_url")
