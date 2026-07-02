"""
金融分析服务
===========
封装 OpenBB 数据采集 + 技术指标计算 + Mock 兜底。

纯业务逻辑，不依赖 FastAPI/数据库。
"""

import logging
from typing import Optional

import numpy as np
import pandas as pd

from app.services.mock_data import generate_mock_prices, generate_mock_financials

logger = logging.getLogger(__name__)


# ── 数据获取（OpenBB 优先 → Mock 兜底）─────────────────────────────────────────


def get_historical_prices(
    symbol: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    provider: str = "yfinance",
    use_mock: bool = False,
) -> pd.DataFrame:
    """
    获取历史 OHLCV 价格数据。

    Parameters
    ----------
    symbol : 股票代码
    start_date : 起始日期 "YYYY-MM-DD"
    end_date : 终止日期 "YYYY-MM-DD"
    provider : OpenBB Provider 名称
    use_mock : 强制使用 mock 数据（离线模式）

    Returns
    -------
    pd.DataFrame with columns: date, open, high, low, close, volume
    """
    if use_mock:
        logger.info("使用 mock 数据（离线模式）: %s", symbol)
        return generate_mock_prices(symbol)

    try:
        from extensions.cleaning.wrapper import collect

        df = collect(
            symbol=symbol,
            provider=provider,
            start_date=start_date,
            end_date=end_date,
        )

        if df is not None and not df.empty:
            # 标准化列名（OpenBB 可能返回不同大小写）
            df.columns = [c.lower() for c in df.columns]
            return df.reset_index()

    except ImportError as exc:
        logger.warning("OpenBB 未安装: %s。使用 mock 数据: %s", exc, symbol)
    except Exception as exc:
        logger.warning("OpenBB 调用失败 (%s): %s。使用 mock 数据", symbol, exc)

    return generate_mock_prices(symbol)


def get_fundamentals(symbol: str, use_mock: bool = False) -> dict:
    """
    获取基本面数据（使用 mock，OpenBB fundamentals 需额外 provider）。

    Returns
    -------
    dict with financial fields for credit scoring
    """
    return generate_mock_financials(symbol)


# ── 技术指标计算 ──────────────────────────────────────────────────────────────


def _compute_ma(close: np.ndarray, periods: list[int]) -> dict[str, list]:
    """计算多个周期的简单移动平均线。"""
    result = {}
    for p in periods:
        if len(close) < p:
            result[str(p)] = [None] * len(close)
            continue
        ma = pd.Series(close).rolling(window=p).mean()
        result[str(p)] = [None if pd.isna(x) else round(float(x), 4) for x in ma]
    return result


def _compute_ema(series: np.ndarray, period: int) -> np.ndarray:
    """指数移动平均（纯 numpy）。"""
    if len(series) < period:
        return np.full(len(series), np.nan)
    alpha = 2 / (period + 1)
    ema = np.full(len(series), np.nan)
    ema[period - 1] = np.mean(series[:period])
    for i in range(period, len(series)):
        ema[i] = alpha * series[i] + (1 - alpha) * ema[i - 1]
    return ema


def _compute_macd(close: np.ndarray) -> dict:
    """MACD(12, 26, 9)。"""
    if len(close) < 26:
        return {"macd": [], "signal": [], "histogram": []}

    ema_12 = _compute_ema(close, 12)
    ema_26 = _compute_ema(close, 26)
    macd_line = ema_12 - ema_26
    signal_line = pd.Series(macd_line).ewm(span=9, adjust=False).mean().values
    histogram = macd_line - signal_line

    return {
        "macd": [None if pd.isna(x) else round(float(x), 6) for x in macd_line],
        "signal": [None if pd.isna(x) else round(float(x), 6) for x in signal_line],
        "histogram": [None if pd.isna(x) else round(float(x), 6) for x in histogram],
    }


def _compute_rsi(close: np.ndarray, period: int = 14) -> list:
    """RSI（相对强弱指标）。"""
    if len(close) < period + 1:
        return [None] * len(close)

    deltas = np.diff(close)
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)

    avg_gain = np.full(len(close), np.nan)
    avg_loss = np.full(len(close), np.nan)

    avg_gain[period] = np.mean(gains[:period])
    avg_loss[period] = np.mean(losses[:period])

    for i in range(period + 1, len(close)):
        avg_gain[i] = (avg_gain[i - 1] * (period - 1) + gains[i - 1]) / period
        avg_loss[i] = (avg_loss[i - 1] * (period - 1) + losses[i - 1]) / period

    rs = np.divide(avg_gain, avg_loss, out=np.full_like(avg_gain, np.nan), where=avg_loss != 0)
    rsi_vals = 100 - 100 / (1 + rs)

    result = [None] * period
    for v in rsi_vals[period:]:
        result.append(None if pd.isna(v) else round(float(v), 2))
    return result


def _compute_bollinger(close: np.ndarray, period: int = 20, num_std: int = 2) -> dict:
    """布林带(20, 2)。"""
    if len(close) < period:
        return {"upper": [], "middle": [], "lower": []}

    middle = pd.Series(close).rolling(window=period).mean()
    std = pd.Series(close).rolling(window=period).std(ddof=1)

    return {
        "upper": [None if pd.isna(x) else round(float(x), 4) for x in (middle + num_std * std)],
        "middle": [None if pd.isna(x) else round(float(x), 4) for x in middle],
        "lower": [None if pd.isna(x) else round(float(x), 4) for x in (middle - num_std * std)],
    }


def calculate_technical_indicators(df: pd.DataFrame) -> dict:
    """
    计算全部技术指标。

    Parameters
    ----------
    df : OHLCV DataFrame（需含 "close" 列）

    Returns
    -------
    dict: {ma, macd, rsi, bollinger}
    """
    if "close" not in df.columns:
        # 尝试小写匹配
        close_col = next((c for c in df.columns if c.lower() == "close"), None)
        if close_col is None:
            return {"ma": {}, "macd": None, "rsi": None, "bollinger": None, "error": "缺少 'close' 列"}
    else:
        close_col = "close"

    close = df[close_col].values.astype(np.float64)

    return {
        "ma": _compute_ma(close, periods=[5, 10, 20, 60]),
        "macd": _compute_macd(close),
        "rsi": _compute_rsi(close, period=14),
        "bollinger": _compute_bollinger(close, period=20, num_std=2),
    }


# ── 趋势分析 ──────────────────────────────────────────────────────────────────


def analyze_trend(df: pd.DataFrame) -> dict:
    """
    基础趋势分析。

    Returns
    -------
    dict: {trend, change_pct, recent_volatility, sma_position}
    """
    if "close" not in df.columns:
        close_col = next((c for c in df.columns if c.lower() == "close"), None)
    else:
        close_col = "close"

    if close_col is None or len(df) < 20:
        return {"trend": "unknown", "change_pct": 0.0}

    close = df[close_col]
    current = float(close.iloc[-1])
    start = float(close.iloc[0])

    # 短期趋势（最近 20 日）
    recent = close.iloc[-20:]
    recent_start = float(recent.iloc[0])
    recent_end = float(recent.iloc[-1])
    recent_change = (recent_end - recent_start) / recent_start * 100

    # SMA 位置
    sma_20 = close.rolling(20).mean().iloc[-1]
    sma_60 = close.rolling(60).mean().iloc[-1] if len(close) >= 60 else None

    if recent_change > 3:
        trend = "bullish"
    elif recent_change < -3:
        trend = "bearish"
    else:
        trend = "sideways"

    return {
        "overall_change_pct": round((current - start) / start * 100, 2),
        "recent_20d_change_pct": round(recent_change, 2),
        "trend": trend,
        "sma_20": round(float(sma_20), 2) if not pd.isna(sma_20) else None,
        "sma_60": round(float(sma_60), 2) if sma_60 is not None and not pd.isna(sma_60) else None,
        "price_vs_sma20": round((current / float(sma_20) - 1) * 100, 2) if not pd.isna(sma_20) else None,
    }
