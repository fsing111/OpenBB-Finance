"""
金融风控计算引擎
===============
纯 Python 函数，无框架依赖，可直接单测。

六个核心指标：
1. VaR（在险价值）— 历史模拟法 / 参数法 / Cornish-Fisher
2. 波动率分析 — 日波动率 + 年化
3. 最大回撤 — 滚动累计最大值回撤
4. 相关性矩阵 — Pearson / Spearman
5. 信用评分 — Altman Z-Score 五因子模型
6. 异常检测 — Isolation Forest（sklearn） / Z-score 3σ fallback
"""

import numpy as np
import pandas as pd
from typing import Optional

# ── 公共工具 ──────────────────────────────────────────────────────────────────


def _to_float(x) -> float:
    """安全转换为 Python float（处理 numpy 类型）。"""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return 0.0
    return float(x)


def _safe_values(series: pd.Series) -> np.ndarray:
    """返回去 NaN 的 numpy 数组。"""
    return series.dropna().values


# ── 1. VaR（在险价值） ────────────────────────────────────────────────────────


def calculate_var(
    returns: pd.Series,
    confidence: float = 0.95,
    method: str = "historical",
) -> dict:
    """
    计算在险价值 (Value at Risk)。

    Parameters
    ----------
    returns : 收益率序列（如 daily log returns）
    confidence : 置信水平（0.95 = 95%）
    method : "historical" | "parametric" | "cornish_fisher"

    Returns
    -------
    dict: {var, confidence, method, var_pct}
        var — 绝对值（在给定置信度下的最大损失）
        var_pct — 百分比形式
    """
    clean = _safe_values(returns)

    if len(clean) < 10:
        return {"var": 0.0, "confidence": confidence, "method": method, "var_pct": 0.0}

    if method == "historical":
        # 历史模拟法：取 (1-confidence) 分位数
        var_val = float(np.percentile(clean, (1 - confidence) * 100))

    elif method == "parametric":
        # 参数法：假设正态分布
        mu = float(np.mean(clean))
        sigma = float(np.std(clean, ddof=1))
        # 尝试 scipy，不可用时用纯 numpy 近似正态分位数
        try:
            from scipy.stats import norm as _norm
            _scipy_ok = True
        except ImportError:
            _scipy_ok = False

        if _scipy_ok:
            var_val = float(_norm.ppf(1 - confidence, mu, sigma))
        else:
            # 纯 numpy 近似：Abramowitz & Stegun 公式
            p = 1 - confidence
            t = float(np.sqrt(-2 * np.log(p)))
            c0, c1, c2 = 2.515517, 0.802853, 0.010328
            d1, d2, d3 = 1.432788, 0.189269, 0.001308
            z_alpha = t - (c0 + c1*t + c2*t*t) / (1 + d1*t + d2*t*t + d3*t*t*t)
            var_val = float(mu + z_alpha * sigma)

    elif method == "cornish_fisher":
        # Cornish-Fisher 展开（考虑偏度和峰度）
        mu = float(np.mean(clean))
        sigma = float(np.std(clean, ddof=1))
        skew = float(pd.Series(clean).skew())
        kurt = float(pd.Series(clean).kurtosis())  # excess kurtosis

        # 尝试 scipy，不可用时用纯 numpy 近似正态分位数
        try:
            from scipy.stats import norm as _norm
            _scipy_available = True
        except ImportError:
            _scipy_available = False

        if _scipy_available:
            z_alpha = float(_norm.ppf(1 - confidence))
        else:
            # 纯 numpy 近似：Abramowitz & Stegun 公式
            p = 1 - confidence
            t = float(np.sqrt(-2 * np.log(p)))
            c0, c1, c2 = 2.515517, 0.802853, 0.010328
            d1, d2, d3 = 1.432788, 0.189269, 0.001308
            z_alpha = t - (c0 + c1*t + c2*t*t) / (1 + d1*t + d2*t*t + d3*t*t*t)

        # Cornish-Fisher 修正
        z_cf = (
            z_alpha
            + (skew / 6) * (z_alpha**2 - 1)
            + (kurt / 24) * (z_alpha**3 - 3 * z_alpha)
            - (skew**2 / 36) * (2 * z_alpha**3 - 5 * z_alpha)
        )
        var_val = float(mu + z_cf * sigma)

    else:
        raise ValueError(f"不支持的 VaR 方法: {method}，可选 historical/parametric/cornish_fisher")

    return {
        "var": round(var_val, 6),
        "confidence": confidence,
        "method": method,
        "var_pct": round(var_val * 100, 4),
    }


# ── 2. 波动率分析 ────────────────────────────────────────────────────────────


def calculate_volatility(
    returns: pd.Series,
    annualize: bool = True,
    window: int = 252,
) -> dict:
    """
    计算波动率。

    Parameters
    ----------
    returns : 收益率序列
    annualize : 是否年化
    window : 年化因子（交易日 ≈252，加密 ≈365）

    Returns
    -------
    dict: {daily_vol, annual_vol, window}
    """
    clean = _safe_values(returns)

    if len(clean) < 2:
        return {"daily_vol": 0.0, "annual_vol": 0.0, "window": window}

    daily_vol = float(np.std(clean, ddof=1))
    annual_vol = round(daily_vol * np.sqrt(window), 6) if annualize else daily_vol

    return {
        "daily_vol": round(daily_vol, 6),
        "annual_vol": round(annual_vol, 6),
        "window": window,
    }


# ── 3. 最大回撤 ──────────────────────────────────────────────────────────────


def calculate_max_drawdown(prices: pd.Series) -> dict:
    """
    计算最大回撤。

    Parameters
    ----------
    prices : 价格序列（净值或收盘价）

    Returns
    -------
    dict: {max_drawdown, max_drawdown_pct, peak_date, trough_date}
    """
    clean = prices.dropna()
    if len(clean) < 2:
        return {
            "max_drawdown": 0.0,
            "max_drawdown_pct": 0.0,
            "peak_date": None,
            "trough_date": None,
        }

    # 滚动累计最大值
    rolling_max = clean.cummax()
    drawdown = clean - rolling_max
    drawdown_pct = drawdown / rolling_max

    # 最大回撤点
    idx_min = drawdown_pct.idxmin()
    max_dd = float(drawdown_pct.min())

    # 找回撤起点（波峰）
    peak_idx = clean.loc[:idx_min].idxmax() if hasattr(clean.loc[:idx_min], 'idxmax') else clean[:idx_min].idxmax()

    return {
        "max_drawdown": round(float(drawdown.min()), 4),
        "max_drawdown_pct": round(max_dd * 100, 4),
        "peak_date": str(peak_idx)[:19] if peak_idx is not None else None,
        "trough_date": str(idx_min)[:19] if idx_min is not None else None,
    }


# ── 4. 相关性矩阵 ────────────────────────────────────────────────────────────


def calculate_correlation_matrix(
    returns_df: pd.DataFrame,
    method: str = "pearson",
) -> dict:
    """
    计算多资产相关性矩阵。

    Parameters
    ----------
    returns_df : 收益率 DataFrame，列为资产名
    method : "pearson" | "spearman" | "kendall"

    Returns
    -------
    dict: {matrix, labels, method}
    """
    # 删除全 NaN 的列
    valid_cols = returns_df.dropna(axis=1, how="all").columns.tolist()
    if len(valid_cols) < 2:
        return {
            "matrix": [[1.0]],
            "labels": valid_cols,
            "method": method,
        }

    df = returns_df[valid_cols].dropna()
    if len(df) < 5:
        return {
            "matrix": [[1.0] * len(valid_cols)] * len(valid_cols),
            "labels": valid_cols,
            "method": method,
        }

    corr = df.corr(method=method)
    # 转换为 list[list[float]]
    matrix = corr.round(4).values.tolist()

    return {
        "matrix": matrix,
        "labels": corr.columns.tolist(),
        "method": method,
    }


# ── 5. 信用评分（Altman Z-Score） ────────────────────────────────────────────


def calculate_credit_score(financials: dict) -> dict:
    """
    Altman Z-Score 信用风险评分。

    Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5

    其中:
        X1 = 营运资本 / 总资产
        X2 = 留存收益 / 总资产
        X3 = EBIT / 总资产
        X4 = 市值 / 总负债
        X5 = 销售额 / 总资产

    判断区间:
        Z > 2.99 : 安全区 (Safe)
        1.81 < Z ≤ 2.99 : 灰色区 (Grey)
        Z ≤ 1.81 : 困境区 (Distress)

    Parameters
    ----------
    financials : dict with keys:
        working_capital, total_assets, retained_earnings,
        ebit, market_value_equity, total_liabilities, sales

    Returns
    -------
    dict: {z_score, zone, components}
    """
    ta = _to_float(financials.get("total_assets", 0))
    if ta == 0:
        return {"z_score": 0.0, "zone": "distress", "components": {}, "error": "total_assets 不能为 0"}

    wc = _to_float(financials.get("working_capital", 0))
    re_val = _to_float(financials.get("retained_earnings", 0))
    ebit = _to_float(financials.get("ebit", 0))
    mve = _to_float(financials.get("market_value_equity", 0))
    tl = _to_float(financials.get("total_liabilities", 1))  # avoid div by 0
    sales = _to_float(financials.get("sales", 0))

    x1 = wc / ta
    x2 = re_val / ta
    x3 = ebit / ta
    x4 = mve / tl if tl > 0 else 0.0
    x5 = sales / ta

    z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5

    if z > 2.99:
        zone = "safe"
    elif z > 1.81:
        zone = "grey"
    else:
        zone = "distress"

    return {
        "z_score": round(z, 4),
        "zone": zone,
        "components": {
            "X1_working_capital_ratio": round(x1, 4),
            "X2_retained_earnings_ratio": round(x2, 4),
            "X3_ebit_ratio": round(x3, 4),
            "X4_market_to_liability": round(x4, 4),
            "X5_sales_ratio": round(x5, 4),
        },
    }


def calculate_credit_score_from_df(df: pd.DataFrame) -> dict:
    """
    尝试从 DataFrame 自动识别财务报表列名，计算 Z-Score。

    列名匹配规则（大小写不敏感）：
        working_capital → working capital, current assets - current liabilities
        total_assets → total assets, 总资产
        retained_earnings → retained earnings, 留存收益
        ebit → ebit, operating income
        market_value_equity → market cap, market value
        total_liabilities → total liabilities, 总负债
        sales → sales, revenue, 营业收入
    """
    col_map = {}
    col_lower = {c.lower().strip(): c for c in df.columns}

    keywords = {
        "working_capital": ["working capital", "working_capital", "营运资本", "workingcapital"],
        "total_assets": ["total assets", "total_assets", "总资产", "totalassets"],
        "retained_earnings": ["retained earnings", "retained_earnings", "留存收益"],
        "ebit": ["ebit", "operating income", "operating_income", "息税前利润"],
        "market_value_equity": ["market cap", "market_cap", "market value", "market_value_equity", "市值"],
        "total_liabilities": ["total liabilities", "total_liabilities", "总负债"],
        "sales": ["sales", "revenue", "revenues", "营业收入", "total revenue"],
    }

    for key, candidates in keywords.items():
        for cand in candidates:
            for col_low, col_orig in col_lower.items():
                if cand in col_low:
                    col_map[key] = col_orig
                    break
            if key in col_map:
                break

    # 如果全部未匹配，返回错误
    if len(col_map) < 5:
        return {
            "z_score": 0.0,
            "zone": "distress",
            "components": {},
            "error": f"无法自动识别足够列名，已匹配: {list(col_map.keys())}",
        }

    # 取第一行数据
    row = df.iloc[0]
    financials = {key: row[col] for key, col in col_map.items()}
    return calculate_credit_score(financials)


# ── 6. 异常检测 ──────────────────────────────────────────────────────────────


def detect_anomalies(
    df: pd.DataFrame,
    contamination: float = 0.1,
    random_state: int = 42,
) -> dict:
    """
    使用 Isolation Forest 检测异常行。

    Fallback: 如果 sklearn 未安装，使用 Z-score 3σ 法。

    Parameters
    ----------
    df : 输入 DataFrame（仅数值列会被使用）
    contamination : 预期异常比例（默认 10%）
    random_state : 随机种子

    Returns
    -------
    dict: {n_anomalies, anomaly_pct, labels, scores, top_anomaly_indices, method}
    """
    numeric_df = df.select_dtypes(include=[np.number]).dropna()

    if numeric_df.empty or numeric_df.shape[0] < 10:
        return {
            "n_anomalies": 0,
            "anomaly_pct": 0.0,
            "labels": [1] * len(df),
            "scores": [0.0] * len(df),
            "top_anomaly_indices": [],
            "method": "none",
        }

    X = numeric_df.values

    # ── 尝试 sklearn Isolation Forest ──────────────────────────────────────
    try:
        from sklearn.ensemble import IsolationForest

        model = IsolationForest(
            contamination=contamination,
            random_state=random_state,
            n_estimators=100,
        )
        labels = model.fit_predict(X)  # 1 = normal, -1 = anomaly
        scores = model.decision_function(X)

        n_anomalies = int((labels == -1).sum())
        anomaly_indices = [int(i) for i in np.where(labels == -1)[0][:10]]

        return {
            "n_anomalies": n_anomalies,
            "anomaly_pct": round(n_anomalies / len(labels) * 100, 2),
            "labels": labels.tolist(),
            "scores": [round(float(s), 4) for s in scores],
            "top_anomaly_indices": anomaly_indices,
            "method": "isolation_forest",
        }

    except ImportError:
        pass

    # ── Fallback: Z-score 3σ 法（scipy → numpy 降级） ──────────────
    try:
        from scipy import stats as _sp_stats
        z_scores = np.abs(_sp_stats.zscore(X, nan_policy="omit"))
    except ImportError:
        # scipy 不可用时使用纯 numpy 实现
        z_scores = np.abs((X - np.mean(X, axis=0)) / np.std(X, axis=0, ddof=1))
    # 用每行的最大绝对 z-score
    max_z = np.nanmax(z_scores, axis=1)
    labels = np.where(max_z > 3, -1, 1)

    n_anomalies = int((labels == -1).sum())
    anomaly_indices = [int(i) for i in np.where(labels == -1)[0][:10]]

    return {
        "n_anomalies": n_anomalies,
        "anomaly_pct": round(n_anomalies / len(labels) * 100, 2),
        "labels": labels.tolist(),
        "scores": [round(float(s), 4) for s in max_z],
        "top_anomaly_indices": anomaly_indices,
        "method": "zscore_3sigma",
    }
