"""FastAPI 依赖：数据库会话、JWT 身份、角色与首次改密拦截。

身份以 JWT 为唯一可信来源，接口即使收到 user_id 也不会把它作为本人数据过滤条件。
Token 中的密码指纹与数据库当前哈希再比对一次，改密后旧 Token 会立即失效。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.core.security import decode_access_token, password_fingerprint
from app.database.session import get_db
from app.models.admin_user import AdminUser
from app.models.user import User


bearer_scheme = HTTPBearer(auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class Principal:
    """鉴权后的最小身份快照，避免业务层再次信任请求参数。"""

    id: int
    role: str
    student_id: str | None
    password_changed: bool
    name: str
    status: int
    class_name: str | None = None


def _normalized_path(path: str) -> str:
    """同时兼容反向代理保留与不保留 /api/v1 前缀的两种部署。"""
    if path.startswith("/api/v1"):
        return path[len("/api/v1") :] or "/"
    return path


def _password_whitelisted(request: Request) -> bool:
    """首次改密状态只能放行读自身、改密、退出三类接口。"""
    path = _normalized_path(request.url.path)
    return path in {"/auth/me", "/auth/password", "/auth/logout"}


def current_user(
    request: Request,
    db: DbSession,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Principal:
    """解析 Token 后回查账号；Token 中的角色只决定查哪张账号表。"""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录")
    payload = decode_access_token(credentials.credentials)
    role = payload.get("role")
    try:
        subject_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录") from exc

    if role == "student":
        row = db.get(User, subject_id)
        if row is None or row.is_deleted:
            raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录")
        principal = Principal(
            id=row.id,
            role="student",
            student_id=row.student_id,
            password_changed=bool(row.password_changed),
            name=row.name,
            status=row.status,
            class_name=row.class_name,
        )
    elif role == "teacher":
        row = db.get(AdminUser, subject_id)
        if row is None or row.is_deleted:
            raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录")
        principal = Principal(
            id=row.id,
            role="teacher",
            student_id=None,
            password_changed=bool(row.password_changed),
            name=row.real_name or row.username,
            status=row.status,
        )
    else:
        raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录")

    if principal.status == 0:
        raise BizError(ErrorCode.FORBIDDEN, "账号已被禁用")
    if payload.get("pwdv") != password_fingerprint(row.password_hash):
        raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录")
    if not principal.password_changed and not _password_whitelisted(request):
        raise BizError(ErrorCode.PASSWORD_CHANGE_REQUIRED, "请先修改初始密码")
    return principal


CurrentUser = Annotated[Principal, Depends(current_user)]


def require_password_changed(user: CurrentUser) -> Principal:
    """保留 LLD 依赖名称；实际检查融合在 current_user 以防止漏挂。"""
    return user


def require_role(*roles: str) -> Callable:
    """依赖工厂让每条管理接口在 OpenAPI 中显式声明所需角色。"""

    def dependency(user: CurrentUser) -> Principal:
        if user.role not in roles:
            raise BizError(ErrorCode.FORBIDDEN, "没有操作权限")
        return user

    return dependency


TeacherUser = Annotated[Principal, Depends(require_role("teacher"))]
StudentUser = Annotated[Principal, Depends(require_role("student"))]
