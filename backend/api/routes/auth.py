"""Shared sessions and development login."""
from backend.services.access import AccessStore
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.config import settings

router = APIRouter(prefix="/api/v1/auth", tags=["认证"])

access = AccessStore(settings.redis_url, settings.session_ttl, settings.chat_per_minute)


class DevLoginRequest(BaseModel):
    """开发模式使用设备标识登录"""
    device_id: str = Field(default="dev-user-001")


class LoginResponse(BaseModel):
    token: str
    openid: str
    is_new_user: bool = False


async def _issue(openid):
    try:
        token, is_new = await access.issue(openid)
    except Exception:
        raise HTTPException(status_code=503, detail="登录服务暂不可用") from None
    return LoginResponse(token=token, openid=openid, is_new_user=is_new)


async def resolve(token):
    try:
        return await access.resolve(token)
    except Exception:
        raise HTTPException(status_code=503, detail="认证服务暂不可用") from None


async def check_limit(principal):
    try:
        allowed = await access.allowed(principal)
    except Exception:
        raise HTTPException(status_code=503, detail="额度服务暂不可用") from None
    if not allowed:
        raise HTTPException(status_code=429, detail="发送过于频繁，请一分钟后再试")


@router.post("/dev-login", response_model=LoginResponse)
async def dev_login(req: DevLoginRequest):
    """开发模式登录 — 使用设备 ID"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="开发登录已关闭")
    openid = f"dev_{req.device_id}"
    return await _issue(openid)
