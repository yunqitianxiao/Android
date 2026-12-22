"""pytest 测试库与身份夹具。

测试使用项目内临时 SQLite 文件并导入全部 32 个 ORM 表。每个用例使用独立库，
结束后删除，既可在没有 MySQL 的机器执行，也不会污染开发数据库。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401  确保 32 张表元数据已注册
from app.core.security import create_access_token, hash_password
from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.models.admin_user import AdminUser
from app.models.role import Role
from app.models.user import User


@dataclass
class TestContext:
    client: TestClient
    SessionFactory: sessionmaker
    student_id: int
    teacher_id: int
    student_token: str
    teacher_token: str


@pytest.fixture()
def test_context():
    runtime = Path(__file__).resolve().parents[1] / ".runtime"
    runtime.mkdir(exist_ok=True)
    db_path = runtime / f"test_{uuid.uuid4().hex}.sqlite3"
    engine = create_engine(
        f"sqlite+pysqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False
    )
    db = SessionFactory()
    student_role = Role(role_code="student", role_name="学生")
    teacher_role = Role(role_code="teacher", role_name="教师（管理员）")
    db.add_all([student_role, teacher_role])
    db.flush()
    student = User(
        student_id="20260001",
        name="测试学生",
        password_hash=hash_password("123456"),
        password_changed=False,
        password_complexity_ok=False,
        major="广播电视编导",
        class_name="编导2401",
        status=1,
    )
    teacher = AdminUser(
        username="teacher",
        password_hash=hash_password("Teacher2026"),
        real_name="测试教师",
        role_id=teacher_role.id,
        status=1,
        password_changed=True,
        password_complexity_ok=True,
    )
    db.add_all([student, teacher])
    db.commit()
    student_token, _ = create_access_token(
        subject_id=student.id,
        role="student",
        password_hash=student.password_hash,
        password_changed=False,
        student_id=student.student_id,
    )
    teacher_token, _ = create_access_token(
        subject_id=teacher.id,
        role="teacher",
        password_hash=teacher.password_hash,
        password_changed=True,
    )
    db.close()

    def override_get_db():
        session = SessionFactory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield TestContext(
            client=client,
            SessionFactory=SessionFactory,
            student_id=student.id,
            teacher_id=teacher.id,
            student_token=student_token,
            teacher_token=teacher_token,
        )
    app.dependency_overrides.clear()
    engine.dispose()
    db_path.unlink(missing_ok=True)


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
