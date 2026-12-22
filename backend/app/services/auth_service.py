"""认证、改密、找回申请与学生账号管理。

找回申请无论身份是否匹配都返回相同说明；内部 user_id 仅在完整匹配时回填，教师端
只处理真实申请。所有密码写入都经过 bcrypt，审计细节不保存密码或哈希。
"""

from __future__ import annotations

import hashlib
from datetime import timedelta
from io import BytesIO
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.core.security import (
    DEFAULT_STUDENT_PASSWORD,
    STUDENT_ID_RE,
    create_access_token,
    ensure_password_complexity,
    hash_password,
    verify_password,
)
from app.database.base import now_cn
from app.models.admin_user import AdminUser
from app.models.operation_log import OperationLog
from app.models.password_reset_request import PasswordResetRequest
from app.models.role import Role
from app.models.user import User


def audit(
    db: Session,
    *,
    operator_id: int | str | None,
    operator_role: str,
    action: str,
    target_type: str | None = None,
    target_id: int | str | None = None,
    detail: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> OperationLog:
    """审计是同一业务事务的一部分；调用方 commit 后审计与主操作同时生效。"""
    row = OperationLog(
        operator_id=str(operator_id) if operator_id is not None else None,
        operator_role=operator_role,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        detail_json=detail,
        request_id=request_id,
    )
    db.add(row)
    return row


def _idempotent_audit(
    db: Session, action: str, request_id: str
) -> OperationLog | None:
    """管理写操作先以审计请求键查首结果，再决定是否落库或返回冲突。"""
    return db.scalar(
        select(OperationLog).where(
            OperationLog.action == action,
            OperationLog.request_id == request_id,
        )
    )


def _initial_hash() -> str:
    """演示数据与导入共享同一初始密码，但每次生成独立随机 salt。"""
    return hash_password(DEFAULT_STUDENT_PASSWORD)


class AuthService:
    @staticmethod
    def login(db: Session, student_id: str, password: str) -> dict[str, Any]:
        if not STUDENT_ID_RE.fullmatch(student_id):
            raise BizError(ErrorCode.STUDENT_ID_INVALID, "请输入正确的学号")
        user = db.scalar(
            select(User).where(
                User.student_id == student_id,
                User.is_deleted.is_(False),
            )
        )
        if user is None or not verify_password(password, user.password_hash):
            raise BizError(ErrorCode.LOGIN_FAILED, "学号或密码错误")
        if user.status == 0:
            raise BizError(ErrorCode.ACCOUNT_DISABLED, "账号已被禁用，请联系教师")
        token, expires_in = create_access_token(
            subject_id=user.id,
            role="student",
            password_hash=user.password_hash,
            password_changed=bool(user.password_changed),
            student_id=user.student_id,
        )
        audit(
            db,
            operator_id=user.id,
            operator_role="student",
            action="login_success",
            target_type="user",
            target_id=user.id,
        )
        db.commit()
        return {
            "token": token,
            "expires_in": expires_in,
            "password_changed": bool(user.password_changed),
            "profile": {
                "student_id": user.student_id,
                "name": user.name,
                "major": user.major,
                "class_name": user.class_name,
            },
        }

    @staticmethod
    def admin_login(db: Session, username: str, password: str) -> dict[str, Any]:
        admin = db.scalar(
            select(AdminUser).where(
                AdminUser.username == username,
                AdminUser.is_deleted.is_(False),
            )
        )
        if admin is None or not verify_password(password, admin.password_hash):
            raise BizError(ErrorCode.LOGIN_FAILED, "用户名或密码错误")
        if admin.status == 0:
            raise BizError(ErrorCode.ACCOUNT_DISABLED, "账号已被禁用")
        role = db.get(Role, admin.role_id)
        if role is None or role.role_code != "teacher":
            raise BizError(ErrorCode.FORBIDDEN, "后台账号角色配置错误")
        token, expires_in = create_access_token(
            subject_id=admin.id,
            role="teacher",
            password_hash=admin.password_hash,
            password_changed=bool(admin.password_changed),
        )
        audit(
            db,
            operator_id=admin.id,
            operator_role="teacher",
            action="admin_login_success",
            target_type="admin_user",
            target_id=admin.id,
        )
        db.commit()
        return {
            "token": token,
            "expires_in": expires_in,
            "password_changed": bool(admin.password_changed),
            "profile": {
                "username": admin.username,
                "real_name": admin.real_name,
                "role": "teacher",
            },
        }

    @staticmethod
    def me(db: Session, principal: Any) -> dict[str, Any]:
        """学生与教师返回各自白名单字段；password_hash 永不进入 DTO。"""
        if principal.role == "student":
            user = db.get(User, principal.id)
            if user is None:
                raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
            return {
                "profile": {
                    "student_id": user.student_id,
                    "name": user.name,
                    "major": user.major,
                    "class_name": user.class_name,
                },
                "role": "student",
                "password_changed": bool(user.password_changed),
                "password_complexity_ok": bool(user.password_complexity_ok),
            }
        admin = db.get(AdminUser, principal.id)
        if admin is None:
            raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
        return {
            "profile": {
                "username": admin.username,
                "real_name": admin.real_name,
            },
            "role": "teacher",
            "password_changed": bool(admin.password_changed),
            "password_complexity_ok": bool(admin.password_complexity_ok),
        }

    @staticmethod
    def change_password(
        db: Session,
        principal: Any,
        old_password: str,
        new_password: str,
        confirm_password: str,
        client_token: str,
        mode: str,
    ) -> dict[str, Any]:
        request_key = f"change_password:{principal.role}:{principal.id}:{client_token}"
        existing = _idempotent_audit(db, "change_password", request_key)
        if existing:
            raise BizError(
                ErrorCode.IDEMPOTENCY_CONFLICT,
                "该改密请求已处理，请重新登录或刷新页面",
            )

        row: User | AdminUser | None = (
            db.get(User, principal.id)
            if principal.role == "student"
            else db.get(AdminUser, principal.id)
        )
        if row is None:
            raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
        if not verify_password(old_password, row.password_hash):
            raise BizError(ErrorCode.LOGIN_FAILED, "原密码不正确")
        if new_password != confirm_password:
            raise BizError(ErrorCode.PASSWORD_MISMATCH, "两次输入的密码不一致")
        if new_password in {old_password, DEFAULT_STUDENT_PASSWORD}:
            raise BizError(ErrorCode.PASSWORD_MISMATCH, "新密码不得与旧密码或初始密码相同")
        ensure_password_complexity(new_password)

        row.password_hash = hash_password(new_password)
        row.password_changed = True
        row.password_complexity_ok = True
        token, _ = create_access_token(
            subject_id=row.id,
            role=principal.role,
            password_hash=row.password_hash,
            password_changed=True,
            student_id=principal.student_id,
        )
        audit(
            db,
            operator_id=principal.id,
            operator_role=principal.role,
            action="change_password",
            target_type=principal.role,
            target_id=principal.id,
            detail={"mode": mode},
            request_id=request_key,
        )
        db.commit()
        return {
            "password_changed": True,
            "password_complexity_ok": True,
            "token": token,
        }

    @staticmethod
    def forgot_password(
        db: Session,
        student_id: str,
        name: str,
        class_name: str,
        request_ip_hash: str | None,
    ) -> dict[str, Any]:
        since = now_cn() - timedelta(minutes=10)
        attempts = db.scalar(
            select(func.count(PasswordResetRequest.id)).where(
                PasswordResetRequest.student_id == student_id,
                PasswordResetRequest.created_at >= since,
            )
        )
        if (attempts or 0) >= 3:
            raise BizError(ErrorCode.RATE_LIMITED, "申请过于频繁，请稍后再试")
        user = db.scalar(
            select(User).where(
                User.student_id == student_id,
                User.name == name,
                User.class_name == class_name,
                User.is_deleted.is_(False),
            )
        )
        row = PasswordResetRequest(
            student_id=student_id,
            name=name,
            class_name=class_name,
            user_id=user.id if user else None,
            status="pending",
            request_ip_hash=request_ip_hash,
        )
        db.add(row)
        db.commit()
        # 该固定文案不区分账号是否存在，避免学号枚举。
        return {
            "request_id": row.id,
            "status": "pending",
            "hint": "申请已提交，请联系任课教师核验",
        }

    @staticmethod
    def list_reset_requests(
        db: Session, page: int, page_size: int, status: str | None
    ) -> dict[str, Any]:
        condition = []
        if status:
            condition.append(PasswordResetRequest.status == status)
        total = db.scalar(
            select(func.count(PasswordResetRequest.id)).where(*condition)
        ) or 0
        rows = db.scalars(
            select(PasswordResetRequest)
            .where(*condition)
            .order_by(PasswordResetRequest.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        items = [
            {
                "id": row.id,
                "student_id": row.student_id,
                "name": row.name,
                "class_name": row.class_name,
                "user_id": row.user_id,
                "status": row.status,
                "handle_note": row.handle_note,
                "handled_by": row.handled_by,
                "handled_at": row.handled_at,
                "created_at": row.created_at,
            }
            for row in rows
        ]
        return {"total": total, "page": page, "page_size": page_size, "items": items}

    @staticmethod
    def handle_reset_request(
        db: Session,
        teacher_id: int,
        request_pk: int,
        approve: bool,
        handle_note: str | None,
        client_token: str,
    ) -> dict[str, Any]:
        request_key = f"handle_reset:{teacher_id}:{client_token}"
        existing = _idempotent_audit(db, "handle_reset_request", request_key)
        if existing:
            return existing.detail_json or {}
        reset = db.get(PasswordResetRequest, request_pk)
        if reset is None:
            raise BizError(ErrorCode.NOT_FOUND, "申请不存在")
        if reset.status != "pending":
            raise BizError(ErrorCode.NOT_FOUND, "申请已处理")
        user = db.get(User, reset.user_id) if reset.user_id else None
        if approve and user is None:
            raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
        reset.status = "approved" if approve else "rejected"
        reset.handled_by = teacher_id
        reset.handled_at = now_cn()
        reset.handle_note = handle_note
        result: dict[str, Any] = {
            "request_id": reset.id,
            "status": reset.status,
            "password_changed": False if approve else None,
        }
        if approve and user is not None:
            user.password_hash = _initial_hash()
            user.password_changed = False
            user.password_complexity_ok = False
            result["user_id"] = user.id
            result["student_id"] = user.student_id
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="handle_reset_request",
            target_type="password_reset_request",
            target_id=reset.id,
            detail=result,
            request_id=request_key,
        )
        db.commit()
        return result

    @staticmethod
    def reset_password(
        db: Session,
        teacher_id: int,
        user_id: int,
        client_token: str,
    ) -> dict[str, Any]:
        request_key = f"reset_password:{teacher_id}:{client_token}"
        existing = _idempotent_audit(db, "reset_student_password", request_key)
        if existing:
            return existing.detail_json or {}
        user = db.get(User, user_id)
        if user is None or user.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
        user.password_hash = _initial_hash()
        user.password_changed = False
        user.password_complexity_ok = False
        result = {
            "user_id": user.id,
            "student_id": user.student_id,
            "password_changed": False,
        }
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="reset_student_password",
            target_type="user",
            target_id=user.id,
            detail=result,
            request_id=request_key,
        )
        db.commit()
        return result

    @staticmethod
    def import_students(
        db: Session, teacher_id: int, content: bytes, client_token: str
    ) -> dict[str, Any]:
        file_digest = hashlib.sha256(content).hexdigest()
        request_key = f"student_import:{teacher_id}:{client_token}:{file_digest}"
        existing = _idempotent_audit(db, "student_import", request_key)
        if existing:
            return existing.detail_json or {}
        try:
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise BizError(ErrorCode.FILE_INVALID, "Excel 文件格式不正确") from exc
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        headers = [str(value).strip() if value is not None else "" for value in next(rows)]
        required = {"student_id", "name", "major", "class_name"}
        if not required.issubset(set(headers)):
            raise BizError(ErrorCode.FILE_INVALID, "Excel 列必须包含 student_id/name/major/class_name")
        index = {name: headers.index(name) for name in required}
        ok_count = 0
        failed: list[dict[str, Any]] = []
        for row_no, values in enumerate(rows, start=2):
            if not values or all(value is None for value in values):
                continue
            try:
                student_id = str(values[index["student_id"]]).strip()
                name = str(values[index["name"]]).strip()
                major = str(values[index["major"]]).strip()
                class_name = str(values[index["class_name"]]).strip()
                if not STUDENT_ID_RE.fullmatch(student_id):
                    raise ValueError("学号格式错误")
                if not all((name, major, class_name)):
                    raise ValueError("姓名、专业、班级不能为空")
                # SAVEPOINT 让数据库约束失败只回滚当前行，保留同批其他合法行。
                with db.begin_nested():
                    duplicate = db.scalar(
                        select(User.id).where(User.student_id == student_id)
                    )
                    if duplicate:
                        raise ValueError("学号已存在")
                    db.add(
                        User(
                            student_id=student_id,
                            name=name,
                            major=major,
                            class_name=class_name,
                            password_hash=_initial_hash(),
                            password_changed=False,
                            password_complexity_ok=False,
                        )
                    )
                    db.flush()
                ok_count += 1
            except Exception as exc:
                # 单行失败不回滚整批；当前行没有产生持久对象，保留其余合法行。
                failed.append(
                    {
                        "row": row_no,
                        "student_id": str(values[index["student_id"]] or ""),
                        "reason": str(exc),
                    }
                )
        result = {
            "ok_count": ok_count,
            "failed": failed,
            "export_url": "/api/v1/admin/students/export",
        }
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="student_import",
            detail={
                "file_sha256": file_digest,
                "ok_count": ok_count,
                "failed_count": len(failed),
            },
            request_id=request_key,
        )
        db.commit()
        return result

    @staticmethod
    def export_students(db: Session) -> bytes:
        """导出学生账号分配清单，供教师发放账号。

        修复 D08：import 接口返回的 export_url 原本没有对应路由，下载必然 404。
        """
        rows = db.scalars(
            select(User)
            .where(User.is_deleted.is_(False))
            .order_by(User.student_id)
        ).all()
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "学生账号清单"
        sheet.append(
            [
                "student_id",
                "name",
                "major",
                "class_name",
                "password_state",
                "initial_password",
            ]
        )
        for row in rows:
            sheet.append(
                [
                    row.student_id,
                    row.name,
                    row.major,
                    row.class_name,
                    "已改密" if row.password_changed else "未改密",
                    DEFAULT_STUDENT_PASSWORD,
                ]
            )
        for column, width in zip("ABCDEF", (16, 12, 20, 16, 12, 16)):
            sheet.column_dimensions[column].width = width
        buffer = BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def create_student(
        db: Session,
        teacher_id: int,
        student_id: str,
        name: str,
        major: str,
        class_name: str,
    ) -> dict[str, Any]:
        if not STUDENT_ID_RE.fullmatch(student_id):
            raise BizError(ErrorCode.STUDENT_ID_INVALID, "请输入正确的学号")
        if db.scalar(select(User.id).where(User.student_id == student_id)):
            raise BizError(ErrorCode.STUDENT_ID_INVALID, "学号已存在")
        row = User(
            student_id=student_id,
            name=name,
            major=major,
            class_name=class_name,
            password_hash=_initial_hash(),
            password_changed=False,
            password_complexity_ok=False,
        )
        db.add(row)
        db.flush()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="create_student",
            target_type="user",
            target_id=row.id,
        )
        db.commit()
        return {"user_id": row.id, "student_id": row.student_id}

    @staticmethod
    def list_students(
        db: Session,
        page: int,
        page_size: int,
        keyword: str | None,
        class_name: str | None,
        status: int | None,
    ) -> dict[str, Any]:
        conditions = [User.is_deleted.is_(False)]
        if keyword:
            conditions.append(
                User.student_id.like(f"%{keyword}%") | User.name.like(f"%{keyword}%")
            )
        if class_name:
            conditions.append(User.class_name == class_name)
        if status is not None:
            conditions.append(User.status == status)
        total = db.scalar(select(func.count(User.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(User)
            .where(*conditions)
            .order_by(User.student_id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "user_id": row.id,
                    "student_id": row.student_id,
                    "name": row.name,
                    "major": row.major,
                    "class_name": row.class_name,
                    "status": row.status,
                    "password_changed": bool(row.password_changed),
                    "password_complexity_ok": bool(row.password_complexity_ok),
                    "created_at": row.created_at,
                }
                for row in rows
            ],
        }

    @staticmethod
    def update_student(
        db: Session,
        teacher_id: int,
        user_id: int,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        row = db.get(User, user_id)
        if row is None or row.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
        for key in ("name", "major", "class_name", "status"):
            value = values.get(key)
            if value is not None:
                setattr(row, key, value)
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="update_student",
            target_type="user",
            target_id=row.id,
            detail={key: value for key, value in values.items() if value is not None},
        )
        db.commit()
        return {"user_id": row.id, "updated": True}

    @staticmethod
    def delete_student(
        db: Session, teacher_id: int, user_id: int
    ) -> dict[str, Any]:
        row = db.get(User, user_id)
        if row is None or row.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "账号不存在")
        row.is_deleted = True
        row.status = 0
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_student",
            target_type="user",
            target_id=row.id,
        )
        db.commit()
        return {"user_id": row.id, "deleted": True}
