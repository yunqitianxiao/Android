"""评阅分配绑定不可变作品版本，避免重新提交后评分指向变化。"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class PeerReviewAssignment(Base, TimestampMixin):
    __tablename__ = "peer_review_assignment"
    __table_args__ = (
        UniqueConstraint(
            "review_task_id",
            "reviewer_id",
            "work_id",
            name="uk_review_assignment",
        ),
        Index("idx_task_reviewer", "review_task_id", "reviewer_id"),
    )

    id: Mapped[int] = pk_column()
    review_task_id: Mapped[int] = mapped_column(
        ForeignKey("peer_review_task.id"), nullable=False
    )
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    work_id: Mapped[int] = mapped_column(ForeignKey("creation_work.id"), nullable=False)
    work_version_id: Mapped[int] = mapped_column(
        ForeignKey("creation_work_version.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
