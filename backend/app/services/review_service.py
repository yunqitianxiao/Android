"""互评管理的最小服务，重点保留 V3.1 的稳定统计与独立申诉模型。"""

from __future__ import annotations

import random
from collections import defaultdict
from itertools import groupby
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.database.base import now_cn
from app.models.creation_work import CreationWork
from app.models.creation_work_version import CreationWorkVersion
from app.models.file_meta import FileMeta
from app.models.peer_review_appeal import PeerReviewAppeal
from app.models.peer_review_assignment import PeerReviewAssignment
from app.models.peer_review_score import PeerReviewScore
from app.models.peer_review_task import PeerReviewTask
from app.models.user import User
from app.services.auth_service import audit
from app.services.course_service import _parse_datetime
from app.services.task_service import TaskService


class ReviewService:
    @staticmethod
    def admin_list(
        db: Session, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [PeerReviewTask.is_deleted.is_(False)]
        total = db.scalar(select(func.count(PeerReviewTask.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(PeerReviewTask)
            .where(*conditions)
            .order_by(PeerReviewTask.id.desc())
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
                    "creation_task_id": row.creation_task_id,
                    "title": row.title,
                    "anonymous": bool(row.anonymous),
                    "assign_mode": row.assign_mode,
                    "review_count": row.reviews_per_student,
                    "comment_min_length": row.comment_min_length,
                    "dimensions": row.dimensions or [],
                    "score_range": [1, 5],
                    "deadline": row.end_at.isoformat() if row.end_at else "",
                    "published": bool(row.published),
                    "status": row.status,
                }
                for row in rows
            ],
        }

    @staticmethod
    def admin_create(
        db: Session, teacher_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        row = PeerReviewTask(
            creation_task_id=int(payload["creation_task_id"]),
            title=str(payload["title"]),
            anonymous=bool(payload.get("anonymous", True)),
            assign_mode=str(payload.get("assign_mode", "class")),
            reviews_per_student=int(payload.get("reviews_per_student", 3)),
            min_reviews_per_work=int(payload.get("min_reviews_per_work", 1)),
            dimensions=payload["dimensions"],
            comment_min_length=int(payload.get("comment_min_length", 15)),
            start_at=_parse_datetime(payload.get("start_at")),
            end_at=_parse_datetime(payload.get("end_at")),
            status="draft",
        )
        db.add(row)
        db.flush()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="create_review_task",
            target_type="peer_review_task",
            target_id=row.id,
        )
        db.commit()
        return {"review_task_id": row.id}

    @staticmethod
    def generate_assignments(db: Session, review_task_id: int) -> int:
        task = db.get(PeerReviewTask, review_task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "互评任务不存在")
        works = list(
            db.scalars(
                select(CreationWork).where(
                    CreationWork.task_id == task.creation_task_id,
                    CreationWork.status == "submitted",
                    CreationWork.is_deleted.is_(False),
                    CreationWork.current_version_id.is_not(None),
                )
            ).all()
        )
        if len(works) < 2:
            raise BizError(ErrorCode.REVIEW_WORKS_INSUFFICIENT, "可互评作品数量不足")
        existing = db.scalar(
            select(func.count(PeerReviewAssignment.id)).where(
                PeerReviewAssignment.review_task_id == review_task_id
            )
        )
        if existing:
            return int(existing)
        assigned_count: dict[int, int] = defaultdict(int)
        deadline = task.end_at
        created = 0
        for work in works:
            candidates = [item for item in works if item.user_id != work.user_id]
            random.shuffle(candidates)
            candidates.sort(key=lambda item: assigned_count[item.id])
            for target in candidates[: task.reviews_per_student]:
                db.add(
                    PeerReviewAssignment(
                        review_task_id=review_task_id,
                        reviewer_id=work.user_id,
                        work_id=target.id,
                        work_version_id=target.current_version_id,
                        deadline=deadline,
                    )
                )
                assigned_count[target.id] += 1
                created += 1
        db.commit()
        return created

    @staticmethod
    def publish(
        db: Session, teacher_id: int, review_task_id: int, client_token: str
    ) -> dict[str, Any]:
        task = db.get(PeerReviewTask, review_task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "互评任务不存在")
        task.published = True
        task.status = "published"
        queued = TaskService.enqueue(
            db,
            "review_assign",
            {"review_task_id": review_task_id},
            idem_key=f"review_assign:{review_task_id}",
            commit=False,
        )
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="publish_review_task",
            target_type="peer_review_task",
            target_id=review_task_id,
            request_id=f"review_publish:{teacher_id}:{client_token}",
        )
        db.commit()
        return {"review_task_id": review_task_id, "task_id": queued.id, "published": True}

    @staticmethod
    def statistics(db: Session, review_task_id: int) -> dict[str, Any]:
        task = db.get(PeerReviewTask, review_task_id)
        if task is None:
            raise BizError(ErrorCode.NOT_FOUND, "互评任务不存在")
        scores = list(
            db.scalars(
                select(PeerReviewScore)
                .where(PeerReviewScore.review_task_id == review_task_id)
                .order_by(PeerReviewScore.work_id, PeerReviewScore.id)
            ).all()
        )
        weights = {
            str(item["key"]): float(item.get("weight", 0))
            for item in (task.dimensions or [])
        }
        assignment_total = db.scalar(
            select(func.count(PeerReviewAssignment.id)).where(
                PeerReviewAssignment.review_task_id == review_task_id,
                PeerReviewAssignment.is_deleted.is_(False),
            )
        ) or 0
        completed = db.scalar(
            select(func.count(PeerReviewAssignment.id)).where(
                PeerReviewAssignment.review_task_id == review_task_id,
                PeerReviewAssignment.is_deleted.is_(False),
                PeerReviewAssignment.status == "completed",
            )
        ) or 0
        items = []
        for work_id, group_iter in groupby(scores, key=lambda row: row.work_id):
            group = list(group_iter)
            dimension_avg = {}
            for key in weights:
                values = [float(row.scores.get(key, 0)) for row in group]
                dimension_avg[key] = round(sum(values) / len(values), 2) if values else None
            weighted_values = [
                dimension_avg[key] * weights[key]
                for key in dimension_avg
                if dimension_avg[key] is not None
            ]
            items.append(
                {
                    "work_id": work_id,
                    "dimension_avg": dimension_avg,
                    "weighted_avg": round(sum(weighted_values), 2)
                    if weighted_values
                    else None,
                    "review_count": len(group),
                }
            )
        dimension_avg: dict[str, float | None] = {}
        for key in weights:
            values = [
                float(row.scores.get(key, 0))
                for row in scores
                if key in (row.scores or {})
            ]
            dimension_avg[key] = round(sum(values) / len(values), 2) if values else None
        weighted_values = [
            float(row.weighted_avg) for row in scores if row.weighted_avg is not None
        ]
        rejected = db.scalar(
            select(func.count(PeerReviewAppeal.id)).where(
                PeerReviewAppeal.review_task_id == review_task_id
            )
        ) or 0
        return {
            "review_task_id": review_task_id,
            "assignment_total": int(assignment_total),
            "completed": int(completed),
            "pending": int(assignment_total - completed),
            "completion_rate": (
                round(completed / assignment_total, 4) if assignment_total else None
            ),
            "dimension_avg": dimension_avg,
            "weighted_avg": (
                round(sum(weighted_values) / len(weighted_values), 2)
                if weighted_values
                else None
            ),
            "rejected": int(rejected),
            "items": items,
        }

    @staticmethod
    def admin_scores(
        db: Session, review_task_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        task = db.get(PeerReviewTask, review_task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "互评任务不存在")
        total = db.scalar(
            select(func.count(PeerReviewScore.id)).where(
                PeerReviewScore.review_task_id == review_task_id
            )
        ) or 0
        rows = db.scalars(
            select(PeerReviewScore)
            .where(PeerReviewScore.review_task_id == review_task_id)
            .order_by(PeerReviewScore.work_id, PeerReviewScore.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        items = []
        for row in rows:
            work = db.get(CreationWork, row.work_id)
            author = db.get(User, work.user_id) if work is not None else None
            reviewer = (
                db.get(User, row.reviewer_id) if row.reviewer_id else None
            )
            items.append(
                {
                    "id": row.id,
                    "work_id": row.work_id,
                    "work_title": work.title if work is not None else "",
                    # 匿名任务不返回评阅人与作者身份。
                    "author_name": (
                        None if task.anonymous else (author.name if author else None)
                    ),
                    "reviewer_name": reviewer.name if reviewer else None,
                    "scores": row.scores or {},
                    "comment": row.comment,
                    "weighted_avg": (
                        float(row.weighted_avg)
                        if row.weighted_avg is not None
                        else None
                    ),
                    "status": "completed",
                    "created_at": (
                        row.created_at.isoformat() if row.created_at else None
                    ),
                }
            )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    @staticmethod
    def admin_appeals_by_task(
        db: Session, review_task_id: int
    ) -> list[dict[str, Any]]:
        task = db.get(PeerReviewTask, review_task_id)
        if task is None or task.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "互评任务不存在")
        rows = db.scalars(
            select(PeerReviewAppeal)
            .where(PeerReviewAppeal.review_task_id == review_task_id)
            .order_by(PeerReviewAppeal.created_at.desc())
        ).all()
        items = []
        for row in rows:
            work = db.get(CreationWork, row.work_id)
            student = db.get(User, row.appellant_id)
            items.append(
                {
                    "id": row.id,
                    "score_id": row.score_id,
                    "work_title": work.title if work is not None else "",
                    "student_name": student.name if student else "",
                    "reason": row.appeal_reason,
                    "status": (
                        "pending" if row.status == "pending" else "resolved"
                    ),
                    "created_at": (
                        row.created_at.isoformat() if row.created_at else None
                    ),
                    "resolved_comment": row.handle_comment,
                }
            )
        return items

    @staticmethod
    def handle_appeal(
        db: Session,
        teacher_id: int,
        appeal_id: int,
        status: str,
        handle_comment: str,
    ) -> dict[str, Any]:
        row = db.get(PeerReviewAppeal, appeal_id)
        if row is None:
            raise BizError(ErrorCode.NOT_FOUND, "申诉不存在")
        row.status = status
        row.handle_comment = handle_comment
        row.handled_by = teacher_id
        row.handled_at = now_cn()
        score = db.get(PeerReviewScore, row.score_id)
        if score is not None:
            score.appeal_status = status
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="handle_review_appeal",
            target_type="peer_review_appeal",
            target_id=row.id,
            detail={"status": status},
        )
        db.commit()
        return {
            "id": row.id,
            "score_id": row.score_id,
            "status": row.status,
            "handle_comment": row.handle_comment,
            "handled_by": row.handled_by,
            "handled_at": row.handled_at,
        }

    @staticmethod
    def list_appeals(
        db: Session, page: int, page_size: int, status: str | None
    ) -> dict[str, Any]:
        conditions = []
        if status:
            conditions.append(PeerReviewAppeal.status == status)
        total = db.scalar(select(func.count(PeerReviewAppeal.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(PeerReviewAppeal)
            .where(*conditions)
            .order_by(PeerReviewAppeal.created_at.desc())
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
                    "score_id": row.score_id,
                    "appellant_id": row.appellant_id,
                    "appeal_reason": row.appeal_reason,
                    "status": row.status,
                    "handle_comment": row.handle_comment,
                    "handled_at": row.handled_at,
                    "created_at": row.created_at,
                }
                for row in rows
            ],
        }

    # ---- 学生端：互评任务、评分与申诉 ----

    @staticmethod
    def _student_assignment(
        db: Session, user_id: int, assignment_id: int
    ) -> PeerReviewAssignment:
        row = db.get(PeerReviewAssignment, assignment_id)
        if row is None or row.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "互评分配不存在")
        if row.reviewer_id != user_id:
            raise BizError(ErrorCode.FORBIDDEN, "无权查看该分配")
        return row

    @staticmethod
    def _published_task(db: Session, review_task_id: int) -> PeerReviewTask:
        task = db.get(PeerReviewTask, review_task_id)
        if task is None or task.is_deleted or not task.published:
            raise BizError(ErrorCode.NOT_FOUND, "互评任务不存在或未发布")
        return task

    @staticmethod
    def student_tasks(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        assignments = db.scalars(
            select(PeerReviewAssignment)
            .where(
                PeerReviewAssignment.reviewer_id == user_id,
                PeerReviewAssignment.is_deleted.is_(False),
            )
            .order_by(PeerReviewAssignment.review_task_id)
        ).all()
        grouped: dict[int, dict[str, int]] = {}
        for row in assignments:
            bucket = grouped.setdefault(
                row.review_task_id, {"required": 0, "completed": 0}
            )
            bucket["required"] += 1
            if row.status == "completed":
                bucket["completed"] += 1
        task_ids = list(grouped)
        tasks = db.scalars(
            select(PeerReviewTask).where(
                PeerReviewTask.id.in_(task_ids or [0]),
                PeerReviewTask.is_deleted.is_(False),
                PeerReviewTask.published.is_(True),
            )
        ).all()
        visible = sorted(tasks, key=lambda item: item.id, reverse=True)
        page_rows = visible[(page - 1) * page_size : page * page_size]
        items = [
            {
                "review_task_id": task.id,
                "title": task.title,
                "creation_task_id": task.creation_task_id,
                "start_at": task.start_at,
                "end_at": task.end_at,
                "deadline": task.end_at,
                "required": grouped[task.id]["required"],
                "completed": grouped[task.id]["completed"],
                "comment_min_length": task.comment_min_length,
                "dimensions": task.dimensions or [],
            }
            for task in page_rows
        ]
        return {
            "total": len(visible),
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    @staticmethod
    def student_assignments(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [
            PeerReviewAssignment.reviewer_id == user_id,
            PeerReviewAssignment.is_deleted.is_(False),
        ]
        total = db.scalar(
            select(func.count(PeerReviewAssignment.id)).where(*conditions)
        ) or 0
        rows = db.execute(
            select(PeerReviewAssignment, CreationWork, PeerReviewTask)
            .join(CreationWork, CreationWork.id == PeerReviewAssignment.work_id)
            .join(
                PeerReviewTask,
                PeerReviewTask.id == PeerReviewAssignment.review_task_id,
            )
            .where(
                *conditions,
                PeerReviewTask.is_deleted.is_(False),
                PeerReviewTask.published.is_(True),
            )
            .order_by(PeerReviewAssignment.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        items = []
        for assignment, work, task in rows:
            version_no = db.scalar(
                select(CreationWorkVersion.version_no).where(
                    CreationWorkVersion.id == assignment.work_version_id
                )
            )
            items.append(
                {
                    "id": assignment.id,
                    "assignment_id": assignment.id,
                    "review_task_id": task.id,
                    "review_task_title": task.title,
                    "work_id": work.id,
                    "work_title": work.title,
                    "work_version_no": version_no,
                    "deadline": assignment.deadline or task.end_at,
                    "status": assignment.status,
                    "done": assignment.status == "completed",
                }
            )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    @staticmethod
    def student_assignment(
        db: Session, user_id: int, assignment_id: int
    ) -> dict[str, Any]:
        assignment = ReviewService._student_assignment(db, user_id, assignment_id)
        task = ReviewService._published_task(db, assignment.review_task_id)
        work = db.get(CreationWork, assignment.work_id)
        version = db.get(CreationWorkVersion, assignment.work_version_id)
        file_info = None
        if version is not None and version.file_id:
            meta = db.get(FileMeta, version.file_id)
            if meta is not None and not meta.is_deleted:
                file_info = {
                    "file_id": meta.id,
                    "file_name": meta.original_name,
                    "size_bytes": meta.size_bytes,
                }
        score = db.scalar(
            select(PeerReviewScore).where(
                PeerReviewScore.assignment_id == assignment.id
            )
        )
        return {
            "assignment_id": assignment.id,
            "review_task_id": task.id,
            "review_task_title": task.title,
            "work_id": assignment.work_id,
            "work_title": work.title if work else None,
            "work_version_no": version.version_no if version else None,
            "content": version.content if version else None,
            "file": file_info,
            "deadline": assignment.deadline or task.end_at,
            "status": assignment.status,
            "anonymous": bool(task.anonymous),
            "dimensions": task.dimensions or [],
            "comment_min_length": task.comment_min_length,
            "my_score": (
                {
                    "score_id": score.id,
                    "scores": score.scores,
                    "comment": score.comment,
                    "weighted_avg": score.weighted_avg,
                }
                if score
                else None
            ),
        }

    @staticmethod
    def submit_score(
        db: Session, user_id: int, assignment_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        from uuid import UUID

        assignment = ReviewService._student_assignment(db, user_id, assignment_id)
        task = ReviewService._published_task(db, assignment.review_task_id)
        if task.end_at and now_cn() > task.end_at:
            raise BizError(ErrorCode.REVIEW_CLOSED, "互评已截止")
        if assignment.status == "completed":
            raise BizError(ErrorCode.REVIEW_DUPLICATE, "请勿重复提交评分")
        try:
            UUID(str(payload.get("client_token") or ""))
        except ValueError as exc:
            raise BizError(
                ErrorCode.STUDENT_ID_INVALID, "client_token 必须为 UUID"
            ) from exc
        weights = {
            str(item["key"]): float(item.get("weight", 0))
            for item in (task.dimensions or [])
        }
        scores = payload.get("scores")
        if not isinstance(scores, dict) or set(scores) != set(weights):
            raise BizError(ErrorCode.REVIEW_SCORE_INVALID, "请完成所有维度评分")
        for key, value in scores.items():
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
                raise BizError(ErrorCode.REVIEW_SCORE_INVALID, "各维度分值须为 1—5 的整数")
        comment = str(payload.get("comment") or "").strip()
        if len(comment) < task.comment_min_length:
            raise BizError(
                ErrorCode.REVIEW_COMMENT_SHORT,
                f"评语至少需要 {task.comment_min_length} 个字",
            )
        if len(comment) > 1000:
            raise BizError(ErrorCode.REVIEW_COMMENT_SHORT, "评语最多 1000 个字")
        weighted_avg = round(
            sum(float(value) * weights.get(key, 0) for key, value in scores.items()), 2
        )
        # 匿名模式下评分表不写 reviewer_id，评阅人身份只留在分配表。
        score = PeerReviewScore(
            assignment_id=assignment.id,
            review_task_id=task.id,
            work_id=assignment.work_id,
            reviewer_id=None if task.anonymous else user_id,
            scores=scores,
            comment=comment,
            weighted_avg=weighted_avg,
            appeal_status="none",
        )
        db.add(score)
        assignment.status = "completed"
        db.flush()
        audit(
            db,
            operator_id=user_id,
            operator_role="student",
            action="submit_review_score",
            target_type="peer_review_score",
            target_id=score.id,
            request_id=str(payload.get("client_token")),
        )
        db.commit()
        return {
            "score_id": score.id,
            "weighted_avg": score.weighted_avg,
            "status": assignment.status,
        }

    @staticmethod
    def student_results(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        works = db.scalars(
            select(CreationWork).where(
                CreationWork.user_id == user_id,
                CreationWork.is_deleted.is_(False),
            )
        ).all()
        work_ids = [work.id for work in works]
        if not work_ids:
            return {"total": 0, "page": page, "page_size": page_size, "items": []}
        rows = db.execute(
            select(PeerReviewScore, PeerReviewTask)
            .join(PeerReviewTask, PeerReviewTask.id == PeerReviewScore.review_task_id)
            .where(
                PeerReviewScore.work_id.in_(work_ids),
                PeerReviewTask.published.is_(True),
                PeerReviewTask.is_deleted.is_(False),
            )
            .order_by(PeerReviewScore.work_id, PeerReviewScore.review_task_id, PeerReviewScore.id)
        ).all()
        grouped: dict[tuple[int, int], dict[str, Any]] = {}
        work_titles = {work.id: work.title for work in works}
        for score, task in rows:
            key = (score.review_task_id, score.work_id)
            bucket = grouped.setdefault(
                key,
                {
                    "review_task_id": task.id,
                    "review_task_title": task.title,
                    "work_id": score.work_id,
                    "work_title": work_titles.get(score.work_id),
                    "scores": [],
                    "comments": [],
                },
            )
            bucket["scores"].append(score)
            bucket["comments"].append(
                {
                    "score_id": score.id,
                    "scores": score.scores,
                    "comment": score.comment,
                    "created_at": score.created_at,
                }
            )
        items = []
        for bucket in grouped.values():
            task = db.get(PeerReviewTask, bucket["review_task_id"])
            weights = {
                str(item["key"]): float(item.get("weight", 0))
                for item in ((task.dimensions if task else []) or [])
            }
            dimension_avg = {}
            for key in weights:
                values = [
                    float(score.scores.get(key, 0))
                    for score in bucket["scores"]
                    if score.scores.get(key) is not None
                ]
                dimension_avg[key] = (
                    round(sum(values) / len(values), 2) if values else None
                )
            weighted = [
                dimension_avg[key] * weights[key]
                for key in dimension_avg
                if dimension_avg[key] is not None
            ]
            items.append(
                {
                    "review_task_id": bucket["review_task_id"],
                    "review_task_title": bucket["review_task_title"],
                    "work_id": bucket["work_id"],
                    "work_title": bucket["work_title"],
                    "dimension_avg": dimension_avg,
                    "weighted_avg": round(sum(weighted), 2) if weighted else None,
                    "review_count": len(bucket["scores"]),
                    "comments": bucket["comments"],
                }
            )
        total = len(items)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items[(page - 1) * page_size : page * page_size],
        }

    @staticmethod
    def create_appeal(
        db: Session, user_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        score = db.get(PeerReviewScore, int(payload["score_id"]))
        if score is None:
            raise BizError(ErrorCode.NOT_FOUND, "评分不存在")
        work = db.get(CreationWork, score.work_id)
        if work is None or work.user_id != user_id:
            raise BizError(ErrorCode.FORBIDDEN, "只能对本人被评作品发起申诉")
        task = db.get(PeerReviewTask, score.review_task_id)
        if task is None or task.is_deleted or not task.published:
            raise BizError(ErrorCode.FORBIDDEN, "互评结果尚未发布")
        reason = str(payload.get("appeal_reason") or "").strip()
        if not 1 <= len(reason) <= 512:
            raise BizError(ErrorCode.APPEAL_REASON_INVALID, "申诉理由须为 1—512 个字符")
        existing = db.scalar(
            select(PeerReviewAppeal).where(
                PeerReviewAppeal.score_id == score.id,
                PeerReviewAppeal.appellant_id == user_id,
            )
        )
        if existing is not None:
            raise BizError(
                ErrorCode.APPEAL_DUPLICATE,
                "该评分已提交过申诉",
                data=ReviewService._appeal_item(existing),
            )
        row = PeerReviewAppeal(
            score_id=score.id,
            review_task_id=score.review_task_id,
            work_id=score.work_id,
            appellant_id=user_id,
            appeal_reason=reason,
            status="pending",
        )
        db.add(row)
        score.appeal_status = "pending"
        db.flush()
        audit(
            db,
            operator_id=user_id,
            operator_role="student",
            action="create_review_appeal",
            target_type="peer_review_appeal",
            target_id=row.id,
        )
        db.commit()
        return {"appeal": ReviewService._appeal_item(row)}

    @staticmethod
    def _appeal_item(row: PeerReviewAppeal) -> dict[str, Any]:
        return {
            "id": row.id,
            "score_id": row.score_id,
            "review_task_id": row.review_task_id,
            "work_id": row.work_id,
            "appeal_reason": row.appeal_reason,
            "status": row.status,
            "handle_comment": row.handle_comment,
            "handled_at": row.handled_at.isoformat() if row.handled_at else None,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }

    @staticmethod
    def my_appeals(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [PeerReviewAppeal.appellant_id == user_id]
        total = db.scalar(
            select(func.count(PeerReviewAppeal.id)).where(*conditions)
        ) or 0
        rows = db.scalars(
            select(PeerReviewAppeal)
            .where(*conditions)
            .order_by(PeerReviewAppeal.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [ReviewService._appeal_item(row) for row in rows],
        }
