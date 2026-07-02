"""
金融风控 API
-----------
GET   /api/v1/risk/assess?symbol=AAPL&confidence=0.95  — 综合风险评估
POST  /api/v1/risk/credit-score                         — Altman Z-Score 信用评分
GET   /api/v1/risk/anomalies?symbol=AAPL                — 异常检测
"""

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.user import User
from app.schemas.risk import CreditScoreRequest
from app.services.analysis_service import get_historical_prices
from app.services.auth_service import get_current_user_optional
from app.services.mock_data import generate_mock_financials
from app.services.risk_service import (
    calculate_correlation_matrix,
    calculate_credit_score,
    calculate_max_drawdown,
    calculate_var,
    calculate_volatility,
    detect_anomalies,
)

# ── 启动时预热导入 ─────────────────────────────────────────────────────
try:
    import scipy  # noqa: F401
    logger = logging.getLogger(__name__)
    logger.info("scipy 可用")
except ImportError:
    logger = logging.getLogger(__name__)
    logger.warning("scipy 不可用，部分 VaR 方法将使用 numpy 降级方案")
except Exception:
    logger = logging.getLogger(__name__)
    logger.warning("scipy 加载异常，将使用 numpy 降级方案")

router = APIRouter(prefix="/risk")


@router.get("/assess")
async def assess_risk(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    confidence: float = Query(default=0.95, ge=0.9, le=0.999, description="VaR 置信水平"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    综合风险评估。

    一次请求返回 VaR、波动率、最大回撤、异常检测等全部指标。
    数据优先从 OpenBB 拉取，不可用时自动降级到 mock。未登录用户可访问。
    """
    try:
        # 获取价格数据
        prices = get_historical_prices(symbol)

        close_col = "close" if "close" in prices.columns else next(
            (c for c in prices.columns if c.lower() == "close"), None
        )
        if close_col is None:
            raise ValueError("无法识别 'close' 列")

        close_prices = prices[close_col]
        returns = close_prices.pct_change().dropna()

        # 计算各指标
        var_result = calculate_var(returns, confidence)
        vol_result = calculate_volatility(returns)
        mdd_result = calculate_max_drawdown(close_prices)
        anomaly_result = detect_anomalies(prices.select_dtypes(include=["number"]))

        # 多资产相关性（用 mock 多资产数据）
        from app.services.mock_data import generate_multi_asset_returns
        multi_ret = generate_multi_asset_returns()
        corr_result = calculate_correlation_matrix(multi_ret)

        # 信用评分（用 mock 财务数据）
        financials = generate_mock_financials(symbol)
        credit_result = calculate_credit_score(financials)

        return {
            "symbol": symbol,
            "var": var_result,
            "volatility": vol_result,
            "max_drawdown": mdd_result,
            "correlation": corr_result,
            "credit_score": credit_result,
            "anomalies": anomaly_result,
            "assessed_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        logger.exception("风险评估失败: symbol=%s, confidence=%s", symbol, confidence)
        raise HTTPException(status_code=500, detail=f"风险评估失败: {exc}")


@router.post("/credit-score")
async def get_credit_score(
    body: CreditScoreRequest,
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    Altman Z-Score 信用风险评分。

    输入财务报表关键数据，返回 Z-Score 和风险区间判断。未登录用户可访问。
    """
    try:
        financials = body.model_dump()
        result = calculate_credit_score(financials)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"信用评分计算失败: {exc}")


@router.get("/anomalies")
async def get_anomalies(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    contamination: float = Query(default=0.1, ge=0.01, le=0.5, description="预期异常比例"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    异常价格点检测。

    使用 Isolation Forest（sklearn）或 Z-score 3σ 法识别异常。未登录用户可访问。
    """
    try:
        prices = get_historical_prices(symbol)
        result = detect_anomalies(prices.select_dtypes(include=["number"]), contamination=contamination)
        return {"symbol": symbol, **result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"异常检测失败: {exc}")

# ── 启动时预热导入 ─────────────────────────────────────
try:
    import scipy  # noqa: F401
    logger = logging.getLogger(__name__)
    logger.info("scipy 可用 — 所有 VaR 方法正常")
except ImportError:
    logger = logging.getLogger(__name__)
    logger.warning("scipy 未安装，部分 VaR 方法将使用 numpy 降级方案")
except Exception:
    logger = logging.getLogger(__name__)
    logger.warning("scipy 加载异常，将使用 numpy 降级方案")

router = APIRouter(prefix="/risk")


@router.get("/assess")
async def assess_risk(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    confidence: float = Query(default=0.95, ge=0.9, le=0.999, description="VaR 置信水平"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    综合风险评估。

    一次请求返回 VaR、波动率、最大回撤、异常检测等全部指标。
    数据优先从 OpenBB 拉取，不可用时自动降级到 mock。未登录用户可访问。
    """
    try:
        # 获取价格数据
        prices = get_historical_prices(symbol)

        close_col = "close" if "close" in prices.columns else next(
            (c for c in prices.columns if c.lower() == "close"), None
        )
        if close_col is None:
            raise ValueError("无法识别 'close' 列")

        close_prices = prices[close_col]
        returns = close_prices.pct_change().dropna()

        # 计算各指标
        var_result = calculate_var(returns, confidence)
        vol_result = calculate_volatility(returns)
        mdd_result = calculate_max_drawdown(close_prices)
        anomaly_result = detect_anomalies(prices.select_dtypes(include=["number"]))

        # 多资产相关性（用 mock 多资产数据）
        from app.services.mock_data import generate_multi_asset_returns
        multi_ret = generate_multi_asset_returns()
        corr_result = calculate_correlation_matrix(multi_ret)

        # 信用评分（用 mock 财务数据）
        financials = generate_mock_financials(symbol)
        credit_result = calculate_credit_score(financials)

        return {
            "symbol": symbol,
            "var": var_result,
            "volatility": vol_result,
            "max_drawdown": mdd_result,
            "correlation": corr_result,
            "credit_score": credit_result,
            "anomalies": anomaly_result,
            "assessed_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        logger.exception("风险评估失败: symbol=%s, confidence=%s", symbol, confidence)
        raise HTTPException(status_code=500, detail=f"风险评估失败: {exc}")


@router.post("/credit-score")
async def get_credit_score(
    body: CreditScoreRequest,
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    Altman Z-Score 信用风险评分。

    输入财务报表关键数据，返回 Z-Score 和风险区间判断。未登录用户可访问。
    """
    try:
        financials = body.model_dump()
        result = calculate_credit_score(financials)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"信用评分计算失败: {exc}")


@router.get("/anomalies")
async def get_anomalies(
    symbol: str = Query(..., min_length=1, max_length=20, description="股票代码"),
    contamination: float = Query(default=0.1, ge=0.01, le=0.5, description="预期异常比例"),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    异常价格点检测。

    使用 Isolation Forest（sklearn）或 Z-score 3σ 法识别异常。未登录用户可访问。
    """
    try:
        prices = get_historical_prices(symbol)
        result = detect_anomalies(prices.select_dtypes(include=["number"]), contamination=contamination)
        return {"symbol": symbol, **result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"异常检测失败: {exc}")
