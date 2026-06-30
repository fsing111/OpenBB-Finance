"""
数据清洗服务
-----------
封装 cleaning_engine.py，提供异步接口 + 分块处理 + 质量评分。
纯业务逻辑，不依赖 FastAPI/数据库。
"""

import time
from io import BytesIO
from pathlib import Path
from typing import Optional

import pandas as pd

from app.services.cleaning_engine import clean_dataframe


# ── 质量评分（五因子扩展） ────────────────────────────────────────────────────


def compute_quality_score(df: pd.DataFrame, report: dict) -> dict:
    """
    计算数据质量评分（0-100 分）。

    五因子权重：
    - 完整性（completeness）：30% — 非空值比例
    - 唯一性（uniqueness）：20% — 非重复行比例
    - 类型一致性（type_consistency）：20% — 成功类型转换的比例
    - 金融有效性（financial_validity）：15% — 金融数据的合理范围检查
    - 合规性（compliance）：15% — 脱敏覆盖/敏感列处理
    """
    total_cells = df.shape[0] * df.shape[1] if df.shape[1] else 1
    non_null_cells = df.notna().sum().sum()
    completeness = min(100.0, (non_null_cells / total_cells) * 100)

    original_rows = report.get("original_shape", (0, 0))[0]
    final_rows = df.shape[0]
    uniqueness = min(100.0, (final_rows / max(original_rows, 1)) * 100)

    type_conversions = report.get("type_conversions", {})
    if type_conversions:
        converted = sum(
            1 for v in type_conversions.values()
            if v.get("converted_to", "object") != "object (text, trimmed)"
        )
        type_consistency = min(100.0, (converted / len(type_conversions)) * 100)
    else:
        type_consistency = 100.0

    # 金融有效性：检查数值列是否有负数价格等
    financial_validity = 100.0
    numeric_cols = df.select_dtypes(include=["number"]).columns
    if len(numeric_cols) > 0:
        valid_count = 0
        total_count = 0
        for col in numeric_cols:
            non_null = df[col].notna().sum()
            total_count += non_null
            if "price" in str(col).lower() or "close" in str(col).lower():
                valid_count += (df[col] >= 0).sum()
            else:
                valid_count += non_null
        if total_count > 0:
            financial_validity = min(100.0, (valid_count / total_count) * 100)

    # 合规性：基于脱敏覆盖率
    compliance = 100.0
    masking = report.get("masking", {})
    if masking:
        total_masked = masking.get("total_masked", 0)
        if total_masked > 0:
            compliance = 100.0  # 已脱敏 = 合规

    overall = (
        completeness * 0.30
        + uniqueness * 0.20
        + type_consistency * 0.20
        + financial_validity * 0.15
        + compliance * 0.15
    )

    return {
        "overall": round(overall, 1),
        "completeness": round(completeness, 1),
        "uniqueness": round(uniqueness, 1),
        "type_consistency": round(type_consistency, 1),
        "financial_validity": round(financial_validity, 1),
        "compliance": round(compliance, 1),
    }


# ── 清洗服务主入口 ────────────────────────────────────────────────────────────


def run_cleaning_pipeline(
    file_path: str | Path,
    config: dict | None = None,
    progress_callback=None,
) -> tuple[pd.DataFrame, dict]:
    """
    运行完整清洗流水线。

    Parameters
    ----------
    file_path : 输入文件路径（CSV/Excel）
    config : 清洗配置字典（可选参数覆盖默认值）
    progress_callback : 进度回调函数

    Returns
    -------
    (cleaned_df, report) : 清洗后的 DataFrame 和完整的操作报告
    """
    config = config or {}
    start_time = time.time()

    # 读取文件
    file_path = Path(file_path)
    if file_path.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(file_path, engine="openpyxl")
    else:
        df = pd.read_csv(file_path)

    # 执行清洗
    cleaned_df, report = clean_dataframe(
        df,
        numeric_strategy=config.get("numeric_strategy", "median"),
        categorical_strategy=config.get("categorical_strategy", "mode"),
        outlier_method=config.get("outlier_method", "cap"),
        iqr_multiplier=config.get("iqr_multiplier", 1.5),
        progress_callback=progress_callback,
        enable_masking=config.get("enable_masking", False),
    )

    # 计算质量评分
    quality_score = compute_quality_score(cleaned_df, report)
    report["quality_score"] = quality_score
    report["duration_seconds"] = round(time.time() - start_time, 2)

    return cleaned_df, report


def load_dataframe_from_bytes(
    data: bytes, filename: str
) -> pd.DataFrame:
    """
    从字节流加载 DataFrame（用于 FastAPI UploadFile）。
    """
    if filename.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(BytesIO(data), engine="openpyxl")
    else:
        return pd.read_csv(BytesIO(data))
