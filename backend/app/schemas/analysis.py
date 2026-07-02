"""
金融分析 Pydantic Schemas
=========================
请求/响应模型定义，用于 FastAPI 自动校验和 Swagger 文档生成。
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── 请求 ──────────────────────────────────────────────────────────────────────


class HistoricalPriceRequest(BaseModel):
    """历史价格请求参数。"""

    symbol: str = Field(
        ..., min_length=1, max_length=20,
        examples=["AAPL"], description="股票代码",
    )
    start_date: Optional[str] = Field(
        default=None, examples=["2024-01-01"],
        description="起始日期 YYYY-MM-DD",
    )
    end_date: Optional[str] = Field(
        default=None, examples=["2024-12-31"],
        description="终止日期 YYYY-MM-DD",
    )
    provider: str = Field(
        default="yfinance", examples=["yfinance"],
        description="OpenBB Provider 名称",
    )


# ── 响应 ──────────────────────────────────────────────────────────────────────


class PriceDataPoint(BaseModel):
    """单个 OHLCV 数据点。"""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class MACDData(BaseModel):
    """MACD 指标数据。"""

    macd: list[Optional[float]]
    signal: list[Optional[float]]
    histogram: list[Optional[float]]


class BollingerData(BaseModel):
    """布林带数据。"""

    upper: list[Optional[float]]
    middle: list[Optional[float]]
    lower: list[Optional[float]]


class TechnicalIndicators(BaseModel):
    """技术指标集合。"""

    ma: dict[str, list[Optional[float]]] = Field(default_factory=dict)
    macd: Optional[MACDData] = None
    rsi: Optional[list[Optional[float]]] = None
    bollinger: Optional[BollingerData] = None


class TrendAnalysis(BaseModel):
    """趋势分析结果。"""

    overall_change_pct: float
    recent_20d_change_pct: float
    trend: str  # bullish / bearish / sideways / unknown
    sma_20: Optional[float] = None
    sma_60: Optional[float] = None
    price_vs_sma20: Optional[float] = None


class PricesResponse(BaseModel):
    """历史价格响应。"""

    symbol: str
    prices: list[PriceDataPoint]
    count: int


class IndicatorsResponse(BaseModel):
    """技术指标响应。"""

    symbol: str
    indicators: TechnicalIndicators


class AnalysisResponse(BaseModel):
    """综合分析响应。"""

    symbol: str
    prices: list[PriceDataPoint]
    indicators: TechnicalIndicators
    trend: TrendAnalysis
    fetched_at: str
