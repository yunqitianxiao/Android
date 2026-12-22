"""互评评分；一分配一评分，匿名时 reviewer_id 不写入。"""

from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class PeerReviewScore(Base, TimestampMixin):
    __tablename__ = "peer_review_score"
    __table_args__ = (Index("idx_task_work", "review_task_id", "work_id"),)

    id: Mapped[int] = pk_column()
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("peer_review_assignment.id"), nullable=False, unique=True
    )
    review_task_id: Mapped[int] = mapped_column(
        ForeignKey("peer_review_task.id"), nullable=False
    )
    work_id: Mapped[int] = mapped_column(ForeignKey("creation_work.id"), nullable=False)
    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("user.id"), nullable=True
    )
    scores: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    weighted_avg: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    appeal_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="none"
    )
