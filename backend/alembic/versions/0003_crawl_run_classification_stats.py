"""crawl run classification stats

Revision ID: 0003_crawl_run_classification_stats
Revises: 0002_source_candidates
Create Date: 2026-12-01
"""

import sqlalchemy as sa

from alembic import op

revision = "0003_crawl_stats"
down_revision = "0002_source_candidates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "crawl_runs", sa.Column("classification_counts", sa.JSON(), nullable=True)
    )
    op.add_column(
        "crawl_runs", sa.Column("exclusion_reasons", sa.JSON(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("crawl_runs", "exclusion_reasons")
    op.drop_column("crawl_runs", "classification_counts")
