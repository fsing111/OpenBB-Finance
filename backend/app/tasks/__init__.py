"""Celery 异步任务定义"""

from app.tasks.celery_app import celery_app

# Celery CLI 会自动寻找名为 `app` 的变量
app = celery_app

__all__ = ["celery_app", "app"]
