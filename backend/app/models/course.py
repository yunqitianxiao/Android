"""课程表；teacher_id 同时作为教师数据范围的授权根。"""

from sqlalchemy import JSON, Boolean, ForeignKey, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class Course(Base, TimestampMixin):
    __tablename__ = "course"

    id: Mapped[int] = pk_column()
    course_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    course_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("admin_user.id"), nullable=False
    )
    major: Mapped[str] = mapped_column(String(64), nullable=False)
    grade: Mapped[str | None] = mapped_column(String(32), nullable=True)
    class_scope: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
