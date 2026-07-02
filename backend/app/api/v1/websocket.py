"""
WebSocket 端点
-------------
提供清洗进度实时推送，通过 Redis Pub/Sub 订阅 Celery 发布的进度事件。

端点：
    ws /ws/cleaning/{task_id}?token={jwt_access_token}

认证方式：查询参数传递 JWT（浏览器 WebSocket 不支持自定义头）
"""

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.models.cleaning_task import CleaningTask
from app.models.database import async_session_factory
from app.services.auth_service import decode_access_token
from app.services.redis_pubsub import subscribe_progress

router = APIRouter()


@router.websocket("/ws/cleaning/{task_id}")
async def cleaning_progress_ws(
    websocket: WebSocket,
    task_id: str,
    token: str = Query(...),
):
    """
    WebSocket 端点：实时推送清洗进度。

    使用方式（前端）：
        const ws = new WebSocket(
          `ws://localhost:8000/ws/cleaning/${taskId}?token=${accessToken}`
        );
        ws.onmessage = (event) => { const progress = JSON.parse(event.data); };
    """
    # ── 1. 验证 JWT Token ────────────────────────────────────────────────────
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            await websocket.close(code=4001, reason="Token missing subject claim")
            return
    except Exception:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    # ── 2. 验证用户拥有此任务 ────────────────────────────────────────────────
    async with async_session_factory() as session:
        result = await session.execute(
            select(CleaningTask).where(CleaningTask.id == task_id)
        )
        task = result.scalar_one_or_none()
        if task is None:
            await websocket.close(code=4004, reason="Task not found")
            return
        if str(task.user_id) != user_id:
            await websocket.close(code=4003, reason="Forbidden")
            return

    # ── 3. 接受连接并流式推送进度 ────────────────────────────────────────────
    await websocket.accept()

    try:
        async for event in subscribe_progress(task_id):
            await websocket.send_json(event)
            # 收到终止状态后断开
            if event.get("status") in ("completed", "failed"):
                break
    except WebSocketDisconnect:
        # 客户端主动断开（正常行为，无需处理）
        pass
    except Exception as exc:
        # 尝试给客户端发送错误信息
        try:
            await websocket.send_json({
                "task_id": task_id,
                "status": "error",
                "error": str(exc)[:500],
            })
        except Exception:
            pass
