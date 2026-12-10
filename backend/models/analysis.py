"""Analysis ORM model."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.base import Base

LongTextType = Text().with_variant(LONGTEXT, "mysql")


class Analysis(Base):
    """Stores a client request and its AI analysis metadata."""

    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_request: Mapped[str] = mapped_column(LongTextType, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_ai_response: Mapped[str | None] = mapped_column(LongTextType, nullable=True)
    ambiguous_phrases_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    missing_decisions_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    analysis_status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = relationship("User", back_populates="analyses")
    requirements = relationship(
        "Requirement",
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Requirement.sort_order",
    )
    client_questions = relationship(
        "ClientQuestion",
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ClientQuestion.sort_order",
    )
    deliverables = relationship(
        "Deliverable",
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Deliverable.sort_order",
    )
    project_brief = relationship(
        "ProjectBrief",
        back_populates="analysis",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
