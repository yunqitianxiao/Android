"""持久化异步任务服务。

领取与状态更新均使用单条 UPDATE 或带 FOR UPDATE SKIP LOCKED 的子查询，确保任务
不会依赖 Web 进程内存。SQLite 测试库不支持 SKIP LOCKED，因此仅测试分支退化为
普通子查询；生产 MySQL 始终走竞争安全路径。
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BizError, ErrorCode
from app.database.base import now_cn
from app.models.async_task import AsyncTask
from app.services.auth_service import audit


class TaskService:
    BACKOFF_SECONDS = {1: 10, 2: 30, 3: 90}

    @staticmethod
    def enqueue(
        db: Session,
        task_type: str,
        payload: dict[str, Any],
        idem_key: str,
        *,
        commit: bool = True,
    ) -> AsyncTask:
        existing = db.scalar(select(AsyncTask).where(AsyncTask.idem_key == idem_key))
        if existing:
            return existing
        row = AsyncTask(
            task_type=task_type,
            payload=payload,
            idem_key=idem_key,
            status="pending",
            max_retry=get_settings().task_max_retry,
            run_after=now_cn(),
        )
        db.add(row)
        if commit:
            db.commit()
        else:
            db.flush()
        return row

    @staticmethod
    def claim(db: Session, worker_id: str, batch: int = 10) -> list[AsyncTask]:
        now = now_cn()
        lease_until = now + timedelta(seconds=get_settings().worker_lease_seconds)
        claimable = (
            (AsyncTask.status == "pending") & (AsyncTask.run_after <= now)
        ) | (
            (AsyncTask.status == "running")
            & (AsyncTask.lease_until.is_not(None))
            & (AsyncTask.lease_until < now)
        )
        ids_query = (
            select(AsyncTask.id)
            .where(claimable)
            .order_by(AsyncTask.run_after, AsyncTask.id)
            .limit(batch)
        )
        if db.bind is not None and db.bind.dialect.name == "mysql":
            ids_query = ids_query.with_for_update(skip_locked=True)
        ids = list(db.scalars(ids_query).all())
        if not ids:
            return []
        db.execute(
            update(AsyncTask)
            .where(AsyncTask.id.in_(ids), claimable)
            .values(
                status="running",
                worker_id=worker_id,
                lease_until=lease_until,
                retry_count=AsyncTask.retry_count + 1,
            )
        )
        db.commit()
        return list(
            db.scalars(
                select(AsyncTask)
                .where(
                    AsyncTask.id.in_(ids),
                    AsyncTask.worker_id == worker_id,
                    AsyncTask.status == "running",
                )
                .order_by(AsyncTask.id)
            ).all()
        )

    @staticmethod
    def heartbeat(
        db: Session, task_id: int, worker_id: str
    ) -> bool:
        lease = now_cn() + timedelta(seconds=get_settings().worker_lease_seconds)
        result = db.execute(
            update(AsyncTask)
            .where(
                AsyncTask.id == task_id,
                AsyncTask.worker_id == worker_id,
                AsyncTask.status == "running",
            )
            .values(lease_until=lease)
        )
        db.commit()
        return bool(result.rowcount)

    @staticmethod
    def finish(db: Session, task_id: int, worker_id: str) -> bool:
        result = db.execute(
            update(AsyncTask)
            .where(
                AsyncTask.id == task_id,
                AsyncTask.worker_id == worker_id,
                AsyncTask.status == "running",
            )
            .values(status="success", lease_until=None, last_error=None)
        )
        db.commit()
        return bool(result.rowcount)

    @staticmethod
    def fail(
        db: Session, task_id: int, worker_id: str, error: str
    ) -> AsyncTask | None:
        row = db.get(AsyncTask, task_id)
        if row is None or row.worker_id != worker_id or row.status != "running":
            return None
        # 截断并移除换行，防止把数据库或多行堆栈原样展示到后台。
        safe_error = " ".join(error.replace("\n", " ").split())[:512]
        row.last_error = safe_error
        row.lease_until = None
        if row.retry_count >= row.max_retry:
            row.status = "dead"
        else:
            row.status = "pending"
            row.run_after = now_cn() + timedelta(
                seconds=TaskService.BACKOFF_SECONDS.get(row.retry_count, 90)
            )
        db.commit()
        return row

    @staticmethod
    def list_tasks(
        db: Session,
        page: int,
        page_size: int,
        status: str | None,
        task_type: str | None,
    ) -> dict[str, Any]:
        conditions = []
        if status:
            conditions.append(AsyncTask.status == status)
        if task_type:
            conditions.append(AsyncTask.task_type == task_type)
        total = db.scalar(select(func.count(AsyncTask.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(AsyncTask)
            .where(*conditions)
            .order_by(AsyncTask.created_at.desc())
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
                    "task_type": row.task_type,
                    "status": row.status,
                    "retry_count": row.retry_count,
                    "max_retry": row.max_retry,
                    "last_error": row.last_error,
                    "worker_id": row.worker_id,
                    "run_after": row.run_after,
                    "created_at": row.created_at,
                    "updated_at": row.updated_at,
                }
                for row in rows
            ],
        }

    @staticmethod
    def retry_dead(
        db: Session, teacher_id: int, task_id: int, client_token: str
    ) -> dict[str, Any]:
        row = db.get(AsyncTask, task_id)
        if row is None:
            raise BizError(ErrorCode.NOT_FOUND, "任务不存在")
        if row.status != "dead":
            raise BizError(
                ErrorCode.TASK_NOT_DEAD,
                "任务非 dead 状态不可重试",
                {"task_id": row.id, "status": row.status},
            )
        row.status = "pending"
        row.retry_count = 0
        row.last_error = None
        row.run_after = now_cn()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="retry_async_task",
            target_type="async_task",
            target_id=row.id,
            request_id=f"task_retry:{teacher_id}:{client_token}",
        )
        db.commit()
        return {"task_id": row.id, "status": "pending"}
