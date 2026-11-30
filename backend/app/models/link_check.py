import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.internship import Internship


class LinkCheck(Base):
    __tablename__ = "link_checks"

    internship_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("internships.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    redirect_to: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    outcome: Mapped[str] = mapped_column(String(50), nullable=False)

    internship: Mapped["Internship"] = relationship(
        "Internship", back_populates="link_checks"
    )
