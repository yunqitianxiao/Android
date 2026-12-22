"""SQLAlchemy 2.x 声明基类与公共字段。

测试环境使用 SQLite，而生产库是 MySQL BIGINT UNSIGNED。SQLite 只有 INTEGER 主键
才能自动增长，因此这里用 with_variant 保持同一套 ORM 可在测试库运行。业务 SQL
仍以 MySQL schema.sql 为部署准据。
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import BigInteger, DateTime, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


CN_TZ = ZoneInfo("Asia/Shanghai")


def now_cn() -> datetime:
    """MySQL DATETIME 不保留时区，统一存上海本地时间，时间输入不漂移。"""
    return datetime.now(CN_TZ).replace(tzinfo=None)


PK_TYPE = BigInteger().with_variant(Integer, "sqlite")


def pk_column():
    """32 张表统一主键定义；匿名整数只在 SQLite 测试变体中生效。"""
    return mapped_column(PK_TYPE, primary_key=True, autoincrement=True)


class Base(DeclarativeBase):
    """所有 ORM 模型共享的声明基类。"""


class TimestampMixin:
    """created_at/updated_at 由数据库和 ORM 双重保障，便于直接执行 SQL 时仍完整。"""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn, onupdate=now_cn
    )
