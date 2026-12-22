"""测评提交；submit_count 与任务、学生组成防重复提交唯一键。"""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, now_cn, pk_column


class AssessmentSubmission(Base, TimestampMixin):
    __tablename__ = "assessment_submission"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "user_id", "submit_count", name="uk_assessment_submit"
        ),
    )

    id: Mapped[int] = pk_column()
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessment.id"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    submit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    objective_answers: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    file_id: Mapped[int | None] = mapped_column(ForeignKey("file_meta.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="submitted")
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
