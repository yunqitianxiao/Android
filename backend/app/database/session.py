"""数据库引擎与请求级 Session。

连接池参数针对单机 MySQL 设置，pre_ping 可自动剔除被 MySQL 服务端关闭的空闲连接。
事务由服务层显式 commit/rollback；请求依赖在异常时兜底回滚，防止写半条数据。
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


settings = get_settings()
engine_kwargs: dict[str, object] = {
    "pool_pre_ping": True,
    "echo": settings.sql_echo,
}
if settings.database_url.startswith("mysql"):
    engine_kwargs.update(pool_size=10, max_overflow=20, pool_recycle=1800)

engine = create_engine(settings.database_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """每个请求一个 Session；关闭前未提交事务会回滚。"""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
