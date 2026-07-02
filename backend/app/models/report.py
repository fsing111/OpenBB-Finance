"""
分析报告存档模型
-----------------
Report 保存 LLM Copilot 生成的分析报告，支持后续检索和展示。
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Report(Base):
    """LLM Copilot 生成的分析报告"""

    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    cleaning_task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleaning_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    analysis_symbol: Mapped[str | None] = mapped_column(String(20), nullable=True)
    risk_symbol: Mapped[str | None] = mapped_column(String(20), nullable=True)

    tags: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)
    chart_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<Report {self.id} '{self.title[:50] if self.title else ''}'>"
