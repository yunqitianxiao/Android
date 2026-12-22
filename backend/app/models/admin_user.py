"""教师后台账号；为满足首次改密闭环，补充两个密码状态字段。"""

from sqlalchemy import Boolean, ForeignKey, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class AdminUser(Base, TimestampMixin):
    __tablename__ = "admin_user"

    id: Mapped[int] = pk_column()
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(60), nullable=False)
    real_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("role.id"), nullable=False)
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    password_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    password_complexity_ok: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
