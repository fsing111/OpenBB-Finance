"""
LLM Copilot API
---------------
POST /api/v1/copilot/chat/stream           — SSE 流式聊天（核心端点）
GET  /api/v1/copilot/history/{id}           — 获取对话历史
DELETE /api/v1/copilot/history/{id}         — 清除对话历史
POST /api/v1/copilot/reports                — 保存分析报告
GET  /api/v1/copilot/reports                — 列出用户报告
GET  /api/v1/copilot/reports/{id}           — 获取单个报告
DELETE /api/v1/copilot/reports/{id}         — 删除报告
"""

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.models.report import Report
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.copilot import (
    CopilotChatRequest,
    ReportCreate,
    ReportResponse,
    ReportsListResponse,
    ConversationHistoryResponse,
    CopilotMessage,
)
from app.services.auth_service import get_current_user, get_current_user_optional
from app.services.copilot_service import (
    build_data_context,
    stream_chat,
    create_report as create_report_dict,
)
from app.services.redis_pubsub import _get_redis  # 复用现有 Redis 连接

router = APIRouter(prefix="/copilot")


# ── Redis 对话历史辅助（key: copilot:history:{conversation_id}） ──────────

async def _get_history(conversation_id: str) -> list[dict]:
    """从 Redis 读取对话历史。"""
    r = await _get_redis()
    try:
        raw = await r.get(f"copilot:history:{conversation_id}")
        if raw:
            return json.loads(raw)
        return []
    finally:
        await r.aclose()


async def _save_history(conversation_id: str, messages: list[dict], ttl: int = 3600) -> None:
    """保存对话历史到 Redis（默认 1 小时 TTL）。"""
    r = await _get_redis()
    try:
        await r.set(
            f"copilot:history:{conversation_id}",
            json.dumps(messages, ensure_ascii=False),
            ex=ttl,
        )
    finally:
        await r.aclose()


async def _delete_history(conversation_id: str) -> None:
    """从 Redis 删除对话历史。"""
    r = await _get_redis()
    try:
        await r.delete(f"copilot:history:{conversation_id}")
    finally:
        await r.aclose()


# ── SSE 流式聊天 ──────────────────────────────────────────────────────────────

@router.post("/chat/stream")
async def copilot_chat_stream(
    body: CopilotChatRequest,
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    SSE 流式聊天端点。

    接收用户消息，通过 LLM 意图路由 + Tool Calling 生成流式回复。
    支持上下文注入（关联清洗任务或股票代码）。
    需要登录才能使用。

    SSE 事件类型：
    - intent: 意图分类结果
    - tool_call: 工具调用状态
    - content: 文本增量
    - chart: 图表数据
    - done: 流式完成
    - error: 错误信息
    """
    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="请先登录以使用 AI Copilot",
        )

    conversation_id = body.conversation_id or str(uuid.uuid4())

    # 1. 加载历史消息
    history = await _get_history(conversation_id)

    # 2. 构建数据上下文（如果有清洗任务或股票代码）
    data_context = ""
    context = body.context or {}
    cleaning_task_id = context.get("cleaning_task_id")
    symbol = context.get("symbol")

    if cleaning_task_id:
        from app.services.redis_pubsub import get_task_result
        try:
            result = await get_task_result(cleaning_task_id)
            if result:
                import pandas as pd
                # 尝试从 preview 重建 DataFrame 概览
                cleaned_preview = result.get("preview_cleaned")
                if cleaned_preview:
                    try:
                        df = pd.DataFrame(cleaned_preview)
                        data_context = build_data_context(
                            df=df,
                            cleaning_report={
                                "quality_score": result.get("quality_score"),
                                "type_conversions": result.get("type_conversions"),
                                "outliers": result.get("outliers"),
                                "missing_values": result.get("missing_values"),
                            },
                        )
                    except Exception:
                        data_context = build_data_context(cleaning_report={
                            "quality_score": result.get("quality_score"),
                            "type_conversions": result.get("type_conversions"),
                            "outliers": result.get("outliers"),
                            "missing_values": result.get("missing_values"),
                        })
        except Exception:
            pass

    if symbol:
        from app.services.analysis_service import get_historical_prices
        try:
            df = get_historical_prices(symbol=symbol)
            if df is not None and not df.empty:
                data_context = build_data_context(df=df)
        except Exception:
            pass

    # 3. 追加用户消息
    user_msg = {"role": "user", "content": body.message}
    history.append(user_msg)

    # 4. 流式生成
    async def event_generator():
        assistant_content = ""

        async for sse_str in stream_chat(
            messages=history,
            data_context=data_context,
            user_id=str(current_user.id),
        ):
            # 追踪助手回复内容
            if '"event": "content"' in sse_str:
                try:
                    event_data = json.loads(sse_str[6:].strip())  # strip "data: " prefix
                    assistant_content += event_data.get("data", {}).get("delta", "")
                except Exception:
                    pass
            yield sse_str

        # 5. 保存助手回复到历史
        if assistant_content:
            history.append({"role": "assistant", "content": assistant_content})
        await _save_history(conversation_id, history)

        # 6. 写审计日志
        try:
            async with get_db() as db:
                audit = AuditLog(
                    user_id=current_user.id,
                    action="chat.send",
                    resource_type="copilot_conversation",
                    resource_id=conversation_id,
                    details={"message_length": len(body.message)},
                )
                db.add(audit)
                await db.commit()
        except Exception:
            pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Conversation-Id": conversation_id,
        },
    )


# ── 对话历史 ──────────────────────────────────────────────────────────────────

@router.get("/history/{conversation_id}")
async def get_conversation_history(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
):
    """获取指定对话的历史消息。"""
    messages = await _get_history(conversation_id)
    copilot_msgs = [
        CopilotMessage(
            id=str(i),
            role=m.get("role", "user"),
            content=m.get("content", ""),
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        for i, m in enumerate(messages)
    ]
    return ConversationHistoryResponse(
        conversation_id=conversation_id,
        messages=copilot_msgs,
    )


@router.delete("/history/{conversation_id}")
async def delete_conversation_history(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
):
    """清除指定对话的历史消息。"""
    await _delete_history(conversation_id)
    return {"status": "deleted", "conversation_id": conversation_id}


# ── 报告 CRUD ─────────────────────────────────────────────────────────────────

@router.post("/reports", response_model=ReportResponse)
async def save_report(
    body: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    保存 LLM Copilot 生成的分析报告到 PostgreSQL。
    同时写入审计日志。
    """
    report = Report(
        user_id=current_user.id,
        title=body.title,
        content=body.content,
        summary=body.summary,
        cleaning_task_id=uuid.UUID(body.cleaning_task_id) if body.cleaning_task_id else None,
        analysis_symbol=body.analysis_symbol,
        risk_symbol=body.risk_symbol,
        tags=body.tags or [],
        chart_data=body.chart_data,
    )
    db.add(report)

    # 写审计日志
    audit = AuditLog(
        user_id=current_user.id,
        action="report.save",
        resource_type="report",
        resource_id=str(report.id),
        details={"title": body.title},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(report)

    return ReportResponse(
        id=str(report.id),
        user_id=str(report.user_id),
        title=report.title,
        content=report.content,
        summary=report.summary,
        cleaning_task_id=str(report.cleaning_task_id) if report.cleaning_task_id else None,
        analysis_symbol=report.analysis_symbol,
        risk_symbol=report.risk_symbol,
        tags=report.tags,
        chart_data=report.chart_data,
        created_at=report.created_at.isoformat() if report.created_at else "",
    )


@router.get("/reports", response_model=ReportsListResponse)
async def list_reports(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    skip: int = Query(default=0, ge=0, description="跳过条数"),
    limit: int = Query(default=20, ge=1, le=100, description="返回条数"),
):
    """列出当前用户的报告。"""
    stmt = (
        select(Report)
        .where(Report.user_id == current_user.id)
        .order_by(Report.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(stmt)
    reports = result.scalars().all()

    count_stmt = select(func.count()).where(Report.user_id == current_user.id)
    total_result = await db.execute(count_stmt)
    total = total_result.scalar_one()

    return ReportsListResponse(
        reports=[
            ReportResponse(
                id=str(r.id),
                user_id=str(r.user_id),
                title=r.title,
                content=r.content,
                summary=r.summary,
                cleaning_task_id=str(r.cleaning_task_id) if r.cleaning_task_id else None,
                analysis_symbol=r.analysis_symbol,
                risk_symbol=r.risk_symbol,
                tags=r.tags,
                chart_data=r.chart_data,
                created_at=r.created_at.isoformat() if r.created_at else "",
            )
            for r in reports
        ],
        total=total,
    )


@router.get("/reports/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取单个报告详情。"""
    try:
        rid = uuid.UUID(report_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的报告 ID 格式")

    stmt = select(Report).where(Report.id == rid, Report.user_id == current_user.id)
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()

    if report is None:
        raise HTTPException(status_code=404, detail="报告不存在或无权访问")

    return ReportResponse(
        id=str(report.id),
        user_id=str(report.user_id),
        title=report.title,
        content=report.content,
        summary=report.summary,
        cleaning_task_id=str(report.cleaning_task_id) if report.cleaning_task_id else None,
        analysis_symbol=report.analysis_symbol,
        risk_symbol=report.risk_symbol,
        tags=report.tags,
        chart_data=report.chart_data,
        created_at=report.created_at.isoformat() if report.created_at else "",
    )


@router.delete("/reports/{report_id}")
async def delete_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除报告。"""
    try:
        rid = uuid.UUID(report_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的报告 ID 格式")

    stmt = select(Report).where(Report.id == rid, Report.user_id == current_user.id)
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()

    if report is None:
        raise HTTPException(status_code=404, detail="报告不存在或无权访问")

    await db.delete(report)

    # 审计日志
    audit = AuditLog(
        user_id=current_user.id,
        action="report.delete",
        resource_type="report",
        resource_id=str(report.id),
    )
    db.add(audit)

    await db.commit()
    return {"status": "deleted", "report_id": report_id}
