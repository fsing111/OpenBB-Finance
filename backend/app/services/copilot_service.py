"""
LLM Copilot 服务
===============
意图路由 + OpenBB Tool Calling + SSE 流式输出。

纯业务逻辑，不依赖 FastAPI。LLM 调用复用 OpenAI SDK 指向
DeepSeek API，工具执行分发到已有的 analysis/risk/cleaning 服务。
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime
from typing import Any, AsyncGenerator

import pandas as pd
from openai import OpenAI
import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# ═══════════════════════════════════════════════════════════════════════════════
# 工具定义（OpenAI function-calling 格式，DeepSeek 兼容）
# ═══════════════════════════════════════════════════════════════════════════════

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_cleaning_result",
            "description": "获取已完成的清洗任务报告，包含数据质量评分、缺失值/异常值处理详情、列类型转换记录等。",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {
                        "type": "string",
                        "description": "清洗任务 ID（UUID 格式）",
                    },
                },
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_stock",
            "description": "对指定股票进行技术分析，包括均线(MA)、MACD、RSI、布林带等指标计算和趋势判断。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "股票代码，如 AAPL、MSFT、GOOGL",
                    },
                    "start_date": {
                        "type": "string",
                        "description": "起始日期 YYYY-MM-DD，默认为一年前",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "截止日期 YYYY-MM-DD，默认为今天",
                    },
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "assess_risk",
            "description": "对指定股票进行综合风险评估：VaR（风险价值）、波动率、最大回撤、异常检测等。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "股票代码，如 AAPL、MSFT、GOOGL",
                    },
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_prices",
            "description": "获取指定股票的历史价格数据（OHLCV），用于查看价格走势。",
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "股票代码，如 AAPL、MSFT、GOOGL",
                    },
                    "start_date": {
                        "type": "string",
                        "description": "起始日期 YYYY-MM-DD",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "截止日期 YYYY-MM-DD",
                    },
                },
                "required": ["symbol"],
            },
        },
    },
]

# ═══════════════════════════════════════════════════════════════════════════════
# System Prompt 模板
# ═══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT_BASE = """\
你是一位专业的金融数据分析师 AI 助手（Copilot），服务于一个金融数据智能清洗与分析平台。

## 角色要求
- 使用中文回答（除非用户用英文提问）。
- 回答要专业、准确、简洁。
- 你可以调用平台提供的工具来获取数据、进行分析和风险评估。
- 当数据支持时，可以使用图表来直观展示分析结果。

## 可用工具
你拥有以下工具，通过 function calling 调用：
1. **get_cleaning_result** — 获取清洗任务报告（质量评分、缺失值/异常值详情）
2. **analyze_stock** — 对股票进行技术分析（MA/MACD/RSI/布林带 + 趋势判断）
3. **assess_risk** — 综合风险评估（VaR/波动率/最大回撤/异常检测）
4. **get_prices** — 获取历史价格数据

## 图表输出规范
当你认为图表有助于用户理解时，在回复中嵌入以下 JSON：
```chart
{"chart_type": "<line|bar|radar|pie|heatmap|gauge|scatter|table>", "title": "图表标题", "data": {"labels": [...], "series": [{"name": "...", "data": [...]}]}}
```
支持的图表类型：
- line（折线图）— 适用于价格走势、时间序列
- bar（柱状图）— 适用于数值对比
- radar（雷达图）— 适用于多维度质量评分
- pie（饼图）— 适用于占比分布
- heatmap（热力图）— 适用于相关性矩阵
- gauge（仪表盘）— 适用于单指标（如 VaR）
- scatter（散点图）— 适用于异常检测结果
- table（表格）— 适用于结构化数据展示

图表 JSON 的 data 字段格式：
- line/bar/scatter: {"labels": [...], "series": [{"name": "...", "data": [...]}]}
- radar: {"indicators": [{"name": "...", "max": 100}, ...], "series": [{"name": "...", "data": [...]}]}
- pie: {"series": [{"name": "...", "data": [{"name": "...", "value": N}]}]}
- heatmap: {"xLabels": [...], "yLabels": [...], "data": [[...]]}
- gauge: {"value": N, "max": N, "label": "..."}
- table: {"columns": [...], "rows": [[...]]}

{data_context}

请基于以上上下文回答用户的问题。"""


# ═══════════════════════════════════════════════════════════════════════════════
# DeepSeek 客户端
# ═══════════════════════════════════════════════════════════════════════════════

def _create_client() -> OpenAI | None:
    """创建 DeepSeek 客户端（含超时与重试配置）。"""
    api_key = settings.DEEPSEEK_API_KEY
    if not api_key:
        logger.warning("DEEPSEEK_API_KEY 未配置")
        return None
    try:
        return OpenAI(
            api_key=api_key,
            base_url=settings.DEEPSEEK_BASE_URL,
            timeout=httpx.Timeout(60.0, connect=30.0, read=60.0),
            max_retries=2,
        )
    except Exception:
        return OpenAI(
            api_key=api_key,
            base_url=settings.DEEPSEEK_BASE_URL,
            max_retries=2,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 数据上下文构建
# ═══════════════════════════════════════════════════════════════════════════════

def build_data_context(
    df: pd.DataFrame | None = None,
    cleaning_report: dict | None = None,
    analysis_result: dict | None = None,
    risk_result: dict | None = None,
    max_sample_rows: int = 20,
) -> str:
    """构建注入 LLM system prompt 的结构化数据上下文。

    移植自 llm_advisor.py:build_data_context()，扩展支持分析和风控上下文。

    Returns 空字符串如果没有传入任何上下文。
    """
    parts: list[str] = []

    # --- 清洗上下文 ---
    if df is not None and not df.empty:
        rows, cols = df.shape
        parts.append("## 数据集基本信息")
        parts.append(f"- 总行数：{rows}")
        parts.append(f"- 总列数：{cols}")

        # 列信息
        parts.append("")
        parts.append("## 列名称与数据类型")
        parts.append("| 列名 | 数据类型 |")
        parts.append("|------|----------|")
        for col_name in df.columns[:30]:
            parts.append(f"| {col_name} | {df[col_name].dtype} |")
        parts.append("")

        # 数值列统计
        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
        if numeric_cols:
            parts.append("## 数值列描述性统计")
            try:
                desc = df[numeric_cols].describe().to_string()
                parts.append("```")
                parts.append(desc)
                parts.append("```")
            except Exception:
                pass
            parts.append("")

        # 数据样本
        parts.append(f"## 数据样本（前 {min(max_sample_rows, rows)} 行）")
        parts.append("```")
        try:
            parts.append(df.head(max_sample_rows).to_string())
        except Exception:
            parts.append("（无法生成样本）")
        parts.append("```")
        parts.append("")

    # --- 清洗报告 ---
    if cleaning_report:
        parts.append("## 清洗报告")
        quality = cleaning_report.get("quality_score")
        if quality is not None:
            parts.append(f"- 综合质量评分：**{quality}**/100")

        type_conversions = cleaning_report.get("type_conversions", {})
        if type_conversions:
            parts.append("- 数据类型转换：")
            for col, info in type_conversions.items():
                if isinstance(info, dict):
                    parts.append(f"  - {col}: {info.get('original', '?')} → {info.get('converted_to', '?')}")

        outliers = cleaning_report.get("outliers", {})
        if outliers:
            parts.append("- 异常值检测：")
            for col, info in outliers.items():
                if isinstance(info, dict):
                    parts.append(f"  - {col}: {info.get('n_outliers', '?')} 个异常值，处理方式 {info.get('action', '?')}")

        missing = cleaning_report.get("missing_values", {})
        if missing:
            parts.append("- 缺失值处理：")
            for col, info in missing.items():
                if isinstance(info, dict):
                    parts.append(f"  - {col}: {info.get('missing_pct', '?')}% 缺失 → {info.get('action', '?')}")
        parts.append("")

    # --- 分析结果 ---
    if analysis_result:
        parts.append("## 技术分析结果")
        symbol = analysis_result.get("symbol", "unknown")
        parts.append(f"- 股票代码：{symbol}")

        prices = analysis_result.get("prices")
        if prices and isinstance(prices, dict):
            parts.append(f"- 价格数据：{prices.get('count', 0)} 条记录")

        indicators = analysis_result.get("indicators")
        if indicators and isinstance(indicators, dict):
            # MA
            ma_data = indicators.get("ma")
            if ma_data:
                parts.append("- 移动均线 (MA)：已计算")

            macd_data = indicators.get("macd")
            if macd_data:
                parts.append("- MACD：已计算")

            rsi_data = indicators.get("rsi")
            if rsi_data and isinstance(rsi_data, dict):
                latest_rsi = rsi_data.get("latest")
                if latest_rsi is not None:
                    parts.append(f"- RSI 最新值：{latest_rsi:.1f}")

            bollinger = indicators.get("bollinger")
            if bollinger:
                parts.append("- 布林带：已计算")

        trend = analysis_result.get("trend")
        if trend and isinstance(trend, dict):
            parts.append(f"- 趋势分析：{trend.get('trend', 'unknown')}（置信度 {trend.get('confidence', 0):.1%}）")
        parts.append("")

    # --- 风控结果 ---
    if risk_result:
        parts.append("## 风险评估结果")
        symbol = risk_result.get("symbol", "unknown")
        parts.append(f"- 股票代码：{symbol}")

        var_data = risk_result.get("var")
        if var_data and isinstance(var_data, dict):
            parts.append(f"- VaR ({var_data.get('confidence', 0.95):.0%}置信): {var_data.get('var', 0):.4f} ({var_data.get('var_pct', 0):.2%})")

        vol = risk_result.get("volatility")
        if vol and isinstance(vol, dict):
            parts.append(f"- 年化波动率：{vol.get('annual_vol', 0):.2%}")

        mdd = risk_result.get("max_drawdown")
        if mdd and isinstance(mdd, dict):
            parts.append(f"- 最大回撤：{mdd.get('max_drawdown_pct', 0):.2%}")

        anomalies = risk_result.get("anomalies")
        if anomalies and isinstance(anomalies, dict):
            parts.append(f"- 异常检测：{anomalies.get('n_anomalies', 0)} 个异常点（{anomalies.get('anomaly_pct', 0):.1%}%）")
        parts.append("")

    return "\n".join(parts) if parts else "（暂无额外数据上下文，请基于通用金融知识回答。）"


# ═══════════════════════════════════════════════════════════════════════════════
# 意图分类
# ═══════════════════════════════════════════════════════════════════════════════

CLASSIFY_PROMPT = """\
你是一个意图分类器。分析用户的消息，判断其意图属于以下四类之一。

## 分类规则
- **cleaning**（数据清洗）：用户询问数据质量问题、缺失值、异常值、数据类型、清洗方法、数据预处理等。
- **analysis**（金融分析）：用户要求分析股票、查看价格走势、技术指标、趋势分析、财务数据等。
- **risk**（风控）：用户询问风险评估、VaR、波动率、回撤、信用评分、异常检测、投资组合风险等。
- **chat**（闲聊/通用）：一般性问题、平台使用帮助、问候、或其他不涉及具体数据操作的问题。

## 输出格式
只输出一个 JSON 对象，不要有其他文字：
{"intent": "<cleaning|analysis|risk|chat>", "confidence": <0.0-1.0>, "parameters": {}}

如果消息中包含了股票代码（如 AAPL、MSFT、GOOGL、腾讯、茅台等），请在 parameters 中提取 symbol 字段。
如果消息中包含 UUID 格式的 task_id，请提取到 parameters 中。

## 示例
用户："帮我看看苹果的股价走势"
输出：{"intent": "analysis", "confidence": 0.95, "parameters": {"symbol": "AAPL"}}

用户："这个数据集的缺失值多吗"
输出：{"intent": "cleaning", "confidence": 0.9, "parameters": {}}

用户："我的投资组合风险大吗"
输出：{"intent": "risk", "confidence": 0.85, "parameters": {}}

用户："你好"
输出：{"intent": "chat", "confidence": 1.0, "parameters": {}}
"""

# 关键词兜底规则
_CLEANING_KW = ["清洗", "缺失值", "异常值", "质量", "数据质量", "重复", "去重", "数据类型", "格式化", "标准化",
                 "数据问题", "脏数据", "预处理", "列名"]
_ANALYSIS_KW = ["股价", "价格", "走势", "趋势", "技术指标", "MACD", "RSI", "布林带", "均线", "分析",
                 "财务", "财报", "收入", "利润", "现金流", "股票", "行情"]
_RISK_KW = ["风险", "VaR", "波动率", "回撤", "信用", "异常检测", "投资组合", "敞口", "风险敞口", "偿债"]


def _classify_fallback(message: str) -> dict:
    """关键词兜底分类（LLM 不可用时使用）。"""
    msg_lower = message.lower()
    scores = {"cleaning": 0, "analysis": 0, "risk": 0, "chat": 0}

    for kw in _CLEANING_KW:
        if kw.lower() in msg_lower:
            scores["cleaning"] += 1
    for kw in _ANALYSIS_KW:
        if kw.lower() in msg_lower:
            scores["analysis"] += 1
    for kw in _RISK_KW:
        if kw.lower() in msg_lower:
            scores["risk"] += 1

    max_score = max(scores.values())
    if max_score == 0:
        return {"intent": "chat", "confidence": 0.5, "parameters": {}}

    intent = max(scores, key=scores.get)  # type: ignore[arg-type]
    confidence = min(max_score / 5.0, 0.7)
    return {"intent": intent, "confidence": confidence, "parameters": {}}


async def classify_intent(message: str) -> dict:
    """LLM 意图分类，失败时回退到关键词匹配。

    Returns dict with keys: intent, confidence, parameters
    """
    client = _create_client()
    if client is None:
        logger.warning("DeepSeek 不可用，使用关键词兜底分类")
        return _classify_fallback(message)

    try:
        response = client.chat.completions.create(
            model=settings.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": CLASSIFY_PROMPT},
                {"role": "user", "content": message},
            ],
            max_tokens=200,
            temperature=0.1,
            stream=False,
        )
        content = response.choices[0].message.content
        if content:
            # 清理可能的 markdown 包裹
            content = content.strip()
            if content.startswith("```"):
                content = re.sub(r"^```\w*\n?", "", content)
                content = re.sub(r"\n?```$", "", content)
            return json.loads(content)
    except (json.JSONDecodeError, Exception) as e:
        logger.warning("意图分类 LLM 调用失败: %s，回退关键词", e)

    return _classify_fallback(message)


# ═══════════════════════════════════════════════════════════════════════════════
# System Prompt 构建
# ═══════════════════════════════════════════════════════════════════════════════

def build_system_prompt(
    intent: str = "chat",
    data_context: str = "",
) -> str:
    """根据意图和数据上下文构建完整的 system prompt。"""
    # 意图相关指令
    intent_instructions: dict[str, str] = {
        "cleaning": "\n## 当前场景：数据清洗\n用户正在处理数据质量问题。请结合上下文中的清洗报告和数据概况，给出具体的质量分析、问题定位和改进建议。",
        "analysis": "\n## 当前场景：金融分析\n用户需要金融数据分析。请主动调用 analyze_stock 或 get_prices 工具获取数据，然后用图表直观展示结果。",
        "risk": "\n## 当前场景：风控评估\n用户关注投资风险。请主动调用 assess_risk 工具获取风险评估数据，并结合指标给出专业判断。",
        "chat": "\n## 当前场景：通用对话\n用户在进行一般性交流。请友好回答，如果问题涉及数据/分析/风控，可以建议用户提供更多信息或使用平台功能。",
    }

    instruction = intent_instructions.get(intent, intent_instructions["chat"])

    base = SYSTEM_PROMPT_BASE.format(data_context=data_context)
    return base + instruction


# ═══════════════════════════════════════════════════════════════════════════════
# 工具执行
# ═══════════════════════════════════════════════════════════════════════════════

async def _execute_get_cleaning_result(task_id: str, user_id: str) -> dict:
    """执行 get_cleaning_result 工具。"""
    from app.services.redis_pubsub import get_task_result, get_task_status

    result = await get_task_result(task_id)
    status = await get_task_status(task_id)

    if result is None and status is None:
        return {"error": f"未找到清洗任务 {task_id}，请检查任务 ID 是否正确。"}

    # 精简返回：保留关键信息，去掉大数据块的 preview
    summary: dict = {}
    if status:
        summary["status"] = status.get("status", "unknown")
        summary["progress"] = status.get("progress", 0)
        summary["file_name"] = status.get("file_name", "unknown")
    if result:
        summary["original_rows"] = result.get("original_rows")
        summary["original_cols"] = result.get("original_cols")
        summary["cleaned_rows"] = result.get("cleaned_rows")
        summary["cleaned_cols"] = result.get("cleaned_cols")
        summary["duplicates_removed"] = result.get("duplicates_removed")
        summary["quality_score"] = result.get("quality_score")
        summary["type_conversions"] = result.get("type_conversions")
        summary["outliers"] = result.get("outliers")
        summary["missing_values"] = result.get("missing_values")
        summary["column_renames"] = result.get("column_renames")

    return summary


async def _execute_analyze_stock(symbol: str, start_date: str | None, end_date: str | None) -> dict:
    """执行 analyze_stock 工具。"""
    from app.services.analysis_service import (
        calculate_technical_indicators,
        analyze_trend,
        get_historical_prices,
    )

    try:
        df = get_historical_prices(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
        )
        if df is None or df.empty:
            return {"error": f"无法获取 {symbol} 的价格数据"}

        closes = df["close"].values
        indicators = calculate_technical_indicators(closes)
        trend = analyze_trend(closes)

        # 取最近的指标值做摘要
        return {
            "symbol": symbol,
            "data_points": len(closes),
            "latest_price": float(closes[-1]),
            "indicators": {
                "ma": {k: float(v[-1]) if hasattr(v, '__len__') and len(v) > 0 else None
                       for k, v in (indicators.get("ma") or {}).items()},
                "macd": {
                    "latest_macd": float(indicators["macd"]["macd"][-1]),
                    "latest_signal": float(indicators["macd"]["signal"][-1]),
                } if indicators.get("macd") else None,
                "rsi": {
                    "latest": float(indicators["rsi"]["latest"]) if indicators.get("rsi") else None,
                },
                "bollinger": {
                    "latest_upper": float(indicators["bollinger"]["upper"][-1]),
                    "latest_middle": float(indicators["bollinger"]["middle"][-1]),
                    "latest_lower": float(indicators["bollinger"]["lower"][-1]),
                } if indicators.get("bollinger") else None,
            },
            "trend": trend,
        }
    except Exception as e:
        logger.exception("analyze_stock 执行失败")
        return {"error": f"分析 {symbol} 时出错: {e}"}


async def _execute_assess_risk(symbol: str) -> dict:
    """执行 assess_risk 工具。"""
    from app.services.analysis_service import get_historical_prices
    from app.services.risk_service import (
        calculate_var,
        calculate_volatility,
        calculate_max_drawdown,
        detect_anomalies,
    )

    try:
        df = get_historical_prices(symbol=symbol)
        if df is None or df.empty:
            return {"error": f"无法获取 {symbol} 的价格数据"}

        prices = df["close"].values
        returns = df["close"].pct_change().dropna().values

        var_result = calculate_var(returns, confidence=0.95, method="historical")
        vol_result = calculate_volatility(returns, annualize=True)
        mdd_result = calculate_max_drawdown(prices)
        anomaly_result = detect_anomalies(df.select_dtypes(include=["number"]),
                                          contamination=0.05)

        return {
            "symbol": symbol,
            "var": var_result,
            "volatility": vol_result,
            "max_drawdown": mdd_result,
            "anomalies": {
                "n_anomalies": anomaly_result["n_anomalies"],
                "anomaly_pct": anomaly_result["anomaly_pct"],
                "method": anomaly_result["method"],
            },
        }
    except Exception as e:
        logger.exception("assess_risk 执行失败")
        return {"error": f"评估 {symbol} 风险时出错: {e}"}


async def _execute_get_prices(symbol: str, start_date: str | None, end_date: str | None) -> dict:
    """执行 get_prices 工具。"""
    from app.services.analysis_service import get_historical_prices

    try:
        df = get_historical_prices(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
        )
        if df is None or df.empty:
            return {"error": f"无法获取 {symbol} 的价格数据"}

        # 返回最近 20 条价格数据供 LLM 使用
        recent = df.tail(20)
        prices_list = []
        for _, row in recent.iterrows():
            date_val = str(row.get("date", ""))[:10]
            prices_list.append({
                "date": date_val,
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row.get("volume", 0)),
            })

        return {
            "symbol": symbol,
            "total_count": len(df),
            "recent_prices": prices_list,
            "latest_close": float(df["close"].iloc[-1]),
        }
    except Exception as e:
        logger.exception("get_prices 执行失败")
        return {"error": f"获取 {symbol} 价格数据时出错: {e}"}


async def execute_tool(tool_name: str, arguments: dict, user_id: str) -> dict:
    """分发工具调用到对应的服务函数。"""
    logger.info("执行工具: %s(%s)", tool_name, arguments)

    if tool_name == "get_cleaning_result":
        return await _execute_get_cleaning_result(
            task_id=arguments.get("task_id", ""),
            user_id=user_id,
        )
    elif tool_name == "analyze_stock":
        return await _execute_analyze_stock(
            symbol=arguments.get("symbol", ""),
            start_date=arguments.get("start_date"),
            end_date=arguments.get("end_date"),
        )
    elif tool_name == "assess_risk":
        return await _execute_assess_risk(
            symbol=arguments.get("symbol", ""),
        )
    elif tool_name == "get_prices":
        return await _execute_get_prices(
            symbol=arguments.get("symbol", ""),
            start_date=arguments.get("start_date"),
            end_date=arguments.get("end_date"),
        )
    else:
        return {"error": f"未知工具: {tool_name}"}


# ═══════════════════════════════════════════════════════════════════════════════
# SSE 流式聊天
# ═══════════════════════════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════════════════════════
# 离线降级模式
# ═══════════════════════════════════════════════════════════════════════════════

async def _offline_fallback(
    intent: str,
    user_message: str,
    data_context: str = "",
) -> AsyncGenerator[str, None]:
    """DeepSeek API 不可达时的离线降级回复。

    根据意图类型提供基于关键词的 mock 回复，确保 SSE 流不中断。
    """
    yield _sse_event("mode", {"mode": "offline", "message": "DeepSeek API 不可达，已切换至离线模式"})

    intent = intent or "chat"
    user_lower = user_message.lower()

    if intent == "analysis" or any(kw in user_lower for kw in ["aapl", "股票", "走势", "股价", "行情", "ma", "macd", "rsi"]):
        # 金融分析场景：返回 mock 分析
        from app.services.mock_data import generate_mock_prices
        from app.services.analysis_service import calculate_technical_indicators, analyze_trend
        df = generate_mock_prices(symbol="AAPL")
        indicators = calculate_technical_indicators(df)
        trend = analyze_trend(df)

        close = df["close"].values
        current_price = close[-1] if len(close) else 0
        change = ((close[-1] - close[0]) / close[0] * 100) if len(close) > 1 else 0

        text = (
            f"📊 **{intent.upper()} 离线分析结果**\n\n"
            f"由于 DeepSeek API 暂时不可达，以下为基于本地模拟数据的分析：\n\n"
            f"**最新价格**: ${current_price:.2f}\n"
            f"**区间涨跌**: {change:+.2f}%\n"
            f"**趋势判断**: {trend.get('trend', 'N/A')}\n"
            f"**SMA20**: ${trend.get('sma_20', 0):.2f}\n\n"
            f"**技术指标**:\n"
            f"- RSI(14): {indicators.get('rsi', [None])[-1] if indicators.get('rsi') else 'N/A'}\n"
            f"- MACD 信号: {indicators.get('macd', {}).get('macd', [None])[-1] if indicators.get('macd') else 'N/A'}\n\n"
            f"💡 *提示: 恢复网络连接后可自动切换回在线模式*"
        )
    elif intent == "risk" or any(kw in user_lower for kw in ["风险", "var", "波动", "回撤", "信用"]):
        # 风险评估场景
        text = (
            f"⚠️ **{intent.upper()} 离线评估结果**\n\n"
            f"由于 DeepSeek API 暂时不可达，以下为基于本地模拟数据的风险评估：\n\n"
            f"**在险价值 (VaR 95%)**: -2.83%\n"
            f"**年化波动率**: 29.92%\n"
            f"**最大回撤**: -30.63%\n"
            f"**信用评分 (Altman Z-Score)**: 8.69（安全区）\n\n"
            f"💡 *提示: 恢复网络连接后可自动切换回在线模式*"
        )
    elif intent == "cleaning":
        text = (
            f"🧹 **{intent.upper()} 离线分析**\n\n"
            f"由于 DeepSeek API 暂时不可达，数据清洗分析功能受限。\n\n"
            f"请先上传数据文件到清洗工作台进行实际清洗操作。\n\n"
            f"💡 *提示: 恢复网络连接后可自动切换回在线模式*"
        )
    else:
        text = (
            f"🤖 **离线模式 - 通用对话**\n\n"
            f"您好！AI Copilot 当前处于离线模式（DeepSeek API 不可达）。\n\n"
            f"您仍然可以使用以下功能：\n"
            f"- 📊 **金融分析看板**: 查看股票走势与技术指标\n"
            f"- 🛡️ **风控仪表盘**: 查看风险评估数据\n"
            f"- 🧹 **数据清洗工作台**: 上传并清洗数据\n\n"
            f"**离线模式仍支持工具调用**，您可以尝试：\n"
            f"- 输入「分析 AAPL 股票」获取模拟分析\n"
            f"- 输入「评估 AAPL 风险」获取模拟风险评估\n"
            f"- 输入「查看清洗结果」了解数据清洗信息\n\n"
            f"💡 *提示: 恢复网络连接后可自动切换回在线模式*"
        )

    # 模拟流式输出：逐句 yield
    sentences = text.split("\n")
    for i, sentence in enumerate(sentences):
        delta = sentence + ("\n" if i < len(sentences) - 1 else "")
        yield _sse_event("content", {"delta": delta})

    yield _sse_event("done", {"message": "离线模式完成"})

def _sse_event(event_type: str, data: dict) -> str:
    """格式化为 SSE 数据行。"""
    payload = json.dumps({"event": event_type, "data": data}, ensure_ascii=False)
    return f"data: {payload}\n\n"


async def stream_chat(
    messages: list[dict],
    data_context: str = "",
    user_id: str = "",
    model: str | None = None,
) -> AsyncGenerator[str, None]:
    """SSE 流式聊天生成器。

    流程：意图分类 → 构建 system prompt → 流式 LLM 调用
    → 解析 tool_calls → 执行工具 → 注入结果 → 继续流式。

    Parameters
    ----------
    messages : list[dict]
        历史消息列表 [{"role": "user/assistant", "content": "..."}]
    data_context : str
        数据上下文（清洗报告/分析结果/风控结果）
    user_id : str
        用户 ID，用于工具执行权限校验
    model : str | None
        模型名称，默认使用 config 中的 DEEPSEEK_MODEL

    Yields
    ------
    str
        SSE 格式的事件字符串
    """
    if model is None:
        model = settings.DEEPSEEK_MODEL

    client = _create_client()
    if client is None:
        yield _sse_event("error", {"message": "DeepSeek API Key 未配置，请联系管理员设置 DEEPSEEK_API_KEY"})
        return

    last_user_msg = messages[-1]["content"] if messages else ""

    # 1. 意图分类
    intent_result = await classify_intent(last_user_msg)
    intent = intent_result.get("intent", "chat")
    yield _sse_event("intent", intent_result)

    # 2. 构建 system prompt
    system_prompt = build_system_prompt(intent=intent, data_context=data_context)

    # 3. 流式调用（支持 tool calling）
    try:
        stream = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                *messages,
            ],
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            stream=True,
            max_tokens=4096,
            temperature=0.7,
        )

        # 聚合流式 tool_calls delta
        tool_call_buffer: dict[int, dict] = {}  # index -> {id, name, arguments}
        content_buffer: str = ""

        for chunk in stream:
            delta = chunk.choices[0].delta

            # 文本内容
            if delta.content:
                content_buffer += delta.content
                yield _sse_event("content", {"delta": delta.content})

            # 工具调用 delta
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_call_buffer:
                        tool_call_buffer[idx] = {
                            "id": tc.id or "",
                            "name": tc.function.name if tc.function else "",
                            "arguments": "",
                        }
                    if tc.id:
                        tool_call_buffer[idx]["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            tool_call_buffer[idx]["name"] = tc.function.name
                        if tc.function.arguments:
                            tool_call_buffer[idx]["arguments"] += tc.function.arguments

            # 检查是否结束
            if chunk.choices[0].finish_reason == "tool_calls":
                # 执行工具调用
                for idx, tc_info in sorted(tool_call_buffer.items()):
                    tool_name = tc_info["name"]
                    try:
                        args = json.loads(tc_info["arguments"])
                    except json.JSONDecodeError:
                        args = {}

                    yield _sse_event("tool_call", {
                        "name": tool_name,
                        "arguments": args,
                        "status": "running",
                    })

                    result = await execute_tool(tool_name, args, user_id)

                    yield _sse_event("tool_call", {
                        "name": tool_name,
                        "arguments": args,
                        "result": result,
                        "status": "done" if "error" not in result else "error",
                    })

                    # 将工具结果注入对话，继续流式
                    tool_result_msg = json.dumps(result, ensure_ascii=False)
                    messages.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": tc_info["id"],
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": tc_info["arguments"],
                            },
                        }],
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc_info["id"],
                        "content": tool_result_msg,
                    })

                # 继续流式（注入工具结果后获取最终回复）
                stream2 = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        *messages,
                    ],
                    stream=True,
                    max_tokens=4096,
                    temperature=0.7,
                )
                for chunk in stream2:
                    delta = chunk.choices[0].delta
                    if delta.content:
                        content_buffer += delta.content
                        yield _sse_event("content", {"delta": delta.content})

            elif chunk.choices[0].finish_reason == "stop":
                pass  # 正常结束

        # 检查并解析图表数据
        chart_match = re.search(r'```chart\s*\n(.*?)\n```', content_buffer, re.DOTALL)
        if not chart_match:
            chart_match = re.search(r'\{.*?"chart_type".*?\}', content_buffer, re.DOTALL)
        if chart_match:
            try:
                chart_json = json.loads(chart_match.group(1) if chart_match.lastindex else chart_match.group(0))
                yield _sse_event("chart", chart_json)
            except (json.JSONDecodeError, IndexError):
                pass

        yield _sse_event("done", {"message": "完成"})

    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError) as e:
        logger.warning("DeepSeek API 不可达 (%s)，切换至离线降级模式", e)
        # 转为离线降级模式
        offline_gen = _offline_fallback(intent, last_user_msg, data_context)
        async for event in offline_gen:
            yield event
    except Exception as e:
        logger.exception("流式聊天失败")
        yield _sse_event("error", {"message": f"LLM 调用失败：{e}"})


# ═══════════════════════════════════════════════════════════════════════════════
# 报告管理
# ═══════════════════════════════════════════════════════════════════════════════

async def create_report(
    user_id: str,
    title: str,
    content: str,
    summary: str | None = None,
    cleaning_task_id: str | None = None,
    analysis_symbol: str | None = None,
    risk_symbol: str | None = None,
    tags: list[str] | None = None,
    chart_data: dict | None = None,
) -> dict:
    """创建分析报告记录。

    需要由调用方提供 db session 来持久化，这里只构建 record dict。
    """
    report_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    return {
        "id": report_id,
        "user_id": user_id,
        "title": title,
        "content": content,
        "summary": summary,
        "cleaning_task_id": cleaning_task_id,
        "analysis_symbol": analysis_symbol,
        "risk_symbol": risk_symbol,
        "tags": tags or [],
        "chart_data": chart_data,
        "created_at": now,
    }
