"""
轻量级 OpenBB 风格风控包装器
============================
桥接 app.services.risk_service 的各函数，提供统一入口。

与 extensions/cleaning/wrapper.py 对称：
- pipeline(df, config) → (cleaned_df, report)
- assess_risk(prices, returns, confidence) → risk_report_dict
"""

import pandas as pd

from app.services.risk_service import (
    calculate_correlation_matrix as _calculate_correlation_matrix,
    calculate_credit_score as _calculate_credit_score,
    calculate_max_drawdown as _calculate_max_drawdown,
    calculate_var as _calculate_var,
    calculate_volatility as _calculate_volatility,
    detect_anomalies as _detect_anomalies,
)


def calculate_var(returns: pd.Series, confidence: float = 0.95, method: str = "historical") -> dict:
    """计算 VaR。参考 risk_service.calculate_var。"""
    return _calculate_var(returns, confidence, method)


def calculate_volatility(returns: pd.Series, annualize: bool = True, window: int = 252) -> dict:
    """计算波动率。参考 risk_service.calculate_volatility。"""
    return _calculate_volatility(returns, annualize, window)


def calculate_max_drawdown(prices: pd.Series) -> dict:
    """计算最大回撤。参考 risk_service.calculate_max_drawdown。"""
    return _calculate_max_drawdown(prices)


def calculate_correlation_matrix(returns_df: pd.DataFrame, method: str = "pearson") -> dict:
    """计算相关性矩阵。参考 risk_service.calculate_correlation_matrix。"""
    return _calculate_correlation_matrix(returns_df, method)


def calculate_credit_score(financials: dict) -> dict:
    """Altman Z-Score 信用评分。参考 risk_service.calculate_credit_score。"""
    return _calculate_credit_score(financials)


def detect_anomalies(df: pd.DataFrame, contamination: float = 0.1, random_state: int = 42) -> dict:
    """异常检测。参考 risk_service.detect_anomalies。"""
    return _detect_anomalies(df, contamination, random_state)


def assess_risk(
    prices: pd.DataFrame,
    returns: pd.DataFrame | None = None,
    confidence: float = 0.95,
) -> dict:
    """
    一键综合风险评估。

    根据输入的 OHLCV 价格数据，计算 VaR、波动率、最大回撤、
    相关性矩阵、异常检测等全部指标。

    Parameters
    ----------
    prices : OHLCV DataFrame（需含 "close" 列）
    returns : 收益率 DataFrame（可选，如不提供则从 close 计算）
    confidence : VaR 置信水平

    Returns
    -------
    dict: {var, volatility, max_drawdown, correlation, anomalies}
    """
    # 识别 close 列
    close_col = "close" if "close" in prices.columns else next(
        (c for c in prices.columns if c.lower() == "close"), None
    )
    if close_col is None and len(prices.columns) >= 4:
        # 假设第 4 列是 close
        close_col = prices.columns[3]

    if close_col is None:
        raise ValueError("无法识别 'close' 列，请确保数据包含收盘价")

    close_prices = prices[close_col]

    # 计算收益率
    if returns is None:
        ret = close_prices.pct_change().dropna()
    else:
        ret_col = "close" if "close" in returns.columns else next(
            (c for c in returns.columns if c.lower() == "close"), returns.columns[0]
        )
        ret = returns[ret_col].dropna()

    # 多资产相关性（如果有多个价格列）
    # 尝试从 prices 中提取所有 close-like 列
    price_cols = [c for c in prices.columns if "close" in c.lower() or c.lower() in ["open", "high", "low", "close", "volume"]]
    actual_close = [c for c in price_cols if "close" in c.lower()]

    correlation = None
    if len(actual_close) > 1:
        multi_returns = prices[actual_close].pct_change().dropna()
        correlation = _calculate_correlation_matrix(multi_returns)
    else:
        # 单资产：用价格列构造伪多资产
        correlation = None  # 单资产无相关矩阵

    return {
        "var": _calculate_var(ret, confidence),
        "volatility": _calculate_volatility(ret),
        "max_drawdown": _calculate_max_drawdown(close_prices),
        "correlation": correlation,
        "anomalies": _detect_anomalies(prices.select_dtypes(include=["number"])),
    }
