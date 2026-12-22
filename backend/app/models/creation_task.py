"""创作任务最小模型；仅为管理端数量和占位接口提供必要字段。"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class CreationTask(Base, TimestampMixin):
    __tablename__ = "creation_task"

    id: Mapped[int] = pk_column()
    course_id: Mapped[int] = mapped_column(ForeignKey("course.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    requirement: Mapped[str] = mapped_column(Text, nullable=False)
    start_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    allowed_formats: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    max_file_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    max_submit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    ai_assist_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    in_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    class_scope: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
