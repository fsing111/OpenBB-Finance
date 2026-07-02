"""
Mock 金融数据生成器
=================
当 OpenBB 不可用时，生成逼真的合成金融数据。
使用几何布朗运动模拟价格，Cholesky 分解生成相关多资产收益率。

纯函数，无框架依赖 — 可单测、可离线演示。
"""

import numpy as np
import pandas as pd

# ── 各股票的基础价格（让 mock 数据看起来真实） ──────────────────────────────────
_BASE_PRICES: dict[str, float] = {
    "AAPL": 180.0,
    "GOOGL": 140.0,
    "MSFT": 380.0,
    "AMZN": 185.0,
    "TSLA": 250.0,
    "META": 500.0,
    "NVDA": 120.0,
    "JPM": 200.0,
    "600519.SS": 1800.0,  # 贵州茅台
    "000001.SZ": 12.0,     # 平安银行
    "SPY": 500.0,
    "QQQ": 450.0,
}

# ── 模拟财务报表数据 ──────────────────────────────────────────────────────────
_MOCK_FINANCIALS: dict[str, dict] = {
    "AAPL": {
        "working_capital": 120_000_000_000,
        "total_assets": 352_000_000_000,
        "retained_earnings": 80_000_000_000,
        "ebit": 115_000_000_000,
        "market_value_equity": 2_800_000_000_000,
        "total_liabilities": 290_000_000_000,
        "sales": 385_000_000_000,
    },
    "GOOGL": {
        "working_capital": 100_000_000_000,
        "total_assets": 380_000_000_000,
        "retained_earnings": 180_000_000_000,
        "ebit": 90_000_000_000,
        "market_value_equity": 1_750_000_000_000,
        "total_liabilities": 120_000_000_000,
        "sales": 310_000_000_000,
    },
    "MSFT": {
        "working_capital": 98_000_000_000,
        "total_assets": 450_000_000_000,
        "retained_earnings": 160_000_000_000,
        "ebit": 105_000_000_000,
        "market_value_equity": 2_800_000_000_000,
        "total_liabilities": 210_000_000_000,
        "sales": 230_000_000_000,
    },
}


def generate_mock_prices(
    symbol: str = "AAPL",
    days: int = 252,
    seed: int = 42,
) -> pd.DataFrame:
    """
    使用几何布朗运动生成逼真的 OHLCV 数据。

    Parameters
    ----------
    symbol : 股票代码（影响基础价格）
    days : 交易日数（默认 252 = 约 1 年）
    seed : 随机种子（可复现）

    Returns
    -------
    pd.DataFrame with columns: date, open, high, low, close, volume
    """
    rng = np.random.default_rng(seed)

    dates = pd.date_range(
        end=pd.Timestamp.today().normalize(),
        periods=days,
        freq="B",
        name="date",
    )

    base = _BASE_PRICES.get(symbol.upper(), 100.0)
    mu = 0.0003       # 日均漂移
    sigma = 0.02      # 日波动率

    # 生成对数收益率 + 累积价格
    log_returns = rng.normal(mu, sigma, days)
    close = base * np.exp(np.cumsum(log_returns))

    # 在 close 基础上生成 OHLC
    daily_range = close * 0.02 * rng.uniform(0.5, 1.5, days)
    open_price = close - daily_range * rng.uniform(0, 1, days)
    high = np.maximum(open_price, close) + daily_range * 0.4 * rng.uniform(0, 1, days)
    low = np.minimum(open_price, close) - daily_range * 0.4 * rng.uniform(0, 1, days)
    volume = rng.integers(1_000_000, 50_000_000, days)

    df = pd.DataFrame({
        "date": dates,
        "open": np.round(open_price, 4),
        "high": np.round(high, 4),
        "low": np.round(low, 4),
        "close": np.round(close, 4),
        "volume": volume,
    })

    return df


def generate_multi_asset_returns(
    symbols: list[str] | None = None,
    days: int = 252,
    seed: int = 42,
) -> pd.DataFrame:
    """
    使用 Cholesky 分解生成具有相关结构的多元收益率。

    Parameters
    ----------
    symbols : 股票代码列表，默认 ["AAPL","GOOGL","MSFT","AMZN","TSLA"]
    days : 交易日数
    seed : 随机种子

    Returns
    -------
    pd.DataFrame : 列名为 symbols 的收益率矩阵
    """
    if symbols is None:
        symbols = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]

    rng = np.random.default_rng(seed)
    n_assets = len(symbols)

    # 构造正定相关矩阵
    base_corr = np.full((n_assets, n_assets), 0.4)
    np.fill_diagonal(base_corr, 1.0)
    # 科技股间给更高相关性
    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            extra = rng.uniform(0.1, 0.4)
            base_corr[i, j] += extra
            base_corr[j, i] += extra
    # 确保对角线为 1 且矩阵正定
    np.fill_diagonal(base_corr, 1.0)

    # Cholesky 分解
    try:
        L = np.linalg.cholesky(base_corr)
    except np.linalg.LinAlgError:
        # 如果数值问题导致非正定，做一个 nearest PD 近似
        eigenvalues, eigenvectors = np.linalg.eigh(base_corr)
        eigenvalues = np.maximum(eigenvalues, 1e-6)
        base_corr = eigenvectors @ np.diag(eigenvalues) @ eigenvectors.T
        L = np.linalg.cholesky(base_corr)

    # 独立正态 → 相关正态
    vol = rng.uniform(0.015, 0.035, n_assets)
    mu = rng.uniform(0.0001, 0.0005, n_assets)
    independent = rng.normal(0, 1, (days, n_assets))
    correlated = independent @ L.T
    returns = mu + correlated * vol

    return pd.DataFrame(returns, columns=symbols)


def generate_mock_financials(symbol: str = "AAPL") -> dict:
    """
    生成模拟财务报表数据（用于信用评分）。

    Parameters
    ----------
    symbol : 股票代码

    Returns
    -------
    dict with keys: working_capital, total_assets, retained_earnings,
         ebit, market_value_equity, total_liabilities, sales
    """
    symbol_upper = symbol.upper()
    if symbol_upper in _MOCK_FINANCIALS:
        return dict(_MOCK_FINANCIALS[symbol_upper])

    base = _BASE_PRICES.get(symbol_upper, 100.0)
    # 按基础价格缩放生成合理数据
    scale = base / 100.0
    return {
        "working_capital": round(50_000_000_000 * scale, 2),
        "total_assets": round(200_000_000_000 * scale, 2),
        "retained_earnings": round(40_000_000_000 * scale, 2),
        "ebit": round(60_000_000_000 * scale, 2),
        "market_value_equity": round(800_000_000_000 * scale, 2),
        "total_liabilities": round(150_000_000_000 * scale, 2),
        "sales": round(200_000_000_000 * scale, 2),
    }
