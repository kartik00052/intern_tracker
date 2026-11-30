import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.extraction_evidence import ExtractionEvidence
    from app.models.link_check import LinkCheck
    from app.models.source_record import SourceRecord


class Internship(Base):
    __tablename__ = "internships"

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(500), nullable=False)
    location: Mapped[str | None] = mapped_column(String(500), nullable=True)
    city: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    is_remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    employment_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="Internship"
    )
    work_mode: Mapped[str | None] = mapped_column(String(50), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    skills: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    experience: Mapped[str | None] = mapped_column(String(255), nullable=True)

    classification: Mapped[str] = mapped_column(
        String(20), nullable=False, default="uncertain", index=True
    )
    classification_reasons: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, default=list
    )

    stipend_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    stipend_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    stipend_period: Mapped[str | None] = mapped_column(String(50), nullable=True)
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    ats: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    apply_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    original_job_id: Mapped[str] = mapped_column(String(255), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    search_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", index=True
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    needs_reverification: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )

    company: Mapped["Company"] = relationship("Company")
    source_records: Mapped[list["SourceRecord"]] = relationship(
        "SourceRecord", back_populates="internship", cascade="all, delete-orphan"
    )
    evidence: Mapped[list["ExtractionEvidence"]] = relationship(
        "ExtractionEvidence", back_populates="internship", cascade="all, delete-orphan"
    )
    link_checks: Mapped[list["LinkCheck"]] = relationship(
        "LinkCheck", back_populates="internship", cascade="all, delete-orphan"
    )
