"""
数据清洗 API
-----------
POST /api/v1/cleaning/upload       — 上传文件并启动清洗任务
GET  /api/v1/cleaning/status/{id}  — 查询清洗任务进度
GET  /api/v1/cleaning/result/{id}  — 获取清洗完成报告
GET  /api/v1/cleaning/download/{id}— 下载清洗后的 CSV 文件
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.cleaning_task import CleaningResult, CleaningTask
from app.models.database import get_db
from app.models.user import User
from app.schemas.cleaning import CleaningConfig, CleaningResponse
from app.services.auth_service import get_current_user
from app.services.redis_pubsub import get_task_result, get_task_status

router = APIRouter(prefix="/cleaning")
settings = get_settings()

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500 MB


@router.post("/upload")
async def upload_and_clean(
    file: UploadFile = File(...),
    config: str = Form(default="{}"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    上传 CSV/Excel 文件并启动异步清洗任务。

    - 支持 .csv / .xlsx / .xls 格式
    - 文件最大 500MB
    - 清洗配置 config 以 JSON 字符串传递（multipart/form-data）
    """
    # ── 1. 校验文件类型 ──────────────────────────────────────────────────────
    filename = file.filename or "upload.csv"
    file_ext = ("." + filename.rsplit(".", 1)[-1].lower()
                if "." in filename else "")
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式 '{file_ext}'，仅支持 {ALLOWED_EXTENSIONS}",
        )

    # ── 2. 解析清洗配置 ──────────────────────────────────────────────────────
    try:
        config_dict = json.loads(config)
    except json.JSONDecodeError:
        config_dict = {}
    # 用 Pydantic 校验（但是使用部分默认值）
    try:
        validated_config = CleaningConfig(**config_dict)
        config_dict = validated_config.model_dump()
    except Exception:
        config_dict = CleaningConfig().model_dump()

    # ── 3. 生成 task_id 并创建存储目录 ───────────────────────────────────────
    task_id = uuid.uuid4()
    upload_dir = Path(settings.UPLOAD_DIR) / str(current_user.id) / str(task_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / f"original_{filename}"

    # ── 4. 保存文件到磁盘 ────────────────────────────────────────────────────
    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过 500MB 上限")
    saved_path.write_bytes(file_bytes)

    # ── 5. 创建 CleaningTask 数据库记录 ──────────────────────────────────────
    cleaning_task = CleaningTask(
        id=task_id,
        user_id=current_user.id,
        file_name=filename,
        original_file_path=str(saved_path),
        config=config_dict,
        status="pending",
        progress=0.0,
    )
    db.add(cleaning_task)
    await db.commit()

    # ── 6. 分发 Celery 异步任务 ──────────────────────────────────────────────
    from app.tasks.cleaning_tasks import run_cleaning_task

    celery_task = run_cleaning_task.delay(
        file_path=str(saved_path),
        config=config_dict,
        task_id=str(task_id),
    )

    # 更新 celery_task_id
    cleaning_task.celery_task_id = celery_task.id
    cleaning_task.status = "running"
    await db.commit()

    return JSONResponse(
        content={
            "task_id": str(task_id),
            "status": "running",
            "progress": 0.0,
            "report": None,
            "error": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "message": "文件上传成功，清洗任务已启动",
        }
    )


@router.get("/status/{task_id}")
async def get_cleaning_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """查询清洗任务进度（优先读 Redis，fallback 读 DB + Celery）"""
    # ── 1. 验证用户拥有此任务 ────────────────────────────────────────────────
    result = await db.execute(
        select(CleaningTask).where(CleaningTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权访问此任务")

    # ── 2. 优先从 Redis 读取进度 ─────────────────────────────────────────────
    redis_status = await get_task_status(task_id)
    if redis_status:
        return JSONResponse(content={
            "task_id": task_id,
            "status": redis_status.get("status", task.status),
            "progress": float(redis_status.get("percent", task.progress)),
            "report": None,
            "error": redis_status.get("error"),
            "created_at": task.created_at.isoformat(),
        })

    # ── 3. Redis miss → 读 Celery AsyncResult ────────────────────────────────
    if task.celery_task_id:
        from celery.result import AsyncResult
        from app.tasks.celery_app import celery_app

        async_result = AsyncResult(task.celery_task_id, app=celery_app)
        if async_result.state == "PROGRESS":
            meta = async_result.info or {}
            return JSONResponse(content={
                "task_id": task_id,
                "status": "running",
                "progress": float(meta.get("percent", task.progress)),
                "report": None,
                "error": None,
                "created_at": task.created_at.isoformat(),
            })
        elif async_result.state == "SUCCESS":
            return JSONResponse(content={
                "task_id": task_id,
                "status": "completed",
                "progress": 100.0,
                "report": None,
                "error": None,
                "created_at": task.created_at.isoformat(),
            })
        elif async_result.state == "FAILURE":
            return JSONResponse(content={
                "task_id": task_id,
                "status": "failed",
                "progress": task.progress,
                "report": None,
                "error": str(async_result.info) if async_result.info else "任务执行失败",
                "created_at": task.created_at.isoformat(),
            })

    # ── 4. 从数据库状态返回 ──────────────────────────────────────────────────
    return JSONResponse(content={
        "task_id": task_id,
        "status": task.status,
        "progress": task.progress,
        "report": None,
        "error": task.error_message,
        "created_at": task.created_at.isoformat(),
    })


@router.get("/result/{task_id}")
async def get_cleaning_result(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取清洗任务完成的详细报告（优先 DB，fallback Redis + 懒持久化）"""
    # ── 1. 验证权限 + 查 DB ──────────────────────────────────────────────────
    result = await db.execute(
        select(CleaningTask).where(CleaningTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权访问此任务")

    # ── 2. 优先查 PostgreSQL CleaningResult ──────────────────────────────────
    db_result = await db.execute(
        select(CleaningResult).where(CleaningResult.task_id == task_id)
    )
    cleaning_result = db_result.scalar_one_or_none()
    if cleaning_result:
        return JSONResponse(content={
            "task_id": str(task_id),
            "original_shape": [cleaning_result.original_rows, cleaning_result.original_cols],
            "final_shape": [cleaning_result.cleaned_rows, cleaning_result.cleaned_cols],
            "duplicates_removed": cleaning_result.duplicates_removed,
            "column_renames": cleaning_result.column_renames,
            "type_conversions": cleaning_result.type_conversions,
            "missing_values": cleaning_result.missing_values,
            "outliers": cleaning_result.outliers,
            "masking": cleaning_result.masking,
            "quality_score": cleaning_result.quality_score,
            "preview_original": cleaning_result.preview_original,
            "preview_cleaned": cleaning_result.preview_cleaned,
            "duration_seconds": cleaning_result.duration_seconds,
        })

    # ── 3. DB miss → 读 Redis ────────────────────────────────────────────────
    redis_result = await get_task_result(task_id)
    if redis_result is None:
        raise HTTPException(
            status_code=404,
            detail="清洗结果不存在（可能已过期，请重新上传）",
        )

    # 检查结果状态
    if redis_result.get("status") == "failed":
        return JSONResponse(
            content={"task_id": task_id, "error": redis_result.get("error", "未知错误")},
            status_code=422,
        )

    # ── 4. 懒持久化：将 Redis 结果写入 PostgreSQL ────────────────────────────
    qs = redis_result.get("quality_score") or {}
    new_result = CleaningResult(
        task_id=task.id,
        original_rows=redis_result.get("original_shape", [0, 0])[0],
        original_cols=redis_result.get("original_shape", [0, 0])[1],
        cleaned_rows=redis_result.get("final_shape", [0, 0])[0],
        cleaned_cols=redis_result.get("final_shape", [0, 0])[1],
        duplicates_removed=redis_result.get("duplicates_removed", 0),
        column_renames=redis_result.get("column_renames", {}),
        type_conversions=redis_result.get("type_conversions", {}),
        missing_values=redis_result.get("missing_values", {}),
        outliers=redis_result.get("outliers", {}),
        masking=redis_result.get("masking"),
        quality_score=qs,
        cleaned_data_path=redis_result.get("cleaned_data_path"),
        preview_original=redis_result.get("preview_original"),
        preview_cleaned=redis_result.get("preview_cleaned"),
        duration_seconds=redis_result.get("duration_seconds", 0),
    )
    db.add(new_result)
    # 同步更新 CleaningTask 状态
    task.status = "completed"
    task.progress = 100.0
    await db.commit()

    return JSONResponse(content={
        "task_id": str(task_id),
        "original_shape": [new_result.original_rows, new_result.original_cols],
        "final_shape": [new_result.cleaned_rows, new_result.cleaned_cols],
        "duplicates_removed": new_result.duplicates_removed,
        "column_renames": new_result.column_renames,
        "type_conversions": new_result.type_conversions,
        "missing_values": new_result.missing_values,
        "outliers": new_result.outliers,
        "masking": new_result.masking,
        "quality_score": new_result.quality_score,
        "preview_original": new_result.preview_original,
        "preview_cleaned": new_result.preview_cleaned,
        "duration_seconds": new_result.duration_seconds,
    })


@router.get("/download/{task_id}")
async def download_cleaned_data(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """下载清洗后的 CSV 文件"""
    # ── 1. 验证权限 ──────────────────────────────────────────────────────────
    result = await db.execute(
        select(CleaningTask).where(CleaningTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权访问此任务")

    # ── 2. 查找文件路径 ──────────────────────────────────────────────────────
    file_path = None
    db_result = await db.execute(
        select(CleaningResult).where(CleaningResult.task_id == task_id)
    )
    cr = db_result.scalar_one_or_none()
    if cr and cr.cleaned_data_path:
        file_path = Path(cr.cleaned_data_path)
    else:
        # 尝试从 Redis 读取
        redis_result = await get_task_result(task_id)
        if redis_result and redis_result.get("cleaned_data_path"):
            file_path = Path(redis_result["cleaned_data_path"])

    if file_path is None or not file_path.exists():
        raise HTTPException(status_code=404, detail="清理后的数据文件不存在（可能已过期）")

    return FileResponse(
        path=str(file_path),
        filename=f"{task_id}_cleaned.csv",
        media_type="text/csv",
    )
