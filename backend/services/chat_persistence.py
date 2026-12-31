"""
对话持久化服务
Author: ch
"""

import uuid
from backend.roles import RETIRED_ID
from backend.services.chat_time import chat_time, database_zone
import logging
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models import UserModel, ConversationModel, MessageModel
from backend.models import get_character_async

logger = logging.getLogger(__name__)


async def ensure_user(openid: str, db: AsyncSession) -> UserModel:
    """确保用户存在，不存在则创建"""
    if not openid:
        raise ValueError("缺少微信用户标识")
    query = select(UserModel).where(UserModel.openid.collate("utf8mb4_bin") == openid)
    result = await db.execute(query)
    user = result.scalar_one_or_none()
    if not user:
        user = UserModel(id=f"usr_{uuid.uuid4().hex[:12]}", openid=openid)
        db.add(user)
        try:
            await db.commit()
        except IntegrityError:
            # A concurrent first request may have inserted this account.
            await db.rollback()
            user = (await db.execute(query)).scalar_one_or_none()
            if user is None:
                raise
    return user


async def create_conversation(user_id: str, character_id: str, db: AsyncSession) -> ConversationModel:
    conv = ConversationModel(
        id=f"conv_{uuid.uuid4().hex[:12]}",
        user_id=user_id, character_id=character_id,
    )
    db.add(conv)
    await db.commit()
    return conv


async def save_message(
    conv_id: str, role: str, content: str,
    emotion: str = None, voice_url: str = None, db: AsyncSession = None,
):
    """保存一条消息并更新对话计数"""
    msg = MessageModel(
        conversation_id=conv_id, role=role, content=content,
        emotion=emotion, has_voice=bool(voice_url), voice_url=voice_url,
    )
    db.add(msg)

    conv = await db.get(ConversationModel, conv_id)
    if conv:
        conv.message_count = (conv.message_count or 0) + 1

    await db.commit()
    return msg.id


async def list_conversations(user_id: str, db: AsyncSession, role: str | None = None) -> list[dict]:
    result = await db.execute(
        select(ConversationModel)
        .where(ConversationModel.user_id == user_id, ConversationModel.character_id != RETIRED_ID)
        .where(ConversationModel.character_id == role if role else True)
        .order_by(ConversationModel.updated_at.desc())
    )
    convs = result.scalars().all()
    # Read one short preview per conversation in a single query. Old sessions
    # usually have the same default title. Don't rewrite titles or admin records.
    previews = {}
    if role and convs:
        from sqlalchemy import func
        first_line = (select(func.substr(MessageModel.content, 1, 48))
                      .where(MessageModel.conversation_id == ConversationModel.id,
                             MessageModel.role == "user")
                      .order_by(MessageModel.id).limit(1).scalar_subquery())
        previews = dict((await db.execute(
            select(ConversationModel.id, first_line)
            .where(ConversationModel.user_id == user_id, ConversationModel.character_id == role)
        )).all())
    zone = await database_zone(db) if role and convs else None
    characters = {}
    items = []
    for c in convs:
        if c.character_id not in characters:
            characters[c.character_id] = await get_character_async(c.character_id)
        char = characters[c.character_id]
        preview = (previews.get(c.id) or "").strip().replace("\n", " ")
        title = preview if preview and c.title in (None, "", "新对话") else c.title
        items.append({
            "id": c.id, "character_id": c.character_id,
            "character_name": char["name"],
            "character_avatar": char["avatar"],
            "title": title, "message_count": c.message_count,
            **({"time": chat_time(c.created_at, zone)} if zone else {}),
            "created_at": c.created_at.isoformat() if c.created_at else "",
        })
    return items


async def get_messages(conv_id: str, db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(MessageModel)
        .where(MessageModel.conversation_id == conv_id)
        .order_by(MessageModel.created_at.asc(), MessageModel.id.asc())
    )
    msgs = result.scalars().all()
    zone = await database_zone(db)
    return [
        {"role": m.role, "content": m.content,
         "emotion": m.emotion, "voice_url": m.voice_url,
         "time": chat_time(m.created_at, zone)}
        for m in msgs
    ]
