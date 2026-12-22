"""学生作品互评：任务、待评清单、评分与申诉。"""

from fastapi import APIRouter, Request

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.schemas.student import AppealCreateRequest, ReviewScoreRequest
from app.services.review_service import ReviewService


router = APIRouter(prefix="/reviews", tags=["作品互评"])


@router.get("/tasks")
def tasks(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.student_tasks(db, user.id, params.page, params.page_size),
        request_id_of(request),
    )


@router.get("/assignments")
def assignments(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.student_assignments(
            db, user.id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/assignments/{assignment_id}")
def assignment_detail(
    assignment_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.student_assignment(db, user.id, assignment_id),
        request_id_of(request),
    )


@router.post("/assignments/{assignment_id}/score")
def submit_score(
    assignment_id: int,
    payload: ReviewScoreRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.submit_score(
            db, user.id, assignment_id, payload.model_dump()
        ),
        request_id_of(request),
    )


@router.get("/results/mine")
def my_results(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.student_results(db, user.id, params.page, params.page_size),
        request_id_of(request),
    )


@router.post("/appeals")
def create_appeal(
    payload: AppealCreateRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.create_appeal(db, user.id, payload.model_dump()),
        request_id_of(request),
    )


@router.get("/appeals")
def my_appeals(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.my_appeals(db, user.id, params.page, params.page_size),
        request_id_of(request),
    )
