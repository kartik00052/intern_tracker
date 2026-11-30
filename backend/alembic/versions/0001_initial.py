from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("normalized_name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(255), nullable=True),
        sa.Column("careers_url", sa.String(2048), nullable=True),
        sa.Column("industry", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("normalized_name", name="uq_companies_normalized_name"),
    )
    op.create_index("ix_companies_name", "companies", ["name"])

    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "company_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ats_name", sa.String(50), nullable=False),
        sa.Column("board_token", sa.String(255), nullable=False),
        sa.Column("base_url", sa.String(2048), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("status", sa.String(50), nullable=False, server_default="unverified"),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_http_status", sa.Integer(), nullable=True),
        sa.Column("jobs_seen", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "internships_found", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("verified_on", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ats_name", "board_token", name="uq_sources_ats_board"),
    )
    op.create_index("ix_sources_company_id", "sources", ["company_id"])
    op.create_index("ix_sources_ats_name", "sources", ["ats_name"])

    op.create_table(
        "internships",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "company_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("normalized_title", sa.String(500), nullable=False),
        sa.Column("location", sa.String(500), nullable=True),
        sa.Column("city", sa.String(255), nullable=True),
        sa.Column("country", sa.String(100), nullable=True),
        sa.Column("is_remote", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "employment_type",
            sa.String(50),
            nullable=False,
            server_default="Internship",
        ),
        sa.Column("work_mode", sa.String(50), nullable=True),
        sa.Column("domain", sa.String(255), nullable=True),
        sa.Column("description_text", sa.Text(), nullable=True),
        sa.Column("skills", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("experience", sa.String(255), nullable=True),
        sa.Column(
            "classification", sa.String(20), nullable=False, server_default="uncertain"
        ),
        sa.Column(
            "classification_reasons",
            postgresql.JSONB(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("stipend_min", sa.Numeric(12, 2), nullable=True),
        sa.Column("stipend_max", sa.Numeric(12, 2), nullable=True),
        sa.Column("currency", sa.String(10), nullable=True),
        sa.Column("stipend_period", sa.String(50), nullable=True),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("duration_text", sa.String(255), nullable=True),
        sa.Column("deadline", sa.Date(), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ats", sa.String(50), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("apply_url", sa.String(2048), nullable=False),
        sa.Column("original_job_id", sa.String(255), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("search_text", sa.Text(), nullable=True),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column(
            "is_verified", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "needs_reverification",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "classification IN ('internship', 'uncertain', 'excluded')",
            name="ck_internships_classification",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'closed', 'dead', 'redirected')",
            name="ck_internships_status",
        ),
    )
    for index in (
        "company_id",
        "city",
        "country",
        "classification",
        "ats",
        "content_hash",
        "discovered_at",
        "status",
    ):
        op.create_index(f"ix_internships_{index}", "internships", [index])
    op.create_index(
        "ix_internships_search_text_fts",
        "internships",
        [sa.text("to_tsvector('english', coalesce(search_text, ''))")],
        postgresql_using="gin",
    )

    op.create_table(
        "raw_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("url", sa.String(2048), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("payload_text", sa.Text(), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_raw_snapshots_source_id", "raw_snapshots", ["source_id"])
    op.create_index("ix_raw_snapshots_fetched_at", "raw_snapshots", ["fetched_at"])
    op.create_index("ix_raw_snapshots_content_hash", "raw_snapshots", ["content_hash"])

    op.create_table(
        "source_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "internship_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("internships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ats_job_id", sa.String(255), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("application_url", sa.String(2048), nullable=False),
        sa.Column(
            "raw_snapshot_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("raw_snapshots.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "field_provenance", postgresql.JSONB(), nullable=False, server_default="{}"
        ),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_id", "ats_job_id", name="uq_source_record_job"),
    )
    op.create_index(
        "ix_source_records_internship_id", "source_records", ["internship_id"]
    )
    op.create_index("ix_source_records_source_id", "source_records", ["source_id"])
    op.create_index(
        "ix_source_records_raw_snapshot_id", "source_records", ["raw_snapshot_id"]
    )

    op.create_table(
        "extraction_evidence",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "internship_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("internships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("field", sa.String(100), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("confidence", sa.Numeric(3, 2), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "method IN ('extracted', 'inferred', 'missing')", name="ck_evidence_method"
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name="ck_evidence_confidence"
        ),
    )
    op.create_index(
        "ix_extraction_evidence_internship_id", "extraction_evidence", ["internship_id"]
    )
    op.create_index("ix_extraction_evidence_field", "extraction_evidence", ["field"])
    op.create_index("ix_extraction_evidence_method", "extraction_evidence", ["method"])

    op.create_table(
        "crawl_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("adapter", sa.String(50), nullable=False),
        sa.Column("target", sa.String(255), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_s", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("discovered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("new", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unchanged", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('success', 'partial', 'failed')", name="ck_crawl_runs_status"
        ),
    )
    op.create_index("ix_crawl_runs_source_id", "crawl_runs", ["source_id"])
    op.create_index("ix_crawl_runs_adapter", "crawl_runs", ["adapter"])
    op.create_index("ix_crawl_runs_started_at", "crawl_runs", ["started_at"])
    op.create_index("ix_crawl_runs_status", "crawl_runs", ["status"])

    op.create_table(
        "link_checks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "internship_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("internships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("redirect_to", sa.String(2048), nullable=True),
        sa.Column("outcome", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_link_checks_internship_id", "link_checks", ["internship_id"])
    op.create_index("ix_link_checks_checked_at", "link_checks", ["checked_at"])


def downgrade() -> None:
    for table in (
        "link_checks",
        "crawl_runs",
        "extraction_evidence",
        "source_records",
        "raw_snapshots",
        "internships",
        "sources",
        "companies",
    ):
        op.drop_table(table)
