"""学生课程只读接口与成绩汇总。"""

from fastapi import APIRouter, Request

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.services.course_service import CourseService


router = APIRouter(tags=["课程与成绩"])


@router.get("/courses")
def courses(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.student_courses(db, params.page, params.page_size),
        request_id_of(request),
    )


@router.get("/assessments/grades/summary")
def grade_summary(user: StudentUser, request: Request, db: DbSession):
    # 学生请求即使传入 user_id 也由依赖强制忽略，只查 JWT 本人。
    return success(
        CourseService.grade_summary(db, user.id, include_unpublished=False),
        request_id_of(request),
    )
