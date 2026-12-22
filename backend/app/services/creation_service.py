"""创作管理占位服务。

本次不实现完整学生创作与版本提交业务，只提供管理员接口需要的任务、作品和版本读取。
所有读取按作品主键稳定排序，避免列表刷新顺序抖动。
"""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.database.base import now_cn
from app.models.creation_ai_assist_log import CreationAIAssistLog
from app.models.creation_task import CreationTask
from app.models.creation_work import CreationWork
from app.models.creation_work_version import CreationWorkVersion
from app.models.draft_snapshot import DraftSnapshot
from app.models.file_meta import FileMeta
from app.services.ai_config_service import AIConfigService
from app.services.ai_gateway import AIGateway, AIGatewayError
from app.services.auth_service import audit
from app.services.course_service import _parse_datetime
from app.services.draft_service import DraftService


class CreationService:
    @staticmethod
    def admin_list_tasks(
        db: Session, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [CreationTask.is_deleted.is_(False)]
        total = db.scalar(select(func.count(CreationTask.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(CreationTask)
            .where(*conditions)
            .order_by(CreationTask.id.desc())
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
                    "course_id": row.course_id,
                    "title": row.title,
                    "requirement": row.requirement,
                    "start_at": row.start_at,
                    "end_at": row.end_at,
                    "max_submit_count": row.max_submit_count,
                    "max_file_mb": row.max_file_mb,
                    "allowed_formats": row.allowed_formats or [],
                    "ai_assist_enabled": bool(row.ai_assist_enabled),
                    "in_review": bool(row.in_review),
                    "status": row.status,
                    "work_count": db.scalar(
                        select(func.count(CreationWork.id)).where(
                            CreationWork.task_id == row.id,
                            CreationWork.is_deleted.is_(False),
                        )
                    )
                    or 0,
                    "submitted_count": db.scalar(
                        select(func.count(CreationWork.id)).where(
                            CreationWork.task_id == row.id,
                            CreationWork.is_deleted.is_(False),
                            CreationWork.status == "submitted",
                        )
                    )
                    or 0,
                }
                for row in rows
            ],
        }

    @staticmethod
    def admin_create_task(
        db: Session, teacher_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        row = CreationTask(
            course_id=int(payload["course_id"]),
            title=str(payload["title"]),
            requirement=str(payload.get("requirement", "")),
            start_at=_parse_datetime(payload.get("start_at")),
            end_at=_parse_datetime(payload.get("end_at")),
            allowed_formats=payload.get("allowed_formats") or ["pdf", "docx"],
            max_file_mb=int(payload.get("max_file_mb", 50)),
            max_submit_count=int(payload.get("max_submit_count", 3)),
            ai_assist_enabled=bool(payload.get("ai_assist_enabled", False)),
            in_review=bool(payload.get("in_review", False)),
            class_scope=payload.get("class_scope"),
            status=str(payload.get("status", "published")),
        )
        db.add(row)
        db.flush()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="create_creation_task",
            target_type="creation_task",
            target_id=row.id,
        )
        db.commit()
        return {"task_id": row.id}

    _TASK_STATUS = {"0": "draft", "1": "published", "2": "closed"}

    @staticmethod
    def admin_update_task(
        db: Session, teacher_id: int, task_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        task = db.get(CreationTask, task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "创作任务不存在")
        if payload.get("course_id") is not None:
            task.course_id = int(payload["course_id"])
        if payload.get("title") is not None:
            title = str(payload["title"]).strip()
            if not 1 <= len(title) <= 128:
                raise BizError(ErrorCode.STUDENT_ID_INVALID, "任务标题须为 1—128 个字符")
            task.title = title
        if "requirement" in payload or "requirements" in payload:
            task.requirement = str(
                payload.get("requirement", payload.get("requirements")) or ""
            )
        if "start_at" in payload or "start_date" in payload:
            task.start_at = _parse_datetime(
                payload.get("start_at", payload.get("start_date"))
            )
        if "end_at" in payload or "deadline" in payload:
            task.end_at = _parse_datetime(
                payload.get("end_at", payload.get("deadline"))
            )
        if "ai_assist_enabled" in payload:
            task.ai_assist_enabled = bool(payload["ai_assist_enabled"])
        if "max_submit_count" in payload:
            task.max_submit_count = int(payload["max_submit_count"])
        if "max_file_mb" in payload:
            task.max_file_mb = int(payload["max_file_mb"])
        if "allowed_formats" in payload:
            task.allowed_formats = payload["allowed_formats"]
        if "class_scope" in payload:
            task.class_scope = payload["class_scope"]
        if "in_review" in payload:
            task.in_review = bool(payload["in_review"])
        if payload.get("status") is not None:
            raw = str(payload["status"])
            task.status = CreationService._TASK_STATUS.get(raw, raw)
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="update_creation_task",
            target_type="creation_task",
            target_id=task.id,
        )
        db.commit()
        return {"task_id": task.id, "status": task.status}

    @staticmethod
    def admin_delete_task(
        db: Session, teacher_id: int, task_id: int
    ) -> dict[str, Any]:
        task = db.get(CreationTask, task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "创作任务不存在")
        task.is_deleted = True
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="delete_creation_task",
            target_type="creation_task",
            target_id=task.id,
        )
        db.commit()
        return {"task_id": task.id, "deleted": True}

    @staticmethod
    def admin_assist_logs(
        db: Session, work_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        work = db.get(CreationWork, work_id)
        if work is None or work.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "作品不存在")
        total = db.scalar(
            select(func.count(CreationAIAssistLog.id)).where(
                CreationAIAssistLog.work_id == work_id
            )
        ) or 0
        rows = db.scalars(
            select(CreationAIAssistLog)
            .where(CreationAIAssistLog.work_id == work_id)
            .order_by(CreationAIAssistLog.id.desc())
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
                    "work_id": row.work_id,
                    "assist_type": row.assist_type,
                    "assist_count": row.assist_count,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ],
        }

    @staticmethod
    def admin_works(
        db: Session, task_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [
            CreationWork.task_id == task_id,
            CreationWork.is_deleted.is_(False),
        ]
        total = db.scalar(select(func.count(CreationWork.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(CreationWork)
            .where(*conditions)
            .order_by(CreationWork.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "work_id": row.id,
                    "user_id": row.user_id,
                    "title": row.title,
                    "status": row.status,
                    "current_version_id": row.current_version_id,
                    "submit_count": row.submit_count,
                    "teacher_feedback": row.teacher_feedback,
                }
                for row in rows
            ],
        }

    @staticmethod
    def versions(
        db: Session, work_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        work = db.get(CreationWork, work_id)
        if work is None or work.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "作品不存在")
        current_version_no = db.scalar(
            select(CreationWorkVersion.version_no).where(
                CreationWorkVersion.id == work.current_version_id
            )
        )
        total = db.scalar(
            select(func.count(CreationWorkVersion.id)).where(
                CreationWorkVersion.work_id == work_id
            )
        ) or 0
        rows = db.scalars(
            select(CreationWorkVersion)
            .where(CreationWorkVersion.work_id == work_id)
            .order_by(CreationWorkVersion.version_no.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "current_version_no": current_version_no,
            "items": [
                {
                    "version_id": row.id,
                    "version_no": row.version_no,
                    "title": row.title,
                    "content": row.content,
                    "file_id": row.file_id,
                    "ai_declared": bool(row.ai_declared),
                    "content_hash": row.content_hash,
                    "submitted_at": row.submitted_at,
                }
                for row in rows
            ],
        }

    @staticmethod
    def feedback(
        db: Session, teacher_id: int, work_id: int, feedback: str
    ) -> dict[str, Any]:
        work = db.get(CreationWork, work_id)
        if work is None or work.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "作品不存在")
        work.teacher_feedback = feedback
        if work.status == "submitted":
            work.status = "returned"
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="feedback_creation_work",
            target_type="creation_work",
            target_id=work.id,
        )
        db.commit()
        return {"work_id": work.id, "status": work.status}

    # ---- 学生端：任务与作品 ----

    @staticmethod
    def _class_visible(task: CreationTask, class_name: str) -> bool:
        scope = task.class_scope or []
        return not scope or class_name in [str(item) for item in scope]

    @staticmethod
    def _student_task(db: Session, task_id: int, class_name: str) -> CreationTask:
        task = db.get(CreationTask, task_id)
        if (
            task is None
            or task.is_deleted
            or task.status != "published"
            or not CreationService._class_visible(task, class_name)
        ):
            raise BizError(ErrorCode.NOT_FOUND, "创作任务不存在或未发布")
        return task

    @staticmethod
    def _version_no(db: Session, version_id: int | None) -> int | None:
        if not version_id:
            return None
        return db.scalar(
            select(CreationWorkVersion.version_no).where(
                CreationWorkVersion.id == version_id
            )
        )

    @staticmethod
    def _work_brief(db: Session, work: CreationWork) -> dict[str, Any]:
        return {
            "work_id": work.id,
            "title": work.title,
            "status": work.status,
            "submit_count": work.submit_count,
            "current_version_no": CreationService._version_no(
                db, work.current_version_id
            ),
            "teacher_feedback": work.teacher_feedback,
        }

    @staticmethod
    def student_tasks(
        db: Session, user_id: int, class_name: str, page: int, page_size: int
    ) -> dict[str, Any]:
        rows = list(
            db.scalars(
                select(CreationTask)
                .where(
                    CreationTask.status == "published",
                    CreationTask.is_deleted.is_(False),
                )
                .order_by(CreationTask.id.desc())
            ).all()
        )
        visible = [
            row for row in rows if CreationService._class_visible(row, class_name)
        ]
        page_rows = visible[(page - 1) * page_size : page * page_size]
        works = db.scalars(
            select(CreationWork).where(
                CreationWork.user_id == user_id,
                CreationWork.is_deleted.is_(False),
                CreationWork.task_id.in_([row.id for row in page_rows] or [0]),
            )
        ).all()
        by_task = {work.task_id: work for work in works}
        items = []
        for task in page_rows:
            work = by_task.get(task.id)
            items.append(
                {
                    "id": task.id,
                    "course_id": task.course_id,
                    "title": task.title,
                    "start_at": task.start_at,
                    "end_at": task.end_at,
                    "status": task.status,
                    "max_submit_count": task.max_submit_count,
                    "max_file_mb": task.max_file_mb,
                    "ai_assist_enabled": bool(task.ai_assist_enabled),
                    "my_work": CreationService._work_brief(db, work) if work else None,
                }
            )
        return {
            "total": len(visible),
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    @staticmethod
    def student_task_detail(
        db: Session, user_id: int, class_name: str, task_id: int
    ) -> dict[str, Any]:
        task = CreationService._student_task(db, task_id, class_name)
        work = db.scalar(
            select(CreationWork).where(
                CreationWork.task_id == task.id,
                CreationWork.user_id == user_id,
                CreationWork.is_deleted.is_(False),
            )
        )
        return {
            "id": task.id,
            "course_id": task.course_id,
            "title": task.title,
            "requirement": task.requirement,
            "start_at": task.start_at,
            "end_at": task.end_at,
            "status": task.status,
            "allowed_formats": task.allowed_formats or [],
            "max_file_mb": task.max_file_mb,
            "max_submit_count": task.max_submit_count,
            "ai_assist_enabled": bool(task.ai_assist_enabled),
            "class_scope": task.class_scope,
            "my_work": CreationService._work_brief(db, work) if work else None,
        }

    @staticmethod
    def _owned_work(db: Session, user_id: int, work_id: int) -> CreationWork:
        work = db.get(CreationWork, work_id)
        if work is None or work.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "作品不存在")
        if work.user_id != user_id:
            raise BizError(ErrorCode.FORBIDDEN, "无权操作该作品")
        return work

    @staticmethod
    def _ensure_open(task: CreationTask) -> None:
        if task.end_at and now_cn() > task.end_at:
            raise BizError(ErrorCode.TASK_CLOSED, "任务已截止")

    @staticmethod
    def _check_attachment(
        db: Session, user_id: int, file_id: int, task: CreationTask | None
    ) -> FileMeta:
        if task is None:
            raise BizError(ErrorCode.NOT_FOUND, "创作任务不存在")
        meta = db.get(FileMeta, file_id)
        if meta is None or meta.is_deleted or meta.uploaded_by != user_id:
            raise BizError(ErrorCode.FILE_INVALID, "附件不存在或无权使用")
        ext = (
            meta.original_name.rsplit(".", 1)[-1].lower()
            if "." in meta.original_name
            else ""
        )
        formats = [str(item).lower().lstrip(".") for item in (task.allowed_formats or [])]
        if formats and ext not in formats:
            raise BizError(ErrorCode.FILE_INVALID, "文件格式不符合任务要求")
        if meta.size_bytes > task.max_file_mb * 1024 * 1024:
            raise BizError(ErrorCode.FILE_INVALID, "文件大小超过任务限制")
        return meta

    @staticmethod
    def create_work(
        db: Session, user_id: int, class_name: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        task = CreationService._student_task(
            db, int(payload["task_id"]), class_name
        )
        CreationService._ensure_open(task)
        existing = db.scalar(
            select(CreationWork).where(
                CreationWork.task_id == task.id,
                CreationWork.user_id == user_id,
                CreationWork.is_deleted.is_(False),
            )
        )
        if existing is not None:
            # (task_id, user_id) 唯一键天然幂等，重复新建返回同一聚合根。
            data = CreationService._work_brief(db, existing)
            data["created"] = False
            return data
        title = str(payload.get("title") or task.title).strip()
        if not 1 <= len(title) <= 128:
            raise BizError(ErrorCode.STUDENT_ID_INVALID, "作品标题须为 1—128 个字符")
        work = CreationWork(
            task_id=task.id,
            user_id=user_id,
            title=title,
            submit_count=0,
            status="draft",
        )
        db.add(work)
        db.flush()
        audit(
            db,
            operator_id=user_id,
            operator_role="student",
            action="create_creation_work",
            target_type="creation_work",
            target_id=work.id,
            request_id=str(payload.get("client_token") or "") or None,
        )
        db.commit()
        data = CreationService._work_brief(db, work)
        data["created"] = True
        return data

    @staticmethod
    def update_work(
        db: Session, user_id: int, work_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        work = CreationService._owned_work(db, user_id, work_id)
        task = db.get(CreationTask, work.task_id)
        if task is not None:
            CreationService._ensure_open(task)
        if work.status not in {"draft", "returned"}:
            raise BizError(
                ErrorCode.STUDENT_ID_INVALID, "作品当前状态不可修改"
            )
        if "title" in payload:
            title = str(payload.get("title") or "").strip()
            if not 1 <= len(title) <= 128:
                raise BizError(
                    ErrorCode.STUDENT_ID_INVALID, "作品标题须为 1—128 个字符"
                )
            work.title = title
        if payload.get("client_version") is not None:
            file_ids = payload.get("file_ids")
            for file_id in file_ids or []:
                CreationService._check_attachment(db, user_id, int(file_id), task)
            DraftService.autosave(
                db,
                biz_type="creation_work",
                biz_id=work.id,
                editor_id=user_id,
                editor_role="student",
                content=payload.get("content"),
                file_ids=file_ids,
                client_version=int(payload["client_version"]),
            )
        db.commit()
        return CreationService._work_brief(db, work)

    @staticmethod
    def _find_draft(db: Session, work_id: int, user_id: int) -> DraftSnapshot | None:
        return db.scalar(
            select(DraftSnapshot).where(
                DraftSnapshot.biz_type == "creation_work",
                DraftSnapshot.biz_id == work_id,
                DraftSnapshot.editor_id == user_id,
            )
        )

    @staticmethod
    def student_draft(
        db: Session, user_id: int, work_id: int
    ) -> dict[str, Any]:
        CreationService._owned_work(db, user_id, work_id)
        row = CreationService._find_draft(db, work_id, user_id)
        if row is None:
            raise BizError(ErrorCode.NOT_FOUND, "暂无草稿记录")
        return {
            "draft_id": row.id,
            "client_version": row.client_version,
            "content": row.content,
            "file_ids": row.file_ids or [],
            "text_length": row.text_length,
            "saved_at": row.saved_at,
            "has_local_conflict": False,
        }

    @staticmethod
    def save_draft(
        db: Session, user_id: int, work_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        work = CreationService._owned_work(db, user_id, work_id)
        task = db.get(CreationTask, work.task_id)
        if task is not None:
            CreationService._ensure_open(task)
        file_ids = payload.get("file_ids")
        for file_id in file_ids or []:
            CreationService._check_attachment(db, user_id, int(file_id), task)
        return DraftService.autosave(
            db,
            biz_type="creation_work",
            biz_id=work.id,
            editor_id=user_id,
            editor_role="student",
            content=payload.get("content"),
            file_ids=file_ids,
            client_version=int(payload["client_version"]),
        )

    @staticmethod
    def _content_hash(
        title: str, content: str, file_id: int | None, ai_declared: bool
    ) -> str:
        raw = f"{title}\n{content}\n{file_id or ''}\n{int(ai_declared)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def submit_work(
        db: Session, user_id: int, work_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        work = CreationService._owned_work(db, user_id, work_id)
        task = db.get(CreationTask, work.task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "创作任务不存在")
        CreationService._ensure_open(task)
        title = str(payload.get("title") or "").strip()
        if not 1 <= len(title) <= 128:
            raise BizError(ErrorCode.STUDENT_ID_INVALID, "作品标题须为 1—128 个字符")
        content = str(payload.get("content") or "").strip()
        if len(content) > 2000:
            raise BizError(ErrorCode.TEXT_TOO_LONG, "正文最多 2000 字")
        if payload.get("ai_declared") is None:
            raise BizError(
                ErrorCode.STUDENT_ID_INVALID, "ai_declared 必须显式提交 true 或 false"
            )
        ai_declared = bool(payload.get("ai_declared"))
        file_id = payload.get("file_id")
        if file_id is not None:
            CreationService._check_attachment(db, user_id, int(file_id), task)
            file_id = int(file_id)
        if payload.get("client_version") is None:
            raise BizError(ErrorCode.STUDENT_ID_INVALID, "client_version 为必填项")
        client_version = int(payload["client_version"])
        draft = CreationService._find_draft(db, work.id, user_id)
        if draft is not None and client_version < draft.client_version:
            raise BizError(ErrorCode.DRAFT_CONFLICT, "草稿版本冲突，请刷新后重试")
        latest = db.scalar(
            select(CreationWorkVersion)
            .where(CreationWorkVersion.work_id == work.id)
            .order_by(CreationWorkVersion.version_no.desc())
        )
        content_hash = CreationService._content_hash(
            title, content, file_id, ai_declared
        )
        if latest is not None and latest.content_hash == content_hash:
            # 同一内容重复提交返回既有版本，不新增版本也不增加次数。
            return {
                "work_id": work.id,
                "version_no": latest.version_no,
                "version_id": latest.id,
                "submitted_at": latest.submitted_at,
                "status": work.status,
                "submit_count": work.submit_count,
            }
        if work.submit_count >= task.max_submit_count:
            raise BizError(ErrorCode.SUBMIT_LIMIT, "已达到最大提交次数")
        version_no = (latest.version_no if latest else 0) + 1
        version = CreationWorkVersion(
            work_id=work.id,
            version_no=version_no,
            title=title,
            content=content,
            file_id=file_id,
            ai_declared=ai_declared,
            content_hash=content_hash,
            submitted_at=now_cn(),
        )
        db.add(version)
        db.flush()
        work.current_version_id = version.id
        work.submit_count += 1
        work.title = title
        work.status = "submitted"
        audit(
            db,
            operator_id=user_id,
            operator_role="student",
            action="submit_creation_work",
            target_type="creation_work",
            target_id=work.id,
            detail={"version_no": version_no},
            request_id=str(payload.get("client_token") or "") or None,
        )
        db.commit()
        return {
            "work_id": work.id,
            "version_no": version_no,
            "version_id": version.id,
            "submitted_at": version.submitted_at,
            "status": work.status,
            "submit_count": work.submit_count,
        }

    @staticmethod
    def student_versions(
        db: Session, user_id: int, work_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        CreationService._owned_work(db, user_id, work_id)
        return CreationService.versions(db, work_id, page, page_size)

    @staticmethod
    def student_my_works(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [
            CreationWork.user_id == user_id,
            CreationWork.is_deleted.is_(False),
        ]
        total = db.scalar(select(func.count(CreationWork.id)).where(*conditions)) or 0
        rows = db.execute(
            select(CreationWork, CreationTask)
            .join(CreationTask, CreationTask.id == CreationWork.task_id)
            .where(*conditions)
            .order_by(CreationWork.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        items = []
        for work, task in rows:
            data = CreationService._work_brief(db, work)
            data["task_id"] = task.id
            data["task_title"] = task.title
            items.append(data)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    @staticmethod
    def ai_assist(
        db: Session, user_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        work = CreationService._owned_work(db, user_id, int(payload["work_id"]))
        task = db.get(CreationTask, work.task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "创作任务不存在")
        if not task.ai_assist_enabled:
            raise BizError(ErrorCode.FORBIDDEN, "该任务未开启 AI 辅助")
        assist_type = str(payload.get("assist_type") or "")
        prompts = {
            "topic": "请围绕任务要求，给出三个可选的选题角度，并说明各自的可行性。",
            "structure": "请给出作品的结构建议（开头、主体、结尾各写什么），不要代写正文。",
            "polish": "请指出草稿在表达、逻辑和媒介适配上的三处可改进点，不要重写全文。",
            "ethics": "请检查草稿可能存在的传播伦理风险，并给出修改方向。",
        }
        if assist_type not in prompts:
            raise BizError(
                ErrorCode.STUDENT_ID_INVALID,
                "assist_type 必须为 topic / structure / polish / ethics",
            )
        config = AIConfigService.active_config(db)
        if config is None:
            raise BizError(ErrorCode.AI_UNAVAILABLE, "AI 服务尚未配置或状态异常")
        version = (
            db.get(CreationWorkVersion, work.current_version_id)
            if work.current_version_id
            else None
        )
        draft = CreationService._find_draft(db, work.id, user_id)
        body = (version.content if version else None) or (
            draft.content if draft else ""
        ) or ""
        prompt = (
            f"任务要求：{task.requirement}\n"
            f"当前作品标题：{work.title}\n"
            f"当前正文（可为空）：{body[:1500]}\n\n{prompts[assist_type]}"
        )
        try:
            result = AIGateway.chat(
                messages=[{"role": "user", "content": prompt}],
                skill=(
                    "你是小新平台的新媒体创作辅助助手。只给学生提供可执行的建议，"
                    "不得代写完整作品，不得输出身份信息或评分结论。"
                ),
                config=config,
                timeout=30,
            )
        except AIGatewayError as exc:
            raise BizError(exc.code, exc.message) from exc
        request_id = str(payload.get("client_token") or uuid4())
        db.add(
            CreationAIAssistLog(
                work_id=work.id,
                work_version_id=work.current_version_id,
                user_id=user_id,
                assist_type=assist_type,
                request_id=request_id,
            )
        )
        db.commit()
        return {
            "suggestion": result["content"],
            "assist_type": assist_type,
            "remaining_count": None,
        }
