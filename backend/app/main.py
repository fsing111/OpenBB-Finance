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

from app.api.v1 import router as v1_router
from app.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")
    print(f"📚 API 文档: http://localhost:8000/docs")
    print(f"🔍 Swagger: http://localhost:8000/redoc")
    yield
    # 关闭时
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
app.include_router(v1_router)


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
    # TODO: 第2周加入实际数据库/Redis 连接检测
    return {
        "status": "healthy",
        "database": "pending",  # 第2周实现
        "redis": "pending",     # 第2周实现
        "celery": "pending",    # 第2周实现
    }
