"""认证与密码接口。"""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Request
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, DbSession
from app.core.response import request_id_of, success
from app.schemas.auth import (
    AdminLoginRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
)
from app.services.auth_service import AuthService, audit


router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: DbSession):
    data = AuthService.login(db, payload.student_id, payload.password)
    return success(data, request_id_of(request))


@router.post("/admin/login")
def admin_login(payload: AdminLoginRequest, request: Request, db: DbSession):
    data = AuthService.admin_login(db, payload.username, payload.password)
    return success(data, request_id_of(request))


@router.post("/password/forgot")
def forgot_password(
    payload: ForgotPasswordRequest, request: Request, db: DbSession
):
    client_ip = request.client.host if request.client else ""
    ip_hash = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()
    data = AuthService.forgot_password(
        db,
        payload.student_id,
        payload.name,
        payload.class_name,
        ip_hash,
    )
    return success(data, request_id_of(request))


@router.get("/me")
def me(user: CurrentUser, request: Request, db: DbSession):
    return success(AuthService.me(db, user), request_id_of(request))


@router.put("/password")
def change_password(
    payload: ChangePasswordRequest,
    user: CurrentUser,
    request: Request,
    db: DbSession,
):
    data = AuthService.change_password(
        db,
        user,
        payload.old_password,
        payload.new_password,
        payload.confirm_password,
        str(payload.client_token),
        payload.mode,
    )
    return success(data, request_id_of(request))


@router.post("/logout")
def logout(user: CurrentUser, request: Request, db: DbSession):
    # JWT 无服务端会话；客户端删除 Token 即可，服务端仅写审计。
    audit(
        db,
        operator_id=user.id,
        operator_role=user.role,
        action="logout",
        target_type=user.role,
        target_id=user.id,
    )
    db.commit()
    return success(None, request_id_of(request))
