"""
数据清洗 API
-----------
POST /api/v1/cleaning/upload    — 上传文件并启动清洗任务
GET  /api/v1/cleaning/status/{task_id} — 查询清洗任务状态
GET  /api/v1/cleaning/result/{task_id} — 获取清洗结果
WS   /api/v1/cleaning/progress/{task_id} — WebSocket 进度推送
"""

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.models.user import User
from app.schemas.cleaning import CleaningConfig, CleaningResponse
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/cleaning")


@router.post("/upload", response_model=CleaningResponse)
async def upload_and_clean(
    file: UploadFile = File(...),
    config: CleaningConfig | None = None,
    current_user: User = Depends(get_current_user),
):
    """
    上传 CSV/Excel 文件并启动异步清洗任务。

    - 支持 .csv / .xlsx / .xls 格式
    - 文件最大 500MB
    - 清洗配置可通过请求体传递
    """
    # 校验文件类型
    allowed_extensions = {".csv", ".xlsx", ".xls"}
    file_ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式 '{file_ext}'，仅支持 {allowed_extensions}",
        )

    # TODO: 实际实现——保存文件 → 调用 Celery 任务 → 返回 task_id
    # 此处为骨架，第2周实现具体逻辑
    from uuid import uuid4

    return JSONResponse(
        content={
            "task_id": str(uuid4()),
            "status": "pending",
            "progress": 0.0,
            "report": None,
            "error": None,
            "message": "文件上传成功，清洗任务已入队（骨架：第2周实现实际处理）",
        }
    )


@router.get("/status/{task_id}", response_model=CleaningResponse)
async def get_task_status(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
):
    """查询清洗任务状态"""
    # TODO: 第2周——从 Celery/Redis 获取任务状态
    raise HTTPException(status_code=501, detail="状态查询功能将在第2周实现")


@router.get("/result/{task_id}")
async def get_task_result(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
):
    """获取清洗任务完成的详细报告"""
    # TODO: 第2周——从 PostgreSQL 获取清洗报告
    raise HTTPException(status_code=501, detail="结果获取功能将在第2周实现")
