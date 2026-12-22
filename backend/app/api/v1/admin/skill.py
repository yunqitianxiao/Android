"""Skill 版本、热重载与发布。"""

from fastapi import APIRouter, Request

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.schemas.admin import SkillUpdateRequest
from app.services.skill_service import SkillService


router = APIRouter(prefix="/skill", tags=["管理-Skill"])


@router.get("")
def skill_current(user: TeacherUser, request: Request, db: DbSession):
    return success(SkillService.metadata(), request_id_of(request))


@router.get("/versions")
def versions(user: TeacherUser, request: Request, db: DbSession):
    return success(SkillService.list_versions(db), request_id_of(request))


@router.post("/reload")
def reload_skill(user: TeacherUser, request: Request):
    return success(SkillService.reload(), request_id_of(request))


@router.post("")
def publish_skill(
    payload: SkillUpdateRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = SkillService.publish(
        db,
        user.id,
        payload.content,
        payload.rubric_version,
        str(payload.client_token),
    )
    return success(data, request_id_of(request))
