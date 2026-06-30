"""
数据清洗相关 Pydantic Schemas
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CleaningConfig(BaseModel):
    """清洗流水线参数配置"""
    numeric_strategy: str = Field(
        default="median", pattern="^(median|mean|zero)$"
    )
    categorical_strategy: str = Field(
        default="mode", pattern="^(mode|missing_label)$"
    )
    outlier_method: str = Field(
        default="cap", pattern="^(cap|remove|none)$"
    )
    iqr_multiplier: float = Field(default=1.5, ge=0.5, le=5.0)
    enable_masking: bool = Field(default=False)
    chunk_size: int = Field(default=100000, ge=1000, le=1000000)


class CleaningRequest(BaseModel):
    """清洗任务请求"""
    file_url: str | None = Field(
        default=None, description="上传文件的临时 URL 或路径"
    )
    config: CleaningConfig = Field(default_factory=CleaningConfig)
    data_source: str | None = Field(
        default=None, description="OpenBB provider:identifier 格式"
    )


class ColumnInfo(BaseModel):
    """单个列的清洗信息"""
    name: str
    original_type: str
    converted_type: str | None = None
    missing_pct: float = 0.0
    n_outliers: int = 0


class QualityScore(BaseModel):
    """数据质量评分"""
    overall: float = Field(ge=0.0, le=100.0)
    completeness: float = Field(ge=0.0, le=100.0)
    uniqueness: float = Field(ge=0.0, le=100.0)
    type_consistency: float = Field(ge=0.0, le=100.0)


class CleaningReport(BaseModel):
    """清洗报告"""
    task_id: UUID
    original_shape: tuple[int, int]
    final_shape: tuple[int, int]
    duplicates_removed: int
    column_renames: dict[str, str] = {}
    type_conversions: dict[str, Any] = {}
    missing_values: dict[str, Any] = {}
    outliers: dict[str, Any] = {}
    masking: dict[str, Any] | None = None
    quality_score: QualityScore | None = None
    duration_seconds: float


class CleaningProgress(BaseModel):
    """清洗进度（WebSocket 推送）"""
    task_id: UUID
    step: int
    total_steps: int
    step_name: str
    percent: float
    timestamp: datetime


class CleaningResponse(BaseModel):
    """清洗任务响应"""
    task_id: UUID
    status: str  # pending | running | completed | failed
    progress: float = 0.0
    report: CleaningReport | None = None
    error: str | None = None
    created_at: datetime
