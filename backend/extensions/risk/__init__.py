"""
OpenBB Risk Extension — 轻量金融风控评估包装器

Usage:
    from extensions.risk import calculate_var, calculate_volatility, assess_risk

    var_result = calculate_var(returns, confidence=0.99)
    risk_report = assess_risk(prices_df, returns_df)
"""

from extensions.risk.wrapper import (
    assess_risk,
    calculate_correlation_matrix,
    calculate_credit_score,
    calculate_max_drawdown,
    calculate_var,
    calculate_volatility,
    detect_anomalies,
)

__all__ = [
    "calculate_var",
    "calculate_volatility",
    "calculate_max_drawdown",
    "calculate_correlation_matrix",
    "calculate_credit_score",
    "detect_anomalies",
    "assess_risk",
]
