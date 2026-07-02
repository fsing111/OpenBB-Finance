"""
轻量级 OpenBB 风格包装器
=======================
不依赖 OpenBB Router/Command 完整抽象，提供两个纯函数：
- pipeline(df, config) → 清洗 DataFrame
- collect(symbol, provider, ...) → 从 OpenBB 获取金融数据

所有 OpenBB 导入均为延迟加载，平台其余部分不依赖 OpenBB 安装。
"""

from pathlib import Path
from typing import Callable, Optional

import pandas as pd

from app.services.cleaning_engine import clean_dataframe
from app.services.cleaning_service import compute_quality_score

# ── 金融数据默认清洗配置 ──────────────────────────────────────────────────────
FINANCIAL_DEFAULT_CONFIG: dict = {
    "numeric_strategy": "median",
    "categorical_strategy": "mode",
    "outlier_method": "cap",
    "iqr_multiplier": 1.5,
    "enable_masking": False,
}


def pipeline(
    df: pd.DataFrame,
    config: Optional[dict] = None,
    progress_callback: Optional[Callable] = None,
) -> tuple[pd.DataFrame, dict]:
    """
    清洗金融 DataFrame，返回 (cleaned_df, report)。

    Parameters
    ----------
    df : pd.DataFrame
        待清洗的原始数据
    config : dict, optional
        清洗配置覆盖项，合并到 FINANCIAL_DEFAULT_CONFIG
    progress_callback : callable(step, total, step_name), optional
        进度回调函数

    Returns
    -------
    (cleaned_df, report) : tuple
        cleaned_df - 清洗后的 DataFrame
        report - 完整操作报告（含质量评分）
    """
    merged_config = {**FINANCIAL_DEFAULT_CONFIG, **(config or {})}

    cleaned_df, report = clean_dataframe(
        df,
        numeric_strategy=merged_config.get("numeric_strategy", "median"),
        categorical_strategy=merged_config.get("categorical_strategy", "mode"),
        outlier_method=merged_config.get("outlier_method", "cap"),
        iqr_multiplier=merged_config.get("iqr_multiplier", 1.5),
        progress_callback=progress_callback,
        enable_masking=merged_config.get("enable_masking", False),
    )

    # 附加质量评分
    quality_score = compute_quality_score(cleaned_df, report)
    report["quality_score"] = quality_score

    return cleaned_df, report


def collect(
    symbol: str,
    provider: str = "yfinance",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    **provider_kwargs,
) -> pd.DataFrame:
    """
    从 OpenBB Provider 采集金融数据，返回 DataFrame。

    Parameters
    ----------
    symbol : str
        股票代码（如 "AAPL"、"600519.SS"）
    provider : str
        OpenBB Provider 名称（"yfinance"、"fmp"、"fred" 等）
    start_date : str, optional
        起始日期 "YYYY-MM-DD"
    end_date : str, optional
        终止日期 "YYYY-MM-DD"

    Returns
    -------
    pd.DataFrame
        金融历史价格数据

    Raises
    ------
    ImportError
        当 OpenBB 平台未安装时
    """
    import sys

    from app.config import get_settings

    settings = get_settings()

    # ── 添加 OpenBB 路径 ───────────────────────────────────────────────────
    obb_path = Path(settings.OPENBB_LOCAL_PATH).resolve()
    parent_path = str(obb_path.parent) if obb_path.is_dir() else str(obb_path)
    if parent_path not in sys.path:
        sys.path.insert(0, parent_path)

    try:
        # 延迟导入 OpenBB（仅当函数被调用时）
        from openbb import obb  # type: ignore[import-untyped]
    except ImportError:
        raise ImportError(
            "OpenBB 平台未找到。请确认:\n"
            f"  1. OpenBB 路径正确: {parent_path}\n"
            "  2. 已安装 openbb-platform 及其依赖\n"
            "  3. 或修改 .env 中的 OPENBB_LOCAL_PATH"
        )

    # ── 获取历史价格数据 ──────────────────────────────────────────────────
    # OpenBB 4.x API: obb.equity.price.historical(...)
    # 中国 A 股也支持（通过 yfinance: "600519.SS"）
    try:
        data = obb.equity.price.historical(
            symbol=symbol,
            provider=provider,
            start_date=start_date,
            end_date=end_date,
        )
        df = data.to_df()
        if df is None or df.empty:
            raise ValueError(f"OpenBB 返回空数据: {symbol} (provider={provider})")
        return df
    except AttributeError:
        raise NotImplementedError(
            f"Provider '{provider}' 或 API 端点不可用。"
            "请确认 openbb-yfinance / openbb-fred 已安装。"
        )
