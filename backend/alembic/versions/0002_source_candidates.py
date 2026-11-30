from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_source_candidates"
down_revision: str | Sequence[str] | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_candidates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("ats_name", sa.String(50), nullable=False),
        sa.Column("board_token", sa.String(255), nullable=False),
        sa.Column("careers_url", sa.String(2048), nullable=True),
        sa.Column("region", sa.String(100), nullable=True),
        sa.Column("discovery_origin", sa.String(255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="candidate"),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("rejection_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("jobs_seen", sa.Integer(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "ats_name", "board_token", name="uq_source_candidates_ats_board"
        ),
    )
    op.create_index("ix_source_candidates_ats_name", "source_candidates", ["ats_name"])
    op.create_index("ix_source_candidates_status", "source_candidates", ["status"])
    op.create_index(
        "ix_source_candidates_next_retry_at", "source_candidates", ["next_retry_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_source_candidates_next_retry_at", table_name="source_candidates")
    op.drop_index("ix_source_candidates_status", table_name="source_candidates")
    op.drop_index("ix_source_candidates_ats_name", table_name="source_candidates")
    op.drop_table("source_candidates")
