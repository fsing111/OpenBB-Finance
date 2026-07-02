"""API v1 路由聚合"""

from fastapi import APIRouter

from app.api.v1 import analysis, auth, cleaning, copilot, risk

router = APIRouter(prefix="/api/v1")

router.include_router(auth.router, tags=["认证"])
router.include_router(cleaning.router, tags=["数据清洗"])
router.include_router(analysis.router, tags=["金融分析"])
router.include_router(risk.router, tags=["金融风控"])
router.include_router(copilot.router, tags=["LLM Copilot"])
