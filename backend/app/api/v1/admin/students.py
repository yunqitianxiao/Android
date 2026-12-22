"""学生账号管理与找回密码重置。"""

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.schemas.admin import (
    ResetPasswordRequest,
    StudentCreateRequest,
    StudentUpdateRequest,
)
from app.schemas.common import PageParams
from app.services.auth_service import AuthService


router = APIRouter(tags=["管理-学生"])


@router.get("/students")
def list_students(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    class_name: str | None = None,
    status: int | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    data = AuthService.list_students(
        db, params.page, params.page_size, keyword, class_name, status
    )
    return success(data, request_id_of(request))


@router.get("/students/export")
def export_students(user: TeacherUser, request: Request, db: DbSession):
    """下载学生账号分配清单，对应批量导入返回值里的 export_url。

    修复 D08：原实现只返回 export_url 字符串，没有注册该路由，下载必然 404。
    """
    content = AuthService.export_students(db)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                "attachment; filename=students.xlsx; "
                "filename*=UTF-8''%E5%AD%A6%E7%94%9F%E8%B4%A6%E5%8F%B7%E6%B8%85%E5%8D%95.xlsx"
            )
        },
    )


@router.post("/students")
def create_student(
    payload: StudentCreateRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = AuthService.create_student(
        db,
        user.id,
        payload.student_id,
        payload.name,
        payload.major,
        payload.class_name,
    )
    return success(data, request_id_of(request))


@router.put("/students/{student_pk}")
def update_student(
    student_pk: int,
    payload: StudentUpdateRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = AuthService.update_student(
        db, user.id, student_pk, payload.model_dump(exclude_none=True)
    )
    return success(data, request_id_of(request))


@router.delete("/students/{student_pk}")
def delete_student(
    student_pk: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        AuthService.delete_student(db, user.id, student_pk),
        request_id_of(request),
    )


@router.post("/students/import")
def import_students(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    file: UploadFile = File(...),
    client_token: str = Form(...),
):
    data = AuthService.import_students(
        db, user.id, file.file.read(), client_token
    )
    return success(data, request_id_of(request))


@router.post("/students/reset-password")
def reset_password_compat(
    payload: ResetPasswordRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    """兼容管理端既有调用路径；实际逻辑与 /users/reset-password 一致。"""
    return reset_password(payload, user, request, db)


@router.post("/users/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = AuthService.reset_password(
        db, user.id, payload.user_id, str(payload.client_token)
    )
    return success(data, request_id_of(request))
