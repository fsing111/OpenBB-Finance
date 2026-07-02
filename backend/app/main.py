"""
FastAPI 应用入口
===============
金融数据智能清洗与分析平台 — 统一 API Gateway

启动方式:
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import router as v1_router
from app.api.v1.websocket import router as ws_router
from app.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ── 启动时 ───────────────────────────────────────────────────────────────
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")
    print(f"📚 Swagger 文档: http://localhost:8000/docs")
    print(f"🔍 ReDoc:        http://localhost:8000/redoc")

    # 开发模式：自动建表（生产环境用 Alembic 迁移）
    if settings.CREATE_TABLES_ON_STARTUP:
        from app.models.base import Base
        from app.models.database import engine

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        print("✅ 数据库表已自动创建（dev 模式）")

    yield

    # ── 关闭时 ───────────────────────────────────────────────────────────────
    print("🛑 应用关闭")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## 基于大模型的金融数据智能清洗与分析平台

### 核心功能
- **数据清洗**：八步清洗流水线 + 五因子质量评分 + 数据脱敏
- **金融分析**：基于 OpenBB 的多源金融数据接入与分析
- **金融风控**：VaR / 波动率 / 信用评分 / 异常检测
- **LLM Copilot**：意图路由 + 工具调用 + 流式对话

### 技术栈
FastAPI + SQLAlchemy 2.0 + PostgreSQL + Redis + Celery + Vue 3
    """,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ── CORS 中间件 ──────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 注册路由 ─────────────────────────────────────────────────────────────────
app.include_router(v1_router)       # REST API（/api/v1/*）
app.include_router(ws_router)       # WebSocket（/ws/*）


@app.get("/", tags=["健康检查"])
async def root():
    """服务健康检查 + 基本信息"""
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["健康检查"])
async def health_check():
    """详细健康检查（数据库 + Redis 状态）"""
    db_status = "unknown"
    redis_status = "unknown"

    # ── PostgreSQL 连接检测 ────────────────────────────────────────────────
    try:
        from app.models.database import async_session_factory

        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        db_status = "healthy"
    except Exception as exc:
        db_status = f"unhealthy: {exc}"

    # ── Redis 连接检测 ─────────────────────────────────────────────────────
    try:
        import redis.asyncio as aioredis

        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        await r.ping()
        await r.aclose()
        redis_status = "healthy"
    except Exception as exc:
        redis_status = f"unhealthy: {exc}"

    overall = "healthy" if db_status == redis_status == "healthy" else "degraded"

    return {
        "status": overall,
        "database": db_status,
        "redis": redis_status,
        "celery": redis_status,  # Celery 使用同一 Redis，Redis 可用则 broker 可达
    }
