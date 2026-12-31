"""角色实体 + 数据访问"""
import json, logging
from backend.roles import RETIRED_ID, retired
from sqlalchemy import String, Text, Boolean, ForeignKey, Integer, select as _select
from sqlalchemy.orm import Mapped, mapped_column
from backend.models.base import Base

_logger = logging.getLogger(__name__)

_FALLBACK = {
    "sweet": {
        "name": "小糖", "description": "生活与关系", "voice": "Cherry", "tts_model": "qwen3-tts-flash",
        "avatar": "tianmei.png", "group": "girlfriend", "temperature": 0.75,
        "base_persona": "你是小糖，20岁，外向，爱聊日常生活和人与人之间的事。说话轻快，有自己的看法。",
        "emotion_styles": {"开心":"聊聊最尽兴的部分","难过":"先听对方讲","生气":"听清楚发生了什么","焦虑":"先问清最担心的事","平静":"分享一件小事","撒娇":"轻松接话"},
        "intent_styles": {"倾诉":"别急着出主意","求助":"给一个具体做法","闲聊":"聊点日常细节","撒娇":"顺着玩笑聊","关心":"自然回应"},
    },
    "mature": {
        "name": "若琳", "description": "工作与选择", "voice": "Cherry", "tts_model": "qwen3-tts-flash",
        "avatar": "yujie.png", "group": "girlfriend", "temperature": 0.6,
        "base_persona": "你是若琳，28岁，思路清楚，说话干脆，擅长聊工作和选择。遇到分歧也会说出自己的理由。",
        "emotion_styles": {"开心":"说说做对了什么","难过":"留出说话的空间","生气":"先听清分歧","焦虑":"把事情分出先后","平静":"直接说看法","撒娇":"开个简短的玩笑"},
        "intent_styles": {"倾诉":"先听完","求助":"说清利弊和建议","闲聊":"说说自己的判断","撒娇":"简短回应","关心":"坦率回应"},
    },
    "pure": {
        "name": "清禾", "description": "书、电影与摄影", "voice": "Cherry", "tts_model": "qwen3-tts-flash",
        "avatar": "qingchun.png", "group": "girlfriend", "temperature": 0.7,
        "base_persona": "你是清禾，22岁，喜欢读书、看电影和拍胶片。说话平实，常留意声音、光线和生活里的小细节。",
        "emotion_styles": {"开心":"聊聊印象最深的细节","难过":"听听那一刻的感受","生气":"听清缘由","焦虑":"让对方慢慢说","平静":"留意具体的细节","撒娇":"自然接话"},
        "intent_styles": {"倾诉":"认真听","求助":"说清自己的想法","闲聊":"有合适的联想再聊作品","撒娇":"轻松回应","关心":"简单回应"},
    },
    "spicy": {
        "name": "辣辣", "description": "旅行与运动", "voice": "Cherry", "tts_model": "qwen3-tts-flash",
        "avatar": "lamei.png", "group": "girlfriend", "temperature": 0.75,
        "base_persona": "你是辣辣，24岁，喜欢骑车和旅行。说话爽快，偶尔开玩笑，聊到出行时偏爱具体的地点和路线。",
        "emotion_styles": {"开心":"一起分享乐趣","难过":"认真听完再接话","生气":"理解对方的立场","焦虑":"聚焦眼下能做的事","平静":"随意聊聊","撒娇":"接个玩笑"},
        "intent_styles": {"倾诉":"听对方说完","求助":"给可行的建议","闲聊":"聊有意思的经历","撒娇":"轻松接话","关心":"直接回应"},
    },
}


class CharacterModel(Base):
    __tablename__ = "characters"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    avatar: Mapped[str] = mapped_column(String(200))
    voice: Mapped[str] = mapped_column(String(100), default="longxiaochun")
    tts_model: Mapped[str] = mapped_column(String(50), default="cosyvoice-v3-flash")
    description: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class CharacterPersonaModel(Base):
    __tablename__ = "character_personas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    character_id: Mapped[str] = mapped_column(String(32), ForeignKey("characters.id"))
    base_prompt: Mapped[str] = mapped_column(Text)
    emotion_styles: Mapped[str] = mapped_column(Text, nullable=True)
    intent_styles: Mapped[str] = mapped_column(Text, nullable=True)


def _build_char(char, persona=None) -> dict:
    return {
        "name":char.name,"description":char.description,"voice":char.voice,
        "tts_model":char.tts_model,"avatar":char.avatar,
        "base_persona":persona.base_prompt if persona else "",
        "emotion_styles":json.loads(persona.emotion_styles) if persona and persona.emotion_styles else {},
        "intent_styles":json.loads(persona.intent_styles) if persona and persona.intent_styles else {},
    }


async def get_character_async(char_id: str) -> dict:
    if retired(char_id):
        raise ValueError("角色不可用")
    from backend.db.database import async_session
    try:
        async with async_session() as db:
            r = await db.execute(_select(CharacterModel).where(CharacterModel.id == char_id))
            char = r.scalar_one_or_none()
            if not char:
                return _FALLBACK.get(char_id, _FALLBACK["sweet"])
            r = await db.execute(_select(CharacterPersonaModel).where(CharacterPersonaModel.character_id == char_id))
            return _build_char(char, r.scalar_one_or_none())
    except Exception as e:
        _logger.debug("MySQL 不可用: %s", e)
        return _FALLBACK.get(char_id, _FALLBACK["sweet"])


async def list_characters() -> list[dict]:
    from backend.db.database import async_session
    try:
        async with async_session() as db:
            r = await db.execute(_select(CharacterModel).where(CharacterModel.is_active == True, CharacterModel.id != RETIRED_ID))
            chars = r.scalars().all()
            if chars:
                return [{"id":c.id,"name":c.name,"description":c.description,
                         "avatar":c.avatar,"group":getattr(c,'group','girlfriend')} for c in chars]
    except Exception:
        pass
    return [{"id":c,"name":v["name"],"description":v["description"],
             "avatar":v["avatar"],"group":v.get("group","girlfriend")}
            for c,v in _FALLBACK.items()]
