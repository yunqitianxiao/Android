"""学生账号表；学号是唯一登录标识，密码只保存 bcrypt 哈希。"""

from sqlalchemy import Boolean, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class User(Base, TimestampMixin):
    __tablename__ = "user"
    __table_args__ = (Index("idx_class", "major", "class_name"),)

    id: Mapped[int] = pk_column()
    student_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(60), nullable=False)
    password_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    password_complexity_ok: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    major: Mapped[str] = mapped_column(String(64), nullable=False)
    class_name: Mapped[str] = mapped_column(String(64), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
