"""测评任务与题库题目的版本化关联，保留分值、顺序与题目快照。"""

from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Index, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, now_cn, pk_column
from datetime import datetime
from sqlalchemy import DateTime


class AssessmentQuestion(Base):
    __tablename__ = "assessment_question"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uk_assess_question"),
        Index("idx_assessment_order", "assessment_id", "question_order"),
    )

    id: Mapped[int] = pk_column()
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessment.id"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("question.id"), nullable=False
    )
    question_order: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0")
    )
    question_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    question_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    weight: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
