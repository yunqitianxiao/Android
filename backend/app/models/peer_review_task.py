"""互评任务规则；匿名与统计发布均以服务端字段为准。"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class PeerReviewTask(Base, TimestampMixin):
    __tablename__ = "peer_review_task"

    id: Mapped[int] = pk_column()
    creation_task_id: Mapped[int] = mapped_column(
        ForeignKey("creation_task.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    anonymous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    assign_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="class"
    )
    reviews_per_student: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3
    )
    min_reviews_per_work: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )
    dimensions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    comment_min_length: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    start_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
