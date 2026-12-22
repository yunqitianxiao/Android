"""管理员课程、资料、测评与题库接口。"""

from typing import Any

from fastapi import APIRouter, File, Form, Request, UploadFile
from sqlalchemy import func, select

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.models.file_meta import FileMeta
from app.schemas.admin import CourseUpsertRequest, QuestionUpsertRequest
from app.schemas.common import PageParams
from app.services.course_service import CourseService
from app.services.draft_service import DraftService
from app.services.file_service import FileService


router = APIRouter(tags=["管理-教学"])


@router.get("/courses")
def list_courses(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.admin_list_courses(
            db, user.id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.post("/courses")
def upsert_course(
    payload: CourseUpsertRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.upsert_course(
            db, user.id, payload.model_dump()
        ),
        request_id_of(request),
    )


@router.put("/courses/{course_id}")
def update_course(
    course_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.update_course(db, user.id, course_id, payload),
        request_id_of(request),
    )


@router.delete("/courses/{course_id}")
def delete_course(
    course_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.delete_course(db, user.id, course_id),
        request_id_of(request),
    )


@router.get("/courses/{course_id}/chapters")
def chapters(
    course_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        {"items": CourseService.list_chapters(db, course_id)},
        request_id_of(request),
    )


@router.post("/courses/{course_id}/chapters")
def create_chapter(
    course_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.create_chapter(db, user.id, course_id, payload),
        request_id_of(request),
    )


@router.put("/chapters/{chapter_id}")
def update_chapter(
    chapter_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.update_chapter(db, user.id, chapter_id, payload),
        request_id_of(request),
    )


@router.delete("/chapters/{chapter_id}")
def delete_chapter(
    chapter_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.delete_chapter(db, user.id, chapter_id),
        request_id_of(request),
    )


@router.put("/courses/{course_id}/draft")
def course_draft(
    course_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = DraftService.autosave(
        db,
        biz_type="course",
        biz_id=course_id,
        editor_id=user.id,
        editor_role="teacher",
        content=payload.get("content"),
        file_ids=payload.get("file_ids"),
        client_version=int(payload["client_version"]),
    )
    return success(data, request_id_of(request))


@router.get("/questions")
def list_questions(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    course_id: int | None = None,
    type: str | None = None,
    keyword: str | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.list_questions(
            db, params.page, params.page_size, course_id, type, keyword
        ),
        request_id_of(request),
    )


@router.post("/questions")
def create_question(
    payload: QuestionUpsertRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.create_question(db, user.id, payload.model_dump()),
        request_id_of(request),
    )


@router.put("/questions/{question_id}")
def update_question(
    question_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.update_question(db, user.id, question_id, payload),
        request_id_of(request),
    )


@router.delete("/questions/{question_id}")
def delete_question(
    question_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.delete_question(db, user.id, question_id),
        request_id_of(request),
    )


@router.post("/questions/import")
def import_questions(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    file: UploadFile = File(...),
):
    return success(
        CourseService.import_questions(db, user.id, file.file.read()),
        request_id_of(request),
    )


@router.get("/assessments")
def list_assessments(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CourseService.list_assessments(db, params.page, params.page_size),
        request_id_of(request),
    )


@router.post("/assessments")
def create_assessment(
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.create_assessment(db, user.id, payload),
        request_id_of(request),
    )


@router.delete("/assessments/{assessment_id}")
def delete_assessment(
    assessment_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.delete_assessment(db, user.id, assessment_id),
        request_id_of(request),
    )


@router.get("/assessments/{assessment_id}/grades")
def assessment_grades(
    assessment_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.assessment_grades(db, user.id, assessment_id),
        request_id_of(request),
    )


@router.post("/assessments/upload")
def upload_assessment_file(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    file: UploadFile = File(...),
    biz_ref_id: int = Form(...),
    client_token: str | None = Form(default=None),
):
    return success(
        FileService.save(
            db,
            upload=file,
            biz_type="assessment",
            biz_ref_type="assessment",
            biz_ref_id=biz_ref_id,
            uploaded_by=user.id,
            client_token=client_token,
        ),
        request_id_of(request),
    )


@router.post("/assessment-questions")
def link_question(
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.link_assessment_question(db, user.id, payload),
        request_id_of(request),
    )


@router.get("/materials")
def list_materials(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    course_id: int | None = None,
    keyword: str | None = None,
):
    conditions = [FileMeta.biz_type == "material", FileMeta.is_deleted.is_(False)]
    if course_id:
        conditions.append(FileMeta.biz_ref_id == course_id)
    if keyword:
        conditions.append(FileMeta.original_name.like(f"%{keyword}%"))
    total = db.scalar(select(func.count(FileMeta.id)).where(*conditions)) or 0
    rows = db.scalars(
        select(FileMeta)
        .where(*conditions)
        .order_by(FileMeta.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return success(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": r.id,
                    "course_id": r.biz_ref_id,
                    "chapter_id": None,
                    "title": r.original_name,
                    "file_name": r.original_name,
                    "file_id": r.id,
                    "file_size": r.size_bytes,
                    "visible_range": "全班",
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ],
        },
        request_id_of(request),
    )


@router.delete("/materials/{material_id}")
def delete_material(
    material_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CourseService.delete_material(db, user.id, material_id),
        request_id_of(request),
    )


@router.post("/materials/upload")
def upload_material(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    file: UploadFile = File(...),
    biz_ref_type: str = Form("course_material"),
    biz_ref_id: int = Form(...),
    client_token: str | None = Form(default=None),
):
    data = FileService.save(
        db,
        upload=file,
        biz_type="material",
        biz_ref_type=biz_ref_type,
        biz_ref_id=biz_ref_id,
        uploaded_by=user.id,
        client_token=client_token,
    )
    return success(data, request_id_of(request))
