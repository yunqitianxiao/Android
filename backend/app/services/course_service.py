"""课程、测评和仪表盘的最小服务。

完整课程/测评业务不属于本次编码范围，但管理员接口依赖课程、成绩和题目表。这里只实现
接口合同所需的读写与统计，不实现完整教务流程，避免越界扩展。
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.database.base import now_cn
from app.models.admin_user import AdminUser
from app.models.ai_config import AIConfig
from app.models.assessment import Assessment
from app.models.assessment_grade import AssessmentGrade
from app.models.assessment_question import AssessmentQuestion
from app.models.assessment_submission import AssessmentSubmission
from app.models.course import Course
from app.models.course_chapter import CourseChapter
from app.models.course_material import CourseMaterial
from app.models.creation_task import CreationTask
from app.models.file_meta import FileMeta
from app.models.peer_review_task import PeerReviewTask
from app.models.portrait_evidence import PortraitEvidence
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.user import User
from app.models.user_portrait import UserPortrait
from app.services.auth_service import audit
from app.services.file_service import FileService


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError as exc:
        raise BizError(ErrorCode.STUDENT_ID_INVALID, "时间格式必须为 ISO 8601") from exc


def _parse_status(value: Any) -> int:
    """测评状态按 LLD 为整型；非法输入归入参数校验失败，不能冒泡成 500。

    修复 D03：管理端传入 "published" 等字符串时，int() 抛 ValueError 导致 50000。
    """
    try:
        return int(value)
    except (TypeError, ValueError):
        raise BizError(
            ErrorCode.STUDENT_ID_INVALID,
            "status 必须为整数：0 未发布、1 已发布",
        ) from None


class CourseService:
    @staticmethod
    def teacher_scope(
        db: Session, teacher_id: int
    ) -> set[str] | None:
        """返回教师可见班级；None 表示课程未限定班级，空集表示没有课程。"""
        courses = list(
            db.scalars(
                select(Course).where(
                    Course.teacher_id == teacher_id,
                    Course.is_deleted.is_(False),
                )
            ).all()
        )
        if not courses:
            return set()
        scopes: set[str] = set()
        for course in courses:
            values = course.class_scope or []
            if not values:
                return None
            scopes.update(str(item) for item in values)
        return scopes

    @staticmethod
    def teacher_can_access_student(
        db: Session, teacher_id: int, student: User
    ) -> bool:
        scope = CourseService.teacher_scope(db, teacher_id)
        return scope is None or student.class_name in scope

    @staticmethod
    def student_courses(db: Session, page: int, page_size: int) -> dict[str, Any]:
        conditions = [Course.status == 1, Course.is_deleted.is_(False)]
        total = db.scalar(select(func.count(Course.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(Course)
            .where(*conditions)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "course_id": row.id,
                    "course_name": row.course_name,
                    "status": row.status,
                }
                for row in rows
            ],
        }

    @staticmethod
    def grade_summary(
        db: Session, target_user_id: int, include_unpublished: bool
    ) -> dict[str, Any]:
        conditions = [AssessmentGrade.user_id == target_user_id]
        if not include_unpublished:
            conditions.append(AssessmentGrade.published.is_(True))
        rows = list(
            db.execute(
                select(AssessmentGrade, Assessment)
                .join(Assessment, Assessment.id == AssessmentGrade.assessment_id)
                .where(*conditions)
                .order_by(AssessmentGrade.graded_at.desc())
            ).all()
        )
        if not rows:
            return {
                "total_score": None,
                "max_score": Decimal("100"),
                "weighted_rule": "equal",
                "graded_count": 0,
                "total_count": db.scalar(
                    select(func.count(Assessment.id)).where(
                        Assessment.is_deleted.is_(False)
                    )
                )
                or 0,
                "items": [],
            }
        configured = any(row.AssessmentGrade.weight is not None for row in rows)
        default_weight = Decimal("1") / Decimal(len(rows))
        total = Decimal("0")
        items = []
        for grade, assessment in rows:
            weight = grade.weight if grade.weight is not None else default_weight
            percentage = (
                grade.score / grade.max_score * Decimal("100")
                if grade.max_score
                else Decimal("0")
            )
            total += percentage * weight
            items.append(
                {
                    "assessment_id": assessment.id,
                    "assessment_title": assessment.title,
                    "score": grade.score,
                    "max_score": grade.max_score,
                    "weight": float(weight),
                    "graded_at": grade.graded_at,
                    "feedback": grade.feedback,
                }
            )
        return {
            "total_score": round(float(total), 2),
            "max_score": Decimal("100"),
            "weighted_rule": "configured" if configured else "equal",
            "graded_count": len(rows),
            "total_count": db.scalar(
                select(func.count(Assessment.id)).where(
                    Assessment.is_deleted.is_(False)
                )
            )
            or 0,
            "items": items,
        }

    @staticmethod
    def dashboard(db: Session) -> dict[str, Any]:
        ai_status = db.scalar(
            select(AIConfig.status).where(AIConfig.config_key == "default")
        ) or "inactive"
        student_count = db.scalar(
            select(func.count(User.id)).where(User.is_deleted.is_(False))
        ) or 0
        account_count = student_count + (
            db.scalar(
                select(func.count(AdminUser.id)).where(AdminUser.is_deleted.is_(False))
            )
            or 0
        )
        portrait_count = db.scalar(
            select(func.count(UserPortrait.id)).where(UserPortrait.is_deleted.is_(False))
        ) or 0
        creation_total = db.scalar(
            select(func.count(CreationTask.id)).where(
                CreationTask.is_deleted.is_(False)
            )
        ) or 0
        review_total = db.scalar(
            select(func.count(PeerReviewTask.id)).where(
                PeerReviewTask.is_deleted.is_(False)
            )
        ) or 0
        review_published = db.scalar(
            select(func.count(PeerReviewTask.id)).where(
                PeerReviewTask.is_deleted.is_(False),
                PeerReviewTask.published.is_(True),
            )
        ) or 0
        class_rows = db.execute(
            select(
                User.class_name,
                func.count(User.id),
                func.avg(UserPortrait.evidence_count),
            )
            .outerjoin(UserPortrait, UserPortrait.user_id == User.id)
            .where(User.is_deleted.is_(False))
            .group_by(User.class_name)
        ).all()
        return {
            "students": student_count,
            "accounts": account_count,
            "ai_status": ai_status,
            "portraits": portrait_count,
            "creation_progress": {
                "total": creation_total,
                "submitted_percent": 0 if creation_total == 0 else None,
            },
            "review_progress": {
                "total": review_total,
                "published": review_published,
            },
            "class_portrait_stats": [
                {
                    "class_name": class_name,
                    "student_count": count,
                    "valid_samples": int(avg_evidence or 0),
                }
                for class_name, count, avg_evidence in class_rows
            ],
            "recent_activities": [],
            "teacher_portrait": None,
        }

    @staticmethod
    def admin_list_courses(
        db: Session, teacher_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [
            Course.is_deleted.is_(False),
            Course.teacher_id == teacher_id,
        ]
        total = db.scalar(select(func.count(Course.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(Course)
            .where(*conditions)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": row.id,
                    "course_code": row.course_code,
                    "course_name": row.course_name,
                    "teacher_id": row.teacher_id,
                    "major": row.major,
                    "class_scope": row.class_scope,
                    "status": row.status,
                }
                for row in rows
            ],
        }

    @staticmethod
    def upsert_course(
        db: Session, teacher_id: int, values: dict[str, Any]
    ) -> dict[str, Any]:
        row = db.scalar(
            select(Course).where(Course.course_code == values["course_code"])
        )
        if row is None:
            row = Course(teacher_id=teacher_id, **values)
            db.add(row)
        else:
            if row.teacher_id != teacher_id:
                raise BizError(ErrorCode.COURSE_SCOPE_FORBIDDEN, "无权维护该课程")
            for key, value in values.items():
                setattr(row, key, value)
        db.flush()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="upsert_course",
            target_type="course",
            target_id=row.id,
        )
        db.commit()
        return {"course_id": row.id}

    @staticmethod
    def _owned_course(db: Session, teacher_id: int, course_id: int) -> Course:
        course = db.get(Course, course_id)
        if course is None or course.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "课程不存在")
        if course.teacher_id != teacher_id:
            raise BizError(ErrorCode.COURSE_SCOPE_FORBIDDEN, "无权维护该课程")
        return course

    @staticmethod
    def update_course(
        db: Session, teacher_id: int, course_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        course = CourseService._owned_course(db, teacher_id, course_id)
        if payload.get("course_code") is not None or payload.get("code") is not None:
            code = str(payload.get("course_code") or payload.get("code")).strip()
            if not 1 <= len(code) <= 32:
                raise BizError(ErrorCode.STUDENT_ID_INVALID, "课程代码须为 1—32 个字符")
            duplicate = db.scalar(
                select(Course).where(
                    Course.course_code == code, Course.id != course.id
                )
            )
            if duplicate is not None:
                raise BizError(ErrorCode.STUDENT_ID_INVALID, "课程代码已存在")
            course.course_code = code
        if "course_name" in payload or "name" in payload:
            name = str(payload.get("course_name") or payload.get("name") or "").strip()
            if not 1 <= len(name) <= 128:
                raise BizError(ErrorCode.STUDENT_ID_INVALID, "课程名称须为 1—128 个字符")
            course.course_name = name
        if "major" in payload:
            course.major = str(payload["major"])
        if "description" in payload:
            course.description = payload["description"]
        if "grade" in payload:
            course.grade = payload["grade"]
        if "class_scope" in payload:
            course.class_scope = payload["class_scope"]
        if "status" in payload:
            course.status = int(payload["status"])
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="update_course",
            target_type="course",
            target_id=course.id,
        )
        db.commit()
        return {"course_id": course.id}

    @staticmethod
    def delete_course(db: Session, teacher_id: int, course_id: int) -> dict[str, Any]:
        course = CourseService._owned_course(db, teacher_id, course_id)
        course.is_deleted = True
        course.status = 0
        for chapter in db.scalars(
            select(CourseChapter).where(
                CourseChapter.course_id == course_id,
                CourseChapter.is_deleted.is_(False),
            )
        ).all():
            chapter.is_deleted = True
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_course",
            target_type="course",
            target_id=course.id,
        )
        db.commit()
        return {"course_id": course.id, "deleted": True}

    @staticmethod
    def update_question(
        db: Session, teacher_id: int, question_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        question = db.get(Question, question_id)
        if question is None or question.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "题目不存在")
        CourseService._owned_course(db, teacher_id, question.course_id)
        if "stem" in payload:
            stem = str(payload["stem"]).strip()
            if not stem:
                raise BizError(ErrorCode.STUDENT_ID_INVALID, "题干不能为空")
            question.stem = stem
        if payload.get("question_type") is not None or payload.get("type") is not None:
            question.question_type = str(
                payload.get("question_type") or payload.get("type")
            )
        if payload.get("default_score") is not None or payload.get("score") is not None:
            question.default_score = Decimal(
                str(payload.get("default_score", payload.get("score")))
            )
        if "answer" in payload:
            question.answer = payload["answer"]
        if "analysis" in payload:
            question.analysis = payload["analysis"]
        if "status" in payload:
            question.status = int(payload["status"])
        if "options" in payload:
            for row in db.scalars(
                select(QuestionOption).where(
                    QuestionOption.question_id == question.id
                )
            ).all():
                db.delete(row)
            # 先落删除，避免同键 INSERT 与 DELETE 在同一批 flush 中顺序不确定。
            db.flush()
            for index, option in enumerate(payload["options"] or [], start=1):
                if isinstance(option, str):
                    option = {"key": chr(64 + index), "text": option}
                db.add(
                    QuestionOption(
                        question_id=question.id,
                        option_key=str(option.get("key", chr(64 + index))),
                        option_text=str(option.get("text", "")),
                        is_correct=bool(option.get("is_correct", False)),
                        sort_order=index,
                    )
                )
        question.version += 1
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="update_question",
            target_type="question",
            target_id=question.id,
        )
        db.commit()
        return {"question_id": question.id}

    @staticmethod
    def delete_question(
        db: Session, teacher_id: int, question_id: int
    ) -> dict[str, Any]:
        question = db.get(Question, question_id)
        if question is None or question.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "题目不存在")
        CourseService._owned_course(db, teacher_id, question.course_id)
        question.is_deleted = True
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_question",
            target_type="question",
            target_id=question.id,
        )
        db.commit()
        return {"question_id": question.id, "deleted": True}

    @staticmethod
    def list_questions(
        db: Session,
        page: int,
        page_size: int,
        course_id: int | None,
        question_type: str | None = None,
        keyword: str | None = None,
    ) -> dict[str, Any]:
        conditions = [Question.is_deleted.is_(False)]
        if course_id:
            conditions.append(Question.course_id == course_id)
        if question_type:
            conditions.append(Question.question_type == question_type)
        if keyword:
            conditions.append(Question.stem.like(f"%{keyword}%"))
        total = db.scalar(select(func.count(Question.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(Question)
            .where(*conditions)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        option_rows = db.scalars(
            select(QuestionOption)
            .where(QuestionOption.question_id.in_([row.id for row in rows] or [0]))
            .order_by(QuestionOption.sort_order)
        ).all()
        options_by_question: dict[int, list[dict[str, Any]]] = {}
        for option in option_rows:
            options_by_question.setdefault(option.question_id, []).append(
                {
                    "key": option.option_key,
                    "text": option.option_text,
                    "is_correct": bool(option.is_correct),
                }
            )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": row.id,
                    "course_id": row.course_id,
                    "stem": row.stem,
                    "question_type": row.question_type,
                    "default_score": row.default_score,
                    "answer": row.answer,
                    "options": options_by_question.get(row.id, []),
                    "version": row.version,
                }
                for row in rows
            ],
        }

    @staticmethod
    def create_question(
        db: Session, teacher_id: int, values: dict[str, Any]
    ) -> dict[str, Any]:
        options = values.pop("options", None) or []
        row = Question(**values)
        db.add(row)
        db.flush()
        for index, option in enumerate(options, start=1):
            db.add(
                QuestionOption(
                    question_id=row.id,
                    option_key=str(option.get("key", index)),
                    option_text=str(option.get("text", "")),
                    is_correct=bool(option.get("is_correct", False)),
                    sort_order=index,
                )
            )
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="create_question",
            target_type="question",
            target_id=row.id,
        )
        db.commit()
        return {"question_id": row.id}

    @staticmethod
    def list_assessments(
        db: Session, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [Assessment.is_deleted.is_(False)]
        total = db.scalar(select(func.count(Assessment.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(Assessment)
            .where(*conditions)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": row.id,
                    "title": row.title,
                    "course_id": row.course_id,
                    "file_id": row.file_id,
                    "start_at": row.start_at,
                    "end_at": row.end_at,
                    "status": row.status,
                }
                for row in rows
            ],
        }

    @staticmethod
    def create_assessment(
        db: Session, teacher_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        row = Assessment(
            course_id=int(payload["course_id"]),
            title=str(payload["title"]),
            description=payload.get("description"),
            file_id=payload.get("file_id"),
            class_scope=payload.get("class_scope"),
            start_at=_parse_datetime(payload.get("start_at")),
            end_at=_parse_datetime(payload.get("end_at")),
            max_submit_count=int(payload.get("max_submit_count", 1)),
            status=_parse_status(payload.get("status", 0)),
        )
        db.add(row)
        db.flush()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="create_assessment",
            target_type="assessment",
            target_id=row.id,
        )
        db.commit()
        return {"assessment_id": row.id}

    @staticmethod
    def link_assessment_question(
        db: Session, teacher_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        question = db.get(Question, int(payload["question_id"]))
        if question is None or question.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "题目不存在")
        options = db.scalars(
            select(QuestionOption).where(QuestionOption.question_id == question.id)
        ).all()
        snapshot = {
            "question_id": question.id,
            "stem": question.stem,
            "question_type": question.question_type,
            "answer": question.answer,
            "analysis": question.analysis,
            "options": [
                {
                    "key": row.option_key,
                    "text": row.option_text,
                    "is_correct": row.is_correct,
                }
                for row in options
            ],
        }
        row = AssessmentQuestion(
            assessment_id=int(payload["assessment_id"]),
            question_id=question.id,
            question_order=int(payload["question_order"]),
            score=payload.get("score", question.default_score),
            question_snapshot=snapshot,
            question_version=question.version,
            weight=payload.get("weight"),
        )
        db.add(row)
        db.flush()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="link_assessment_question",
            target_type="assessment_question",
            target_id=row.id,
        )
        db.commit()
        return {"assessment_question_id": row.id}

    @staticmethod
    def list_chapters(db: Session, course_id: int) -> list[dict[str, Any]]:
        rows = db.scalars(
            select(CourseChapter)
            .where(
                CourseChapter.course_id == course_id,
                CourseChapter.is_deleted.is_(False),
            )
            .order_by(CourseChapter.chapter_no)
        ).all()
        return [
            {
                "id": row.id,
                "course_id": row.course_id,
                "chapter_no": row.chapter_no,
                "title": row.title,
                "description": row.description,
                "status": row.status,
            }
            for row in rows
        ]

    @staticmethod
    def create_chapter(
        db: Session, teacher_id: int, course_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        course = db.get(Course, course_id)
        if course is None or course.teacher_id != teacher_id:
            raise BizError(ErrorCode.COURSE_SCOPE_FORBIDDEN, "无权维护该课程")
        row = CourseChapter(
            course_id=course_id,
            chapter_no=int(payload["chapter_no"]),
            title=str(payload["title"]),
            description=payload.get("description"),
            status=int(payload.get("status", 1)),
        )
        db.add(row)
        db.flush()
        db.commit()
        return {"chapter_id": row.id}

    @staticmethod
    def _owned_chapter(
        db: Session, teacher_id: int, chapter_id: int
    ) -> CourseChapter:
        chapter = db.get(CourseChapter, chapter_id)
        if chapter is None or chapter.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "章节不存在")
        CourseService._owned_course(db, teacher_id, chapter.course_id)
        return chapter

    @staticmethod
    def update_chapter(
        db: Session, teacher_id: int, chapter_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        chapter = CourseService._owned_chapter(db, teacher_id, chapter_id)
        if payload.get("chapter_no") is not None or payload.get("sort_order") is not None:
            chapter.chapter_no = int(
                payload.get("chapter_no", payload.get("sort_order"))
            )
        if "title" in payload:
            title = str(payload["title"]).strip()
            if not title:
                raise BizError(ErrorCode.STUDENT_ID_INVALID, "章节标题不能为空")
            chapter.title = title
        if "description" in payload:
            chapter.description = payload["description"]
        if "status" in payload:
            chapter.status = int(payload["status"])
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="update_chapter",
            target_type="course_chapter",
            target_id=chapter.id,
        )
        db.commit()
        return {"chapter_id": chapter.id}

    @staticmethod
    def delete_chapter(
        db: Session, teacher_id: int, chapter_id: int
    ) -> dict[str, Any]:
        chapter = CourseService._owned_chapter(db, teacher_id, chapter_id)
        chapter.is_deleted = True
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_chapter",
            target_type="course_chapter",
            target_id=chapter.id,
        )
        db.commit()
        return {"chapter_id": chapter.id, "deleted": True}

    @staticmethod
    def delete_assessment(
        db: Session, teacher_id: int, assessment_id: int
    ) -> dict[str, Any]:
        assessment = db.get(Assessment, assessment_id)
        if assessment is None or assessment.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "测评不存在")
        CourseService._owned_course(db, teacher_id, assessment.course_id)
        assessment.is_deleted = True
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_assessment",
            target_type="assessment",
            target_id=assessment.id,
        )
        db.commit()
        return {"assessment_id": assessment.id, "deleted": True}

    @staticmethod
    def assessment_grades(
        db: Session, teacher_id: int, assessment_id: int
    ) -> list[dict[str, Any]]:
        assessment = db.get(Assessment, assessment_id)
        if assessment is None or assessment.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "测评不存在")
        CourseService._owned_course(db, teacher_id, assessment.course_id)
        rows = db.execute(
            select(AssessmentGrade, User, AssessmentSubmission)
            .join(User, User.id == AssessmentGrade.user_id)
            .outerjoin(
                AssessmentSubmission,
                AssessmentSubmission.id == AssessmentGrade.submission_id,
            )
            .where(AssessmentGrade.assessment_id == assessment_id)
            .order_by(User.student_id)
        ).all()
        return [
            {
                "student_id": student.student_id,
                "name": student.name,
                "class_name": student.class_name,
                "score": float(grade.score),
                "submitted_at": (
                    submission.submitted_at.isoformat()
                    if submission is not None and submission.submitted_at
                    else None
                ),
                "published": bool(grade.published),
            }
            for grade, student, submission in rows
        ]

    @staticmethod
    def delete_material(
        db: Session, teacher_id: int, material_id: int
    ) -> dict[str, Any]:
        row = db.get(FileMeta, material_id)
        if (
            row is None
            or row.is_deleted
            or row.biz_type != "material"
        ):
            raise BizError(ErrorCode.NOT_FOUND, "资料不存在")
        CourseService._owned_course(db, teacher_id, row.biz_ref_id)
        row.is_deleted = True
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_material",
            target_type="file_meta",
            target_id=row.id,
        )
        db.commit()
        return {"material_id": row.id, "deleted": True}

    @staticmethod
    def import_questions(
        db: Session, teacher_id: int, content: bytes
    ) -> dict[str, Any]:
        """题库批量导入按行容错，课程授权在每行写入前重新校验。"""
        try:
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise BizError(ErrorCode.FILE_INVALID, "Excel 文件格式不正确") from exc
        rows = workbook.active.iter_rows(values_only=True)
        headers = [str(value).strip() if value is not None else "" for value in next(rows)]
        if "course_id" not in headers or "stem" not in headers:
            raise BizError(ErrorCode.FILE_INVALID, "Excel 至少需要 course_id/stem 列")
        index = {name: headers.index(name) for name in headers}
        ok_count = 0
        failed: list[dict[str, Any]] = []
        for row_no, values in enumerate(rows, start=2):
            try:
                course_id = int(values[index["course_id"]])
                course = db.get(Course, course_id)
                if course is None or course.teacher_id != teacher_id:
                    raise ValueError("课程不存在或无权维护")
                question = Question(
                    course_id=course_id,
                    stem=str(values[index["stem"]]).strip(),
                    question_type=(
                        str(values[index["question_type"]]).strip()
                        if "question_type" in index
                        else "essay"
                    ),
                    default_score=(
                        values[index["default_score"]]
                        if "default_score" in index
                        else 0
                    ),
                    answer=(
                        str(values[index["answer"]])
                        if "answer" in index and values[index["answer"]] is not None
                        else None
                    ),
                )
                db.add(question)
                db.flush()
                ok_count += 1
            except Exception as exc:
                failed.append({"row": row_no, "reason": str(exc)})
        db.commit()
        return {"ok_count": ok_count, "failed": failed}

    # ---- 学生端：课程资料 ----

    @staticmethod
    def _material_item(row: FileMeta) -> dict[str, Any]:
        return {
            "id": row.id,
            "course_id": row.biz_ref_id,
            "chapter_id": None,
            "title": row.original_name,
            "file_name": row.original_name,
            "file_id": row.id,
            "file_size": row.size_bytes,
            "size_bytes": row.size_bytes,
            "mime_type": row.mime_type,
            "published_at": row.created_at,
            "downloadable": True,
        }

    @staticmethod
    def student_materials(
        db: Session, page: int, page_size: int, course_id: int | None
    ) -> dict[str, Any]:
        conditions = [FileMeta.biz_type == "material", FileMeta.is_deleted.is_(False)]
        if course_id:
            conditions.append(FileMeta.biz_ref_id == course_id)
        total = db.scalar(select(func.count(FileMeta.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(FileMeta)
            .where(*conditions)
            .order_by(FileMeta.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [CourseService._material_item(row) for row in rows],
        }

    @staticmethod
    def student_material(db: Session, material_id: int) -> dict[str, Any]:
        row = db.get(FileMeta, material_id)
        if row is None or row.is_deleted or row.biz_type != "material":
            raise BizError(ErrorCode.NOT_FOUND, "资料不存在或已删除")
        return CourseService._material_item(row)

    # ---- 学生端：测评 ----

    @staticmethod
    def _class_visible(row: Any, class_name: str) -> bool:
        scope = row.class_scope or []
        return not scope or class_name in [str(item) for item in scope]

    @staticmethod
    def _latest_submissions(
        db: Session, user_id: int, assessment_ids: list[int]
    ) -> dict[int, AssessmentSubmission]:
        if not assessment_ids:
            return {}
        rows = db.scalars(
            select(AssessmentSubmission)
            .where(
                AssessmentSubmission.user_id == user_id,
                AssessmentSubmission.is_deleted.is_(False),
                AssessmentSubmission.assessment_id.in_(assessment_ids),
            )
            .order_by(AssessmentSubmission.assessment_id, AssessmentSubmission.submit_count)
        ).all()
        # 最后一条即该任务最高提交次数。
        return {row.assessment_id: row for row in rows}

    @staticmethod
    def _assessment_visible(db: Session, assessment_id: int, class_name: str) -> Assessment:
        row = db.get(Assessment, assessment_id)
        if row is None or row.is_deleted or row.status != 1:
            raise BizError(ErrorCode.NOT_FOUND, "测评不存在或未发布")
        if not CourseService._class_visible(row, class_name):
            raise BizError(ErrorCode.NOT_FOUND, "测评不存在或未发布")
        return row

    @staticmethod
    def student_assessments(
        db: Session, user_id: int, class_name: str, page: int, page_size: int
    ) -> dict[str, Any]:
        rows = list(
            db.scalars(
                select(Assessment)
                .where(Assessment.status == 1, Assessment.is_deleted.is_(False))
                .order_by(Assessment.id.desc())
            ).all()
        )
        visible = [row for row in rows if CourseService._class_visible(row, class_name)]
        page_rows = visible[(page - 1) * page_size : page * page_size]
        submissions = CourseService._latest_submissions(
            db, user_id, [row.id for row in page_rows]
        )
        items = []
        for row in page_rows:
            submission = submissions.get(row.id)
            items.append(
                {
                    "id": row.id,
                    "title": row.title,
                    "start_at": row.start_at,
                    "end_at": row.end_at,
                    "status": row.status,
                    "submit_status": submission.status if submission else None,
                    "submitted_at": submission.submitted_at if submission else None,
                    "submit_count": submission.submit_count if submission else 0,
                }
            )
        return {
            "total": len(visible),
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    @staticmethod
    def student_assessment(
        db: Session, user_id: int, class_name: str, assessment_id: int
    ) -> dict[str, Any]:
        row = CourseService._assessment_visible(db, assessment_id, class_name)
        submission = CourseService._latest_submissions(db, user_id, [row.id]).get(row.id)
        file_info = None
        if row.file_id:
            meta = db.get(FileMeta, row.file_id)
            if meta and not meta.is_deleted:
                file_info = {
                    "file_id": meta.id,
                    "file_name": meta.original_name,
                    "size_bytes": meta.size_bytes,
                }
        return {
            "id": row.id,
            "course_id": row.course_id,
            "title": row.title,
            "description": row.description,
            "file": file_info,
            "class_scope": row.class_scope,
            "start_at": row.start_at,
            "end_at": row.end_at,
            "max_submit_count": row.max_submit_count,
            "status": row.status,
            "submit_status": submission.status if submission else None,
            "submitted_at": submission.submitted_at if submission else None,
            "submit_count": submission.submit_count if submission else 0,
        }

    @staticmethod
    def student_assessment_questions(
        db: Session, user_id: int, class_name: str, assessment_id: int
    ) -> dict[str, Any]:
        CourseService._assessment_visible(db, assessment_id, class_name)
        rows = db.scalars(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.assessment_id == assessment_id)
            .order_by(AssessmentQuestion.question_order)
        ).all()
        items = []
        for row in rows:
            snapshot = dict(row.question_snapshot or {})
            # 作答页面不得下发参考答案与分析；选项只保留键与文本。
            snapshot.pop("answer", None)
            snapshot.pop("analysis", None)
            snapshot["options"] = [
                {"key": option.get("key"), "text": option.get("text")}
                for option in (snapshot.get("options") or [])
            ]
            items.append(
                {
                    "question_order": row.question_order,
                    "question_id": row.question_id,
                    "score": row.score,
                    "weight": row.weight,
                    "question_version": row.question_version,
                    "question_snapshot": snapshot,
                }
            )
        return {"assessment_id": assessment_id, "items": items}

    @staticmethod
    def submit_assessment(
        db: Session,
        *,
        user_id: int,
        class_name: str,
        assessment_id: int,
        objective_answers: str | None,
        upload: Any,
        client_token: str | None,
        submit_count: int | None,
    ) -> dict[str, Any]:
        row = CourseService._assessment_visible(db, assessment_id, class_name)
        if row.end_at and now_cn() > row.end_at:
            raise BizError(ErrorCode.TASK_CLOSED, "测评已截止")
        answers = None
        if objective_answers:
            try:
                answers = json.loads(objective_answers)
            except json.JSONDecodeError as exc:
                raise BizError(
                    ErrorCode.STUDENT_ID_INVALID, "objective_answers 必须为 JSON 对象"
                ) from exc
            if not isinstance(answers, dict):
                raise BizError(
                    ErrorCode.STUDENT_ID_INVALID, "objective_answers 必须为 JSON 对象"
                )
        history = db.scalars(
            select(AssessmentSubmission)
            .where(
                AssessmentSubmission.assessment_id == assessment_id,
                AssessmentSubmission.user_id == user_id,
                AssessmentSubmission.is_deleted.is_(False),
            )
            .order_by(AssessmentSubmission.submit_count)
        ).all()
        if submit_count is not None:
            first = next((item for item in history if item.submit_count == submit_count), None)
            if first is not None:
                raise BizError(
                    ErrorCode.REVIEW_DUPLICATE,
                    "请勿重复提交",
                    data={
                        "submission_id": first.id,
                        "submit_count": first.submit_count,
                        "submitted_at": (
                            first.submitted_at.isoformat()
                            if first.submitted_at
                            else None
                        ),
                        "status": first.status,
                    },
                )
        next_count = (history[-1].submit_count if history else 0) + 1
        if next_count > row.max_submit_count:
            raise BizError(ErrorCode.SUBMIT_LIMIT, "已达到最大提交次数")
        submission = AssessmentSubmission(
            assessment_id=assessment_id,
            user_id=user_id,
            submit_count=next_count,
            objective_answers=answers,
            status="submitted",
            submitted_at=now_cn(),
        )
        db.add(submission)
        db.flush()
        if upload is not None:
            data = FileService.save(
                db,
                upload=upload,
                biz_type="assessment",
                biz_ref_type="assessment_submission",
                biz_ref_id=submission.id,
                uploaded_by=user_id,
                client_token=client_token,
            )
            submission.file_id = data["file_id"]
        audit(
            db,
            operator_id=user_id,
            operator_role="student",
            action="submit_assessment",
            target_type="assessment_submission",
            target_id=submission.id,
            request_id=client_token,
        )
        db.commit()
        return {
            "submission_id": submission.id,
            "submit_count": submission.submit_count,
            "submitted_at": submission.submitted_at,
            "status": submission.status,
        }

    @staticmethod
    def student_submissions(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [
            AssessmentSubmission.user_id == user_id,
            AssessmentSubmission.is_deleted.is_(False),
        ]
        total = db.scalar(
            select(func.count(AssessmentSubmission.id)).where(*conditions)
        ) or 0
        rows = db.execute(
            select(AssessmentSubmission, Assessment, AssessmentGrade)
            .join(Assessment, Assessment.id == AssessmentSubmission.assessment_id)
            .outerjoin(
                AssessmentGrade,
                (AssessmentGrade.submission_id == AssessmentSubmission.id)
                & (AssessmentGrade.published.is_(True)),
            )
            .where(*conditions)
            .order_by(AssessmentSubmission.submitted_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "submission_id": submission.id,
                    "assessment_id": assessment.id,
                    "assessment_title": assessment.title,
                    "submit_count": submission.submit_count,
                    "status": submission.status,
                    "submitted_at": submission.submitted_at,
                    "score": grade.score if grade else None,
                }
                for submission, assessment, grade in rows
            ],
        }
