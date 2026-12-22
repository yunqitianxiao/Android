"""学生测评任务、组卷题目、提交与本人记录。"""

from fastapi import APIRouter, File, Form, Request, UploadFile

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.services.course_service import CourseService


router = APIRouter(prefix="/assessments", tags=["测评"])


@router.get("")
def assessments(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.student_assessments(
            db, user.id, user.class_name or "", params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/submissions")
def submissions(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.student_submissions(
            db, user.id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/{assessment_id}")
def assessment_detail(
    assessment_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.student_assessment(
            db, user.id, user.class_name or "", assessment_id
        ),
        request_id_of(request),
    )


@router.get("/{assessment_id}/questions")
def assessment_questions(
    assessment_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.student_assessment_questions(
            db, user.id, user.class_name or "", assessment_id
        ),
        request_id_of(request),
    )


@router.post("/{assessment_id}/submit")
def submit(
    assessment_id: int,
    request: Request,
    db: DbSession,
    user: StudentUser,
    objective_answers: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    client_token: str | None = Form(default=None),
    submit_count: int | None = Form(default=None),
):
    return success(
        CourseService.submit_assessment(
            db,
            user_id=user.id,
            class_name=user.class_name or "",
            assessment_id=assessment_id,
            objective_answers=objective_answers,
            upload=file,
            client_token=client_token,
            submit_count=submit_count,
        ),
        request_id_of(request),
    )
