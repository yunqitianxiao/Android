"""后台仪表盘与班级统计。"""

from collections import defaultdict

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.models.user import User
from app.models.user_portrait import UserPortrait
from app.services.course_service import CourseService
from app.services.skill_service import DIMENSION_KEYS


router = APIRouter(tags=["管理-仪表盘"])


@router.get("/dashboard")
def dashboard(user: TeacherUser, request: Request, db: DbSession):
    return success(CourseService.dashboard(db), request_id_of(request))


@router.get("/analytics/class")
def class_analytics(user: TeacherUser, request: Request, db: DbSession):
    scope = CourseService.teacher_scope(db, user.id)
    conditions = [User.is_deleted.is_(False)]
    if scope is not None:
        conditions.append(User.class_name.in_(scope))
    students = list(db.scalars(select(User).where(*conditions)).all())

    portraits: dict[int, UserPortrait] = {}
    if students:
        for portrait in db.scalars(
            select(UserPortrait).where(
                UserPortrait.user_id.in_([student.id for student in students]),
                UserPortrait.is_deleted.is_(False),
            )
        ):
            portraits[portrait.user_id] = portrait

    aggregates: dict[str, dict] = defaultdict(
        lambda: {
            "student_count": 0,
            "portrait_count": 0,
            "sums": {key: 0.0 for key in DIMENSION_KEYS},
            "counts": {key: 0 for key in DIMENSION_KEYS},
        }
    )
    for student in students:
        entry = aggregates[student.class_name or "未分班"]
        entry["student_count"] += 1
        portrait = portraits.get(student.id)
        if portrait is None:
            continue
        entry["portrait_count"] += 1
        dimensions = portrait.dimensions or {}
        for key in DIMENSION_KEYS:
            score = (dimensions.get(key) or {}).get("score")
            if isinstance(score, (int, float)) and not isinstance(score, bool):
                entry["sums"][key] += float(score)
                entry["counts"][key] += 1

    items = [
        {
            "class_name": class_name,
            "student_count": entry["student_count"],
            "portrait_count": entry["portrait_count"],
            "dimension_avg": {
                key: (
                    round(entry["sums"][key] / entry["counts"][key], 1)
                    if entry["counts"][key]
                    else None
                )
                for key in DIMENSION_KEYS
            },
        }
        for class_name, entry in sorted(aggregates.items())
    ]
    return success({"items": items, "teacher_portrait": None}, request_id_of(request))
