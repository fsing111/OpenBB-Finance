"""
LLM Copilot Pydantic Schemas
=============================
请求/响应模型定义，用于 FastAPI 自动校验和 Swagger 文档生成。
"""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ── 请求 ──────────────────────────────────────────────────────────────────────


class CopilotChatRequest(BaseModel):
    """Copilot 聊天请求。"""

    message: str = Field(
        ..., min_length=1, max_length=10000,
        description="用户输入的聊天消息",
        examples=["帮我分析一下这份数据的质量问题"],
    )
    conversation_id: Optional[str] = Field(
        default=None, max_length=100,
        description="对话 ID，不传则新建对话",
    )
    context: Optional[dict] = Field(
        default=None,
        description="可选的上下文：{'cleaning_task_id': '...', 'symbol': 'AAPL'}",
        examples=[{"cleaning_task_id": "uuid-here"}, {"symbol": "AAPL"}],
    )
    stream: bool = Field(
        default=True,
        description="是否开启 SSE 流式输出",
    )


class ReportCreate(BaseModel):
    """保存报告请求。"""

    title: str = Field(
        ..., min_length=1, max_length=500,
        description="报告标题",
        examples=["AAPL 技术分析报告"],
    )
    content: str = Field(
        ..., min_length=1,
        description="报告完整内容（Markdown）",
    )
    summary: Optional[str] = Field(
        default=None,
        description="报告摘要",
    )
    cleaning_task_id: Optional[str] = Field(
        default=None, max_length=100,
        description="关联的清洗任务 ID",
    )
    analysis_symbol: Optional[str] = Field(
        default=None, max_length=20,
        description="关联的股票代码",
    )
    risk_symbol: Optional[str] = Field(
        default=None, max_length=20,
        description="关联的风控股票代码",
    )
    tags: Optional[list[str]] = Field(
        default=None,
        description="报告标签",
    )
    chart_data: Optional[dict] = Field(
        default=None,
        description="关联的图表数据",
    )


# ── 内部数据结构 ──────────────────────────────────────────────────────────────


class IntentResult(BaseModel):
    """LLM 意图分类结果。"""

    intent: Literal["cleaning", "analysis", "risk", "chat"] = Field(
        ..., description="分类意图"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="置信度"
    )
    parameters: dict = Field(
        default_factory=dict, description="从消息中提取的参数"
    )


class ToolCall(BaseModel):
    """工具调用信息。"""

    name: str = Field(..., description="工具名称")
    arguments: dict = Field(default_factory=dict, description="工具参数")
    result: Optional[Any] = Field(default=None, description="工具执行结果")


class ChartData(BaseModel):
    """LLM 输出的图表数据，前端映射为 ECharts 配置。"""

    chart_type: Literal["line", "bar", "radar", "pie", "heatmap", "gauge", "scatter", "table"] = Field(
        ..., description="图表类型"
    )
    title: str = Field(..., description="图表标题")
    data: dict = Field(
        default_factory=dict,
        description="图表数据：labels / series / rows / columns",
    )
    options: Optional[dict] = Field(
        default=None, description="ECharts 可选覆盖项"
    )


class CopilotStreamEvent(BaseModel):
    """SSE 事件负载。"""

    event: Literal["intent", "tool_call", "content", "chart", "done", "error"] = Field(
        ..., description="事件类型"
    )
    data: dict = Field(
        default_factory=dict, description="事件数据"
    )


class CopilotMessage(BaseModel):
    """对话消息。"""

    id: str = Field(..., description="消息 ID")
    role: Literal["user", "assistant", "system"] = Field(
        ..., description="消息角色"
    )
    content: str = Field(default="", description="消息文本")
    chart: Optional[ChartData] = Field(default=None, description="关联的图表数据")
    tool_calls: Optional[list[ToolCall]] = Field(default=None, description="工具调用记录")
    timestamp: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat(),
        description="消息时间戳",
    )
    is_streaming: bool = Field(default=False, description="是否正在流式输出")


# ── 响应 ──────────────────────────────────────────────────────────────────────


class ReportResponse(BaseModel):
    """报告响应。"""

    id: str = Field(..., description="报告 ID")
    user_id: str = Field(..., description="用户 ID")
    title: str = Field(..., description="报告标题")
    content: str = Field(..., description="报告内容")
    summary: Optional[str] = Field(default=None, description="报告摘要")
    cleaning_task_id: Optional[str] = Field(default=None, description="关联清洗任务")
    analysis_symbol: Optional[str] = Field(default=None, description="关联股票代码")
    risk_symbol: Optional[str] = Field(default=None, description="关联风控代码")
    tags: Optional[list[str]] = Field(default=None, description="报告标签")
    chart_data: Optional[dict] = Field(default=None, description="图表数据")
    created_at: str = Field(..., description="创建时间")


class ReportsListResponse(BaseModel):
    """报告列表响应。"""

    reports: list[ReportResponse] = Field(default_factory=list)
    total: int = Field(default=0, description="总数")


class ConversationHistoryResponse(BaseModel):
    """对话历史响应。"""

    conversation_id: str = Field(..., description="对话 ID")
    messages: list[CopilotMessage] = Field(default_factory=list)
