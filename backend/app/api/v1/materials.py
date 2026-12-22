"""学生课程资料列表、详情与下载。"""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.services.course_service import CourseService
from app.services.file_service import FileService


router = APIRouter(prefix="/materials", tags=["课程资料"])


@router.get("")
def materials(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    course_id: int | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.student_materials(
            db, params.page, params.page_size, course_id
        ),
        request_id_of(request),
    )


@router.get("/{material_id}")
def material_detail(
    material_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.student_material(db, material_id), request_id_of(request)
    )


@router.get("/{material_id}/download")
def material_download(
    material_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    # 先确认是资料，避免越权把任意业务附件当资料下载；下载本身为全员权限。
    CourseService.student_material(db, material_id)
    meta, path = FileService.get_path(db, material_id, user.id)
    return FileResponse(path, media_type=meta.mime_type, filename=meta.original_name)
