"""
金融风控 Pydantic Schemas
=========================
请求/响应模型定义，用于 FastAPI 自动校验和 Swagger 文档生成。
"""

from typing import Optional

from pydantic import BaseModel, Field


# ── 请求 ──────────────────────────────────────────────────────────────────────


class RiskAssessRequest(BaseModel):
    """风险评估请求参数。"""

    symbol: str = Field(
        ..., min_length=1, max_length=20,
        examples=["AAPL"], description="股票代码",
    )
    confidence: float = Field(
        default=0.95, ge=0.9, le=0.999,
        description="VaR 置信水平",
    )


class CreditScoreRequest(BaseModel):
    """Altman Z-Score 请求参数。"""

    working_capital: float = Field(..., description="营运资本")
    total_assets: float = Field(..., description="总资产")
    retained_earnings: float = Field(..., description="留存收益")
    ebit: float = Field(..., description="息税前利润")
    market_value_equity: float = Field(..., description="权益市值")
    total_liabilities: float = Field(..., description="总负债")
    sales: float = Field(..., description="营业收入")


# ── 响应 ──────────────────────────────────────────────────────────────────────


class VaRResult(BaseModel):
    """VaR 结果。"""

    var: float
    confidence: float
    method: str
    var_pct: float


class VolatilityResult(BaseModel):
    """波动率结果。"""

    daily_vol: float
    annual_vol: float
    window: int


class MaxDrawdownResult(BaseModel):
    """最大回撤结果。"""

    max_drawdown: float
    max_drawdown_pct: float
    peak_date: Optional[str] = None
    trough_date: Optional[str] = None


class CorrelationResult(BaseModel):
    """相关性矩阵结果。"""

    matrix: list[list[float]]
    labels: list[str]
    method: str


class CreditScoreResult(BaseModel):
    """Altman Z-Score 结果。"""

    z_score: float
    zone: str  # safe / grey / distress
    components: dict


class AnomalyResult(BaseModel):
    """异常检测结果。"""

    n_anomalies: int
    anomaly_pct: float
    labels: list[int]
    scores: list[float]
    top_anomaly_indices: list[int]
    method: str


class RiskAssessmentResponse(BaseModel):
    """综合风险评估响应。"""

    symbol: str
    var: VaRResult
    volatility: VolatilityResult
    max_drawdown: MaxDrawdownResult
    correlation: Optional[CorrelationResult] = None
    credit_score: Optional[CreditScoreResult] = None
    anomalies: AnomalyResult
    assessed_at: str
