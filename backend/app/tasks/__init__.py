"""Celery 异步任务定义"""

from app.tasks.celery_app import app as celery_app

__all__ = ["celery_app"]
