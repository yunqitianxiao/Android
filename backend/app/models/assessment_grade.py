"""教师评定的测评成绩；只有 published=1 才进入学生成绩汇总。"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, now_cn, pk_column


class AssessmentGrade(Base, TimestampMixin):
    __tablename__ = "assessment_grade"
    __table_args__ = (Index("idx_publish", "submission_id", "published"),)

    id: Mapped[int] = pk_column()
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessment.id"), nullable=False)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_submission.id"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    max_score: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("100")
    )
    weight: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    graded_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
    graded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now_cn)
