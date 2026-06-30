"""API v1 路由聚合"""

from fastapi import APIRouter

from app.api.v1 import auth, cleaning

router = APIRouter(prefix="/api/v1")

router.include_router(auth.router, tags=["认证"])
router.include_router(cleaning.router, tags=["数据清洗"])
# 第2周: router.include_router(analysis.router, tags=["金融分析"])
# 第3周: router.include_router(risk.router, tags=["金融风控"])
# 第4周: router.include_router(copilot.router, tags=["LLM Copilot"])
