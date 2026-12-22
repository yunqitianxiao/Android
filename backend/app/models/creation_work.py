"""作品聚合根；正文和附件放不可变 creation_work_version 中。"""

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class CreationWork(Base, TimestampMixin):
    __tablename__ = "creation_work"
    __table_args__ = (
        UniqueConstraint("task_id", "user_id", name="uk_task_user"),
        Index("idx_task_user", "task_id", "user_id"),
    )

    id: Mapped[int] = pk_column()
    task_id: Mapped[int] = mapped_column(
        ForeignKey("creation_task.id"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    current_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("creation_work_version.id", use_alter=True), nullable=True
    )
    latest_draft_id: Mapped[int | None] = mapped_column(
        ForeignKey("draft_snapshot.id", use_alter=True), nullable=True
    )
    submit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    teacher_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
