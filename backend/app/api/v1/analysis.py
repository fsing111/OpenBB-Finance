"""
金融分析 API
-----------
GET  /api/v1/analysis/prices?symbol=AAPL         — 获取历史 OHLCV 价格
GET  /api/v1/analysis/indicators?symbol=AAPL      — 获取技术指标
GET  /api/v1/analysis/full?symbol=AAPL            — 综合分析（价格+指标+趋势）
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.user import User
from app.schemas.analysis import (
    IndicatorsResponse,
    PricesResponse,
)
from app.services.analysis_service import (
    analyze_trend,
    calculate_technical_indicators,
    get_historical_prices,
)
from app.services.auth_service import get_current_user_optional

router = APIRouter(prefix="/analysis")


def _df_to_price_list(df) -> list[dict]:
    """将 OHLCV DataFrame 转换为 PriceDataPoint 列表。"""
    prices = []
    for _, row in df.iterrows():
        date_val = row.get("date", None)
        if date_val is None:
            date_val = str(row.name) if row.name else ""
        prices.append({
            "date": str(date_val)[:19],
            "open": float(row.get("open", 0)),
            "high": float(row.get("high", 0)),
            "low": float(row.get("low", 0)),
            "close": float(row.get("close", 0)),
            "volume": float(row.get("volume", 0)),
        })
    return prices


@router.get("/prices")
async def get_prices(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    start_date: str | None = Query(default=None, description="起始日期 YYYY-MM-DD"),
    end_date: str | None = Query(default=None, description="终止日期 YYYY-MM-DD"),
    provider: str = Query(default="yfinance", description="OpenBB Provider"),
    use_mock: bool = Query(default=False, description="强制使用模拟数据"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    获取股票历史 OHLCV 价格数据。

    优先从 OpenBB yfinance 拉取，不可用时自动降级到 mock 数据。
    未登录用户可访问，返回真实/mock 数据。
    """
    try:
        df = get_historical_prices(symbol, start_date, end_date, provider, use_mock=use_mock)
        prices = _df_to_price_list(df)
        return PricesResponse(symbol=symbol, prices=prices, count=len(prices))
    except Exception as exc:
        # 自动降级到模拟数据
        try:
            from app.services.mock_data import generate_mock_prices
            df = generate_mock_prices(symbol)
            prices = _df_to_price_list(df)
            return PricesResponse(symbol=symbol, prices=prices, count=len(prices))
        except Exception as fallback_exc:
            raise HTTPException(status_code=500, detail=f"获取价格数据失败: {fallback_exc}")


@router.get("/indicators")
async def get_indicators(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    start_date: str | None = Query(default=None, description="起始日期"),
    end_date: str | None = Query(default=None, description="终止日期"),
    use_mock: bool = Query(default=False, description="强制使用模拟数据"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    获取技术指标（MA/MACD/RSI/布林带）。

    自动拉取价格并计算全部指标。未登录用户可访问。
    """
    try:
        df = get_historical_prices(symbol, start_date, end_date, use_mock=use_mock)
        indicators = calculate_technical_indicators(df)
        return IndicatorsResponse(symbol=symbol, indicators=indicators)
    except Exception as exc:
        # 自动降级到模拟数据
        try:
            from app.services.mock_data import generate_mock_prices
            df = generate_mock_prices(symbol)
            indicators = calculate_technical_indicators(df)
            return IndicatorsResponse(symbol=symbol, indicators=indicators)
        except Exception as fallback_exc:
            raise HTTPException(status_code=500, detail=f"计算技术指标失败: {fallback_exc}")


@router.get("/full")
async def get_full_analysis(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    start_date: str | None = Query(default=None, description="起始日期"),
    end_date: str | None = Query(default=None, description="终止日期"),
    use_mock: bool = Query(default=False, description="强制使用模拟数据"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    综合分析：价格 + 技术指标 + 趋势分析。未登录用户可访问。

    当数据获取失败时自动降级到模拟数据，确保图表可用。
    可通过 use_mock=true 强制使用模拟数据。
    """
    try:
        df = get_historical_prices(symbol, start_date, end_date, use_mock=use_mock)
        prices = _df_to_price_list(df)
        indicators = calculate_technical_indicators(df)
        trend = analyze_trend(df)

        return {
            "symbol": symbol,
            "prices": prices,
            "indicators": indicators,
            "trend": trend,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        # 自动降级到模拟数据
        try:
            from app.services.mock_data import generate_mock_prices
            logger = __import__('logging').getLogger(__name__)
            logger.warning("综合分析失败 (%s)，降级到模拟数据: symbol=%s", exc, symbol)
            df = generate_mock_prices(symbol)
            prices = _df_to_price_list(df)
            indicators = calculate_technical_indicators(df)
            trend = analyze_trend(df)
            return {
                "symbol": symbol,
                "prices": prices,
                "indicators": indicators,
                "trend": trend,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "_mock": True,
            }
        except Exception as fallback_exc:
            raise HTTPException(status_code=500, detail=f"综合分析失败（含降级）: {fallback_exc}")
