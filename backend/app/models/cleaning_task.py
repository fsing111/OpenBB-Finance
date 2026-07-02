"""
清洗任务与结果 ORM 模型
--------------------
CleaningTask：追踪清洗任务生命周期
CleaningResult：存储清洗完成后的详细报告
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class CleaningTask(Base):
    """清洗任务 — 追踪任务生命周期与进度"""

    __tablename__ = "cleaning_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    file_name: Mapped[str] = mapped_column(String(500), nullable=False)
    original_file_path: Mapped[str] = mapped_column(String(1000), nullable=False)

    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False,
    )  # pending | running | completed | failed

    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # 1:1 关联清洗结果
    result: Mapped["CleaningResult | None"] = relationship(
        "CleaningResult", back_populates="task", uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<CleaningTask {self.id} [{self.status}]>"


class CleaningResult(Base):
    """清洗结果 — 存储完整清洗报告"""

    __tablename__ = "cleaning_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleaning_tasks.id", ondelete="CASCADE"),
        unique=True, nullable=False, index=True,
    )

    original_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    original_cols: Mapped[int] = mapped_column(Integer, nullable=False)
    cleaned_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    cleaned_cols: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicates_removed: Mapped[int] = mapped_column(Integer, default=0)

    column_renames: Mapped[dict] = mapped_column(JSON, default=dict)
    type_conversions: Mapped[dict] = mapped_column(JSON, default=dict)
    missing_values: Mapped[dict] = mapped_column(JSON, default=dict)
    outliers: Mapped[dict] = mapped_column(JSON, default=dict)
    masking: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    quality_score: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    cleaned_data_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    preview_original: Mapped[list | None] = mapped_column(JSON, nullable=True)
    preview_cleaned: Mapped[list | None] = mapped_column(JSON, nullable=True)

    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # 反向关联清洗任务
    task: Mapped["CleaningTask"] = relationship(
        "CleaningTask", back_populates="result",
    )

    def __repr__(self) -> str:
        return f"<CleaningResult task={self.task_id}>"
