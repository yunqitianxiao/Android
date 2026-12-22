"""题目选项；题目修改时由组卷快照保留历史。"""

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class QuestionOption(Base, TimestampMixin):
    __tablename__ = "question_option"
    __table_args__ = (
        UniqueConstraint("question_id", "option_key", name="uk_question_option"),
    )

    id: Mapped[int] = pk_column()
    question_id: Mapped[int] = mapped_column(
        ForeignKey("question.id"), nullable=False
    )
    option_key: Mapped[str] = mapped_column(String(16), nullable=False)
    option_text: Mapped[str] = mapped_column(String(512), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
