"""
清洗异步任务
-----------
将 CPU 密集型清洗操作从 API 线程分离到 Celery Worker。
使用 Redis Pub/Sub 推送进度，结果缓存到 Redis（API 端懒写入 PostgreSQL）。
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from app.config import get_settings
from app.services.cleaning_engine import clean_dataframe
from app.services.cleaning_service import compute_quality_score
from app.services.redis_pubsub import (
    sync_publish_progress,
    sync_set_task_result,
    sync_set_task_status,
)
from app.tasks.celery_app import celery_app

settings = get_settings()

# ── 步骤名称（中文） ──────────────────────────────────────────────────────────
STEP_NAMES = {
    0: "标准化列名",
    1: "文本规范化",
    2: "移除重复行",
    3: "智能类型检测与转换",
    4: "二次文本规范化",
    5: "缺失值处理",
    6: "异常值处理",
    7: "数据脱敏",
}


def _generate_preview(df: pd.DataFrame, n_rows: int = 50) -> list[dict]:
    """生成 DataFrame 前 N 行的 JSON 预览（用于前端展示）"""
    if df.empty:
        return []
    preview_df = df.head(n_rows).copy()
    # 将非 JSON 兼容类型转换
    for col in preview_df.columns:
        if pd.api.types.is_datetime64_any_dtype(preview_df[col]):
            preview_df[col] = preview_df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
        elif pd.api.types.is_bool_dtype(preview_df[col]) or isinstance(
            preview_df[col].dtype, pd.BooleanDtype
        ):
            preview_df[col] = preview_df[col].astype(object).where(
                preview_df[col].notna(), None
            )
    # 替换 NaN/NaT 为 None
    preview_df = preview_df.where(preview_df.notna(), None)
    return json.loads(preview_df.to_json(orient="records", force_ascii=False))


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def run_cleaning_task(
    self,
    file_path: str,
    config: dict | None = None,
    task_id: str | None = None,
):
    """
    异步执行清洗流水线，进度通过 Redis Pub/Sub 推送。

    Parameters
    ----------
    file_path : str
        上传文件的临时路径（CSV/Excel）
    config : dict, optional
        清洗配置字典
    task_id : str, optional
        前端生成的任务 ID

    Returns
    -------
    dict : {"task_id": str, "status": str, "report": dict | None}
    """
    task_id = task_id or str(uuid.uuid4())
    config = config or {}
    total_steps = 8  # cleaning engine has 8 steps (0-7)

    # ── 进度回调：更新 Celery state + Redis Pub/Sub ─────────────────────────
    def on_progress(step: int, total: int, step_name: str):
        percent = round((step + 1) / total * 100, 1)
        progress_data = {
            "task_id": task_id,
            "step": step,
            "total_steps": total,
            "step_name": step_name,
            "percent": percent,
            "status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        # 更新 Celery 自身状态（供 AsyncResult 查询）
        self.update_state(state="PROGRESS", meta=progress_data)
        # 推送到 Redis（供 WebSocket 订阅 + API 轮询）
        sync_publish_progress(task_id, progress_data)
        sync_set_task_status(task_id, progress_data)

    try:
        # ── 1. 读取文件 ─────────────────────────────────────────────────────
        file_path = Path(file_path)
        if file_path.suffix.lower() in (".xlsx", ".xls"):
            df = pd.read_excel(file_path, engine="openpyxl")
        else:
            df = pd.read_csv(file_path)

        original_preview = _generate_preview(df)

        # ── 2. 执行清洗流水线 ───────────────────────────────────────────────
        cleaned_df, report = clean_dataframe(
            df,
            numeric_strategy=config.get("numeric_strategy", "median"),
            categorical_strategy=config.get("categorical_strategy", "mode"),
            outlier_method=config.get("outlier_method", "cap"),
            iqr_multiplier=config.get("iqr_multiplier", 1.5),
            progress_callback=on_progress,
            enable_masking=config.get("enable_masking", False),
        )

        # ── 3. 计算质量评分 ─────────────────────────────────────────────────
        quality_score = compute_quality_score(cleaned_df, report)
        report["quality_score"] = quality_score

        cleaned_preview = _generate_preview(cleaned_df)

        # ── 4. 保存清洗后的 CSV ─────────────────────────────────────────────
        output_dir = Path(settings.OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{task_id}_cleaned.csv"
        cleaned_df.to_csv(output_path, index=False, encoding="utf-8-sig")

        # ── 5. 构建完整结果并缓存到 Redis ───────────────────────────────────
        result_data = {
            "task_id": task_id,
            "status": "completed",
            "original_shape": report.get("original_shape", df.shape),
            "final_shape": report.get("final_shape", cleaned_df.shape),
            "duplicates_removed": report.get("duplicates_removed", 0),
            "column_renames": report.get("column_renames", {}),
            "type_conversions": report.get("type_conversions", {}),
            "missing_values": report.get("missing_values", {}),
            "outliers": report.get("outliers", {}),
            "masking": report.get("masking"),
            "quality_score": quality_score,
            "cleaned_data_path": str(output_path),
            "preview_original": original_preview,
            "preview_cleaned": cleaned_preview,
            "duration_seconds": report.get("duration_seconds", 0),
        }

        sync_set_task_result(task_id, result_data)

        # ── 6. 推送完成事件 ─────────────────────────────────────────────────
        complete_event = {
            "task_id": task_id,
            "step": total_steps,
            "total_steps": total_steps,
            "step_name": "完成",
            "percent": 100.0,
            "status": "completed",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        sync_publish_progress(task_id, complete_event)
        sync_set_task_status(task_id, complete_event)

        # ── 7. 清理临时上传文件 ─────────────────────────────────────────────
        try:
            file_path.unlink(missing_ok=True)
        except Exception:
            pass

        return {"task_id": task_id, "status": "completed", "report": report}

    except Exception as exc:
        # ── 失败处理：推送错误 + 重试 ───────────────────────────────────────
        error_msg = str(exc)[:5000]
        error_event = {
            "task_id": task_id,
            "step": -1,
            "total_steps": total_steps,
            "step_name": "清洗失败",
            "percent": 0.0,
            "status": "failed",
            "error": error_msg,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        sync_publish_progress(task_id, error_event)
        sync_set_task_status(task_id, error_event)
        sync_set_task_result(task_id, {
            "task_id": task_id,
            "status": "failed",
            "error": error_msg,
        })

        # 清理临时文件
        try:
            Path(file_path).unlink(missing_ok=True)
        except Exception:
            pass

        # 指数退避重试（retry countdown: 60, 120, 240 秒）
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
