"""独立互评申诉记录，完整保存处理意见与时间线。"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class PeerReviewAppeal(Base, TimestampMixin):
    __tablename__ = "peer_review_appeal"
    __table_args__ = (
        UniqueConstraint("score_id", "appellant_id", name="uk_score_appellant"),
        Index("idx_task_status", "review_task_id", "status"),
    )

    id: Mapped[int] = pk_column()
    score_id: Mapped[int] = mapped_column(
        ForeignKey("peer_review_score.id"), nullable=False
    )
    review_task_id: Mapped[int] = mapped_column(
        ForeignKey("peer_review_task.id"), nullable=False
    )
    work_id: Mapped[int] = mapped_column(ForeignKey("creation_work.id"), nullable=False)
    appellant_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    appeal_reason: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    handle_comment: Mapped[str | None] = mapped_column(String(512), nullable=True)
    handled_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
