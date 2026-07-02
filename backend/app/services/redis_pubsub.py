"""
Redis Pub/Sub 进度推送服务
------------------------
解耦 Celery Worker 与 WebSocket：Celery 发布进度事件到 Redis 频道，
WebSocket 订阅同一频道将事件推送到前端。

同时也管理任务状态/结果的 Redis 缓存。
"""

from __future__ import annotations

import json
from typing import AsyncIterator

import redis.asyncio as aioredis

from app.config import get_settings

settings = get_settings()

# ── 连接池（模块级单例，延迟初始化） ──────────────────────────────────────────
_pool: aioredis.ConnectionPool | None = None


def _get_pool() -> aioredis.ConnectionPool:
    """获取或创建 Redis 异步连接池（单例）"""
    global _pool
    if _pool is None:
        _pool = aioredis.ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=50,
            decode_responses=True,
        )
    return _pool


async def _get_redis() -> aioredis.Redis:
    """从连接池获取 Redis 客户端（调用方负责 aclose）"""
    pool = _get_pool()
    return aioredis.Redis(connection_pool=pool)


# ── 同步辅助：供 Celery 任务使用（不使用共享连接池，避免跨事件循环问题）─────

def _get_redis_direct() -> aioredis.Redis:
    """Celery Worker 内直接创建 Redis 连接（不经过共享池）"""
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    return aioredis.from_url(
        settings.REDIS_URL,
        max_connections=5,
        decode_responses=True,
    )


def _sync_publish(channel: str, data: dict) -> None:
    """同步发布消息到 Redis（Celery Worker 内使用）"""
    import asyncio

    async def _do():
        r = _get_redis_direct()
        try:
            await r.publish(channel, json.dumps(data, ensure_ascii=False, default=str))
        finally:
            await r.aclose()

    try:
        asyncio.run(_do())
    except RuntimeError:
        # 已有运行中的事件循环（罕见情况：eventlet/gevent 池）
        loop = asyncio.get_event_loop()
        loop.run_until_complete(_do())

def _sync_set(key: str, value: dict, ttl: int = 3600) -> None:
    """同步写入 Redis key（Celery 端持久化结果，STRING 类型）"""
    import asyncio

    async def _do():
        r = _get_redis_direct()
        try:
            await r.set(key, json.dumps(value, ensure_ascii=False, default=str), ex=ttl)
        finally:
            await r.aclose()

    try:
        asyncio.run(_do())
    except RuntimeError:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(_do())


# ── 异步 Pub/Sub（WebSocket 端使用） ──────────────────────────────────────────

async def publish_progress(task_id: str, data: dict) -> None:
    """异步发布清洗进度事件到频道 cleaning:progress:{task_id}"""
    r = await _get_redis()
    try:
        await r.publish(
            f"cleaning:progress:{task_id}",
            json.dumps(data, ensure_ascii=False, default=str),
        )
    finally:
        await r.aclose()


async def subscribe_progress(task_id: str) -> AsyncIterator[dict]:
    """
    异步生成器：订阅清洗进度频道，逐条 yield 解析后的 JSON 事件。

    用法：
        async for event in subscribe_progress(task_id):
            await websocket.send_json(event)
            if event.get("status") in ("completed", "failed"):
                break
    """
    r = await _get_redis()
    try:
        pubsub = r.pubsub()
        await pubsub.subscribe(f"cleaning:progress:{task_id}")

        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                yield json.loads(message["data"])
            except json.JSONDecodeError:
                continue
    finally:
        try:
            await pubsub.unsubscribe(f"cleaning:progress:{task_id}")
        except Exception:
            pass
        await r.aclose()


# ── 任务状态缓存（Redis Hash） ────────────────────────────────────────────────

async def set_task_status(task_id: str, status_data: dict, ttl: int = 3600) -> None:
    """将任务状态写入 Redis Hash（供 GET /status/{task_id} 快速查询）"""
    r = await _get_redis()
    try:
        key = f"cleaning:status:{task_id}"
        flat_data = {k: json.dumps(v, ensure_ascii=False, default=str)
                     if not isinstance(v, (str, int, float)) else str(v)
                     for k, v in status_data.items()}
        await r.hset(key, mapping=flat_data)
        await r.expire(key, ttl)
    finally:
        await r.aclose()


async def get_task_status(task_id: str) -> dict | None:
    """从 Redis 读取任务状态"""
    r = await _get_redis()
    try:
        key = f"cleaning:status:{task_id}"
        raw = await r.hgetall(key)
        if not raw:
            return None
        # 尝试将数字字符串解析回数字
        result = {}
        for k, v in raw.items():
            try:
                result[k] = json.loads(v)
            except (json.JSONDecodeError, TypeError):
                result[k] = v
        return result
    finally:
        await r.aclose()


# ── 任务结果缓存（Redis String / JSON） ──────────────────────────────────────

async def set_task_result(task_id: str, result_data: dict, ttl: int = 3600) -> None:
    """缓存完整清洗结果（JSON 字符串）"""
    r = await _get_redis()
    try:
        key = f"cleaning:result:{task_id}"
        await r.set(key, json.dumps(result_data, ensure_ascii=False, default=str), ex=ttl)
    finally:
        await r.aclose()


async def get_task_result(task_id: str) -> dict | None:
    """从 Redis 读取清洗结果"""
    r = await _get_redis()
    try:
        key = f"cleaning:result:{task_id}"
        raw = await r.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    finally:
        await r.aclose()


# ── 同步快捷方法（暴露给 Celery 任务） ────────────────────────────────────────

def sync_publish_progress(task_id: str, data: dict) -> None:
    """同步版进度发布（Celery 内调用）"""
    _sync_publish(f"cleaning:progress:{task_id}", data)


def sync_set_task_status(task_id: str, status_data: dict, ttl: int = 3600) -> None:
    """同步版状态写入（HASH 类型，与 get_task_status 的 hgetall 匹配）"""
    import asyncio

    async def _do():
        r = _get_redis_direct()
        try:
            key = f"cleaning:status:{task_id}"
            flat_data = {k: json.dumps(v, ensure_ascii=False, default=str)
                         if not isinstance(v, (str, int, float)) else str(v)
                         for k, v in status_data.items()}
            await r.hset(key, mapping=flat_data)
            await r.expire(key, ttl)
        finally:
            await r.aclose()

    try:
        asyncio.run(_do())
    except RuntimeError:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(_do())


def sync_set_task_result(task_id: str, result_data: dict, ttl: int = 3600) -> None:
    """同步版结果缓存"""
    _sync_set(f"cleaning:result:{task_id}", result_data, ttl)
