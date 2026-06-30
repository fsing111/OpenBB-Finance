"""
清洗异步任务
-----------
将 CPU 密集型清洗操作从 API 线程分离到 Celery Worker。
"""

import uuid
from pathlib import Path

from app.services.cleaning_service import run_cleaning_pipeline
from app.tasks.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def run_cleaning_task(
    self,
    file_path: str,
    config: dict | None = None,
    task_id: str | None = None,
):
    """
    异步执行清洗流水线。

    Parameters
    ----------
    file_path : 上传文件的临时路径
    config : 清洗配置
    task_id : 前端传入的任务 ID

    Returns
    -------
    dict : 清洗报告摘要（完整报告存入 PostgreSQL）
    """
    task_id = task_id or str(uuid.uuid4())

    # 进度回调：更新 Celery task state（前端通过 WebSocket 或轮询获取）
    def on_progress(step: int, total: int, step_name: str):
        self.update_state(
            state="PROGRESS",
            meta={
                "task_id": task_id,
                "step": step,
                "total_steps": total,
                "step_name": step_name,
                "percent": round((step + 1) / total * 100, 1),
            },
        )

    try:
        _, report = run_cleaning_pipeline(
            file_path=file_path,
            config=config,
            progress_callback=on_progress,
        )

        # 清理临时文件
        try:
            Path(file_path).unlink(missing_ok=True)
        except Exception:
            pass

        return {
            "task_id": task_id,
            "status": "completed",
            "report": report,
        }

    except Exception as exc:
        # 指数退避重试
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
