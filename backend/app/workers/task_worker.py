"""独立进程领取 async_task，与 Web 的单个 Uvicorn worker 完全分离。

每个任务处理期间由独立线程续约租约；Worker 崩溃后租约过期，任务可被重新领取。
任务 handler 不做 HTTP 响应，也不在进程内保存待办队列。
"""

from __future__ import annotations

import argparse
import signal
import threading
import time
from datetime import timedelta

from sqlalchemy import delete, select, update

from app.core.config import get_settings
from app.database.base import now_cn
from app.database.session import SessionLocal
from app.models.async_task import AsyncTask
from app.models.draft_snapshot import DraftSnapshot
from app.services.creation_service import CreationService
from app.services.portrait_service import PortraitService
from app.services.review_service import ReviewService
from app.services.task_service import TaskService


STOP_EVENT = threading.Event()


def _heartbeat_loop(task_id: int, worker_id: str) -> None:
    interval = max(1, get_settings().worker_heartbeat_seconds)
    while not STOP_EVENT.wait(interval):
        db = SessionLocal()
        try:
            TaskService.heartbeat(db, task_id, worker_id)
        finally:
            db.close()


def run_task(task: AsyncTask) -> None:
    """任务分发只按持久化 task_type 路由，Web/Worker 重启后状态仍可恢复。"""
    db = SessionLocal()
    try:
        if task.task_type == "portrait_analyze":
            PortraitService.analyze(
                db,
                int(task.payload["user_id"]),
                task.payload.get("conversation_ids"),
                change_note="对话阈值或教师手动触发",
            )
        elif task.task_type == "purge_conversation":
            PortraitService.purge_conversation_data(
                db,
                int(task.payload["user_id"]),
                str(task.payload.get("scope", "conversation")),
                task.payload.get("conversation_ids"),
                str(task.payload.get("purge_request_id", task.idem_key)),
                task.payload.get("reason"),
            )
        elif task.task_type == "review_assign":
            ReviewService.generate_assignments(
                db, int(task.payload["review_task_id"])
            )
        elif task.task_type == "deadline_scan":
            # 截止状态可由查询时实时判断；扫描任务保留用于未来缓存/通知扩展。
            db.commit()
        elif task.task_type == "draft_cleanup":
            cutoff = now_cn() - timedelta(days=30)
            db.execute(delete(DraftSnapshot).where(DraftSnapshot.saved_at < cutoff))
            db.commit()
        else:
            raise ValueError(f"unknown task type: {task.task_type}")
    finally:
        db.close()


def run_once(worker_id: str, batch: int = 10) -> int:
    db = SessionLocal()
    try:
        tasks = TaskService.claim(db, worker_id, batch)
    finally:
        db.close()
    for task in tasks:
        STOP_EVENT.clear()
        heartbeat = threading.Thread(
            target=_heartbeat_loop, args=(task.id, worker_id), daemon=True
        )
        heartbeat.start()
        db = SessionLocal()
        try:
            run_task(task)
            TaskService.finish(db, task.id, worker_id)
        except Exception as exc:
            TaskService.fail(db, task.id, worker_id, str(exc))
        finally:
            db.close()
            STOP_EVENT.set()
            heartbeat.join(timeout=2)
    return len(tasks)


def loop(worker_id: str) -> None:
    poll = max(0.2, get_settings().worker_poll_interval)
    while not STOP_EVENT.is_set():
        count = run_once(worker_id, batch=10)
        if count == 0:
            time.sleep(poll)


def _handle_stop(_signum: int, _frame: object) -> None:
    STOP_EVENT.set()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-id", default="worker-1")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)
    if args.once:
        run_once(args.worker_id)
    else:
        loop(args.worker_id)


if __name__ == "__main__":
    main()
