"""
OpenBB Cleaning Extension — 轻量级金融数据清洗包装器。

使用方式:
    import pandas as pd
    from extensions.cleaning import pipeline, collect

    # 清洗任意 DataFrame
    df = pd.read_csv("my_financial_data.csv")
    cleaned, report = pipeline(df, config={"outlier_method": "cap"})

    # 从 OpenBB Provider 采集并清洗
    df = collect("AAPL", provider="yfinance", start_date="2024-01-01")
    cleaned, report = pipeline(df)
"""

from extensions.cleaning.wrapper import collect, pipeline

__all__ = ["pipeline", "collect"]
