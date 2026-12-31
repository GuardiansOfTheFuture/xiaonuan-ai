"""Mobile accounts, role-specific history and source-backed long-term memory."""
import asyncio
import secrets
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.api.routes.auth import _issue, resolve, access
from backend.db.database import async_session
from backend.models import UserModel, ConversationModel
from backend.roles import ACTIVE
from backend.services.auto_memory import read_policy, toggle
from backend.services.chat_time import chat_time, database_zone
from backend.services.chat_persistence import list_conversations, get_messages
from backend.services.preferences import preferences, READ, parse_command

router = APIRouter(prefix="/api/v1/mobile", tags=["小暖"])
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_hex(32))
capacity = asyncio.Semaphore(3)
bearer = HTTPBearer()


class Account(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,32}$")
    password: SecretStr = Field(min_length=10, max_length=128)


async def throttle(request: Request):
    if not await access.auth_allowed(request.client.host if request.client else "unknown"):
        raise HTTPException(429, "操作频繁，请稍后再试")


@router.post("/register", dependencies=[Depends(throttle)])
async def register(body: Account):
    password = body.password.get_secret_value()
    if not password.strip():
        raise HTTPException(400, "密码不能全为空格")
    async with capacity:
        digest = await asyncio.to_thread(hasher.hash, password)
    identity = "app_" + secrets.token_hex(16)
    user_id = "usr_" + secrets.token_hex(12)
    async with async_session() as db:
        try:
            db.add(UserModel(id=user_id, openid=identity, nickname=body.username))
            await db.flush()
            await db.execute(text("INSERT INTO mobile_accounts(username,user_id,password_hash) VALUES (:name,:uid,:digest)"),
                             dict(name=body.username.lower(), uid=user_id, digest=digest))
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(409, "账号不可用，请更换账号或登录") from None
    return await _issue(identity)


@router.post("/login", dependencies=[Depends(throttle)])
async def login(body: Account):
    async with async_session() as db:
        row = (await db.execute(text("""SELECT u.openid, u.is_active, a.password_hash FROM mobile_accounts a
                   JOIN users u ON a.user_id=u.id WHERE a.username=:name"""), dict(name=body.username.lower()))).first()
    async with capacity:
        try:
            await asyncio.to_thread(hasher.verify, row.password_hash if row else dummy, body.password.get_secret_value())
        except VerificationError:
            raise HTTPException(401, "账号或密码不正确") from None
    if not row or not row.is_active:
        raise HTTPException(401, "账号不可用")
    return await _issue(row.openid)


@router.post("/logout")
async def logout(auth: HTTPAuthorizationCredentials = Depends(bearer)):
    await access.revoke(auth.credentials)
    return {"ok": True}


async def account_owner(auth: HTTPAuthorizationCredentials = Depends(bearer)):
    identity = await resolve(auth.credentials)
    if not identity:
        raise HTTPException(401, "请重新登录")
    async with async_session() as db:
        uid = await db.scalar(text("SELECT id FROM users WHERE openid=:identity AND is_active=1"),
                              {"identity": identity})
    if not uid:
        raise HTTPException(403, "账号不可用")
    return uid


async def owner(role: str, uid: str = Depends(account_owner)):
    if role not in ACTIVE:
        raise HTTPException(404, "角色不存在")
    return uid


@router.get("/inbox")
async def inbox(response: Response, uid: str = Depends(account_owner)):
    """One latest nonempty conversation per role. Never store previews on disk."""
    response.headers["Cache-Control"] = "private, no-store"
    async with async_session() as db:
        result = await db.execute(text("""
            SELECT c.character_id, c.id, SUBSTR(m.content, 1, 96) AS preview, m.created_at
            FROM (
                SELECT c0.character_id, MAX(m0.id) AS last_id
                FROM conversations c0 JOIN messages m0 ON m0.conversation_id = c0.id
                WHERE c0.user_id = :uid
                GROUP BY c0.character_id
            ) latest
            JOIN messages m ON m.id = latest.last_id
            JOIN conversations c ON c.id = m.conversation_id AND c.user_id = :uid
            ORDER BY m.id DESC
        """), {"uid": uid})
        zone = await database_zone(db)
        return [{"role": r.character_id, "cid": r.id, "preview": r.preview,
                 "time": chat_time(r.created_at, zone)} for r in result if r.character_id in ACTIVE]


@router.get("/{role}/history")
async def history(role: str, uid: str = Depends(owner)):
    async with async_session() as db:
        return [r for r in await list_conversations(uid, db, role) if r["character_id"] == role]


@router.get("/{role}/history/{cid}")
async def messages(role: str, cid: str, uid: str = Depends(owner)):
    async with async_session() as db:
        conv = await db.get(ConversationModel, cid)
        if not conv or (conv.user_id, conv.character_id) != (uid, role):
            raise HTTPException(404, "对话不存在")
        return await get_messages(cid, db)


@router.get("/{role}/memory")
async def memory(role: str, uid: str = Depends(owner)):
    async with async_session() as db:
        rows = await db.execute(text(READ), {"user_id": uid, "character_id": role})
        return [{"key": k, "value": v} for k, v in rows]


@router.get("/{role}/memory-source/{key}")
async def memory_source(role: str, key: str, response: Response, uid: str = Depends(owner)):
    """Look up a current slot, never an arbitrary client-supplied message ID."""
    missing = HTTPException(404, "这条记忆暂时没有可查看的原话")
    async with async_session() as db:
        policy = await read_policy(db, uid, role)
        mid = policy.sources.get(key)
        if not mid:
            raise missing
        row = (await db.execute(text("""
            SELECT m.content, m.created_at, p.pref_value
              FROM messages m JOIN conversations c ON c.id=m.conversation_id
              JOIN chat_preference p ON p.user_id=c.user_id AND p.character_id=c.character_id
             WHERE c.user_id=:uid AND c.character_id=:role AND m.id=:mid
               AND m.role='user' AND p.pref_key=:key
        """), dict(uid=uid, role=role, mid=mid, key=key))).first()
        if not row or row.pref_value not in row.content:
            raise missing
        response.headers["Cache-Control"] = "private, no-store"
        return {"content": row.content, "created_at": str(row.created_at or ""),
                "time": chat_time(row.created_at, await database_zone(db)), "value": row.pref_value}


class MemoryEdit(BaseModel):
    action: Literal["set", "delete"]
    key: str = Field(pattern=r"^[a-zA-Z0-9_\u3400-\u9fff-]{1,32}$")
    value: str = Field(default="", max_length=160)


@router.post("/{role}/memory")
async def edit(role: str, body: MemoryEdit, uid: str = Depends(owner)):
    cmd = f"/记住 {body.key}={body.value}" if body.action == "set" else f"/忘记 {body.key}"
    if parse_command(cmd).action != body.action:
        raise HTTPException(400, "请检查记忆内容，限单行 1–160 字")
    async with async_session() as db:
        _, reply = await preferences(db, uid, role, cmd)
        if "存满" in reply:
            raise HTTPException(409, reply)
        return {"message": reply}

class MemorySetting(BaseModel):
    enabled: bool


@router.get("/{role}/memory-status")
async def status(role: str, uid: str = Depends(owner)):
    async with async_session() as db:
        policy = await read_policy(db,uid,role)
        return {"enabled":policy.enabled, "automatic":list(policy.sources)}


@router.post("/{role}/memory-status")
async def switch(role: str, body: MemorySetting, uid: str = Depends(owner)):
    async with async_session() as db:
        await toggle(db,uid,role,body.enabled)
    return {"enabled":body.enabled}
