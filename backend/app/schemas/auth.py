"""
认证相关 Pydantic Schemas
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """用户注册请求"""
    username: str = Field(..., min_length=3, max_length=50, examples=["zhangsan"])
    email: EmailStr = Field(..., examples=["zhangsan@example.com"])
    password: str = Field(..., min_length=6, max_length=128, examples=["securePass123"])
    full_name: str | None = Field(default=None, max_length=100, examples=["张三"])


class LoginRequest(BaseModel):
    """用户登录请求"""
    username: str = Field(..., examples=["zhangsan"])
    password: str = Field(..., examples=["securePass123"])


class TokenResponse(BaseModel):
    """JWT Token 响应"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # 秒


class RefreshRequest(BaseModel):
    """刷新 Token 请求"""
    refresh_token: str


class UserResponse(BaseModel):
    """用户信息响应（不含密码）"""
    id: UUID
    username: str
    email: str
    full_name: str | None
    is_active: bool
    is_superuser: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
