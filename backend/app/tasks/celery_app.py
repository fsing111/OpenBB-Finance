"""
Celery 应用配置
--------------
Broker: Redis
序列化: JSON
"""

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "financial_platform",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.cleaning_tasks"],  # 第3周追加: "app.tasks.analysis_tasks"
)

# 兼容别名：某些容器运行环境下会通过 `from app.tasks.celery_app import app` 加载
app = celery_app

# Celery 配置
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,  # 任务完成后才确认（防止 Worker 崩溃丢任务）
    worker_prefetch_multiplier=1,  # 每个 Worker 一次只取一个任务（适合长任务）
    result_expires=3600,  # 结果保留 1 小时
)

# 按队列路由
celery_app.conf.task_routes = {
    "app.tasks.cleaning_tasks.*": {"queue": "cleaning"},
    # 第3周追加:
    # "app.tasks.analysis_tasks.*": {"queue": "analysis"},
}
