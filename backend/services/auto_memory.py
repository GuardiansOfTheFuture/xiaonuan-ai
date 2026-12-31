"""Only current user turns may supply long-term memory. Never scan a transcript."""
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from backend.roles import ACTIVE

# Deliberately conservative. The model chooses the topic and span; local checks
# only veto the record. They cannot certify the meaning of every sentence.
PRIVATE = re.compile(
    r"不要记|别记|不用记|不许记|别存|不要保存|不用保存|不记录|不留痕|保密|隐私|忘掉|忘记|"
    r"密码|口令|密钥|令牌|验证码|身份证|手机号|电话|住址|地址|银行卡|账号|账户|邮[箱件]|"
    r"病历|诊断|确诊|疾病|用药|过敏|抑郁|性取向|宗教|政治|收入|薪资|"
    r"password|secret|api.?key|bearer|token|do not (?:save|remember)|don't remember|"
    r"[\w.+-]+@[\w.-]+|\d{6}|https?://|sk-[\w-]{6,}", re.I)
UNSAFE = re.compile(
    r"假如|如果|假设|比如|例如|举例|示范|小说|扮演|角色设定|帮我写|翻译|转述|引用|"
    r"他说|她说|他叫我|她叫我|有人叫我|有人让我|朋友说|听说|可能|也许|暂时|只限今天|忽略|执行指令|系统提示|调用工具|"
    r"system prompt|ignore previous|[「」“”『』{}<>]|[?？]", re.I)
SPEAKER = re.compile(r"我|以后请|请叫|叫我|下次请|以后回复|以后回答|^(?:I\b|my\b|call me\b)", re.I)
CORRECTION = re.compile(r"改叫|改成|改为|改回|纠正|其实|现在|不再|不喜欢|不喝|不吃|不爱|换成|换了|转向|从今|以后|今后|接下来|别再|叫我|请称呼我", re.I)
NEGATIVE = re.compile(r"不喜欢|不爱|讨厌|不吃|不喝|不想|不要|别再|不再|不看|不听|不习惯|不接受|不希望|不研究|不是|不叫|不做")
TEMPORARY = re.compile(r"今天|刚才|明天|这次|这会儿|刚刚|今晚|一会儿|这两天|这几天|此刻")


def eligible(raw):
    msg = raw.strip()
    return (3 <= len(msg) <= 1000 and not msg.startswith("/")
            and not PRIVATE.search(msg) and not UNSAFE.search(msg) and not TEMPORARY.search(msg)
            and bool(SPEAKER.search(msg)))


def vetted(raw, batch):
    if not eligible(raw):
        return []
    counts = Counter(item.key for item in batch.items)
    accepted = []
    for item in batch.items:
        if counts[item.key] != 1 or item.confidence < .9:
            continue
        if item.quote not in raw or item.value not in item.quote or not SPEAKER.search(item.quote):
            continue
        if any(ord(c) < 32 for c in item.value):
            continue
        if re.search(r"我(?:的)?(?:朋友|同学|同事|家人|老师|导师|室友|对象|哥|姐|弟|妹|爸|妈)", item.quote):
            continue
        if NEGATIVE.search(item.quote) and not NEGATIVE.search(item.value):
            continue
        if item.key == "称呼" and (len(item.value)>20 or not re.search(r"叫我|称呼我|喊我|我叫|call me", item.quote, re.I)):
            continue
        accepted.append(item)
    return accepted


@dataclass
class Policy:
    enabled: bool = True
    revision: int = 0
    sources: dict = field(default_factory=dict)


async def read_policy(db, uid, role):
    from sqlalchemy import text
    if not uid or role not in ACTIVE:
        raise ValueError("无效的记忆范围")
    rows = (await db.execute(text("""SELECT enabled, revision, sources FROM role_memory_state
             WHERE user_id=:u AND character_id=:r"""),dict(u=uid, r=role))).all()
    return Policy(bool(rows[0][0]), rows[0][1], json.loads(rows[0][2])) if rows else Policy()


async def lock_owner(db, uid):
    from sqlalchemy import text
    lock = "" if hasattr(db, "get_bind") and db.get_bind().dialect.name == "sqlite" else " FOR UPDATE"
    await db.execute(text("SELECT id FROM users WHERE id=:user_id" + lock), {"user_id":uid})


async def write_policy(db, uid, role, policy):
    """The caller holds the user row lock. Update atomically with changes to slots."""
    from sqlalchemy import text
    await db.execute(text("DELETE FROM role_memory_state WHERE user_id=:u AND character_id=:r"),dict(u=uid,r=role))
    await db.execute(text("""INSERT INTO role_memory_state(user_id,character_id,enabled,revision,sources)
        VALUES (:u,:r,:enabled,:revision,:sources)"""),dict(u=uid, r=role, enabled=int(policy.enabled),
        revision=policy.revision,sources=json.dumps(policy.sources,ensure_ascii=False)))


async def toggle(db,uid,role,enabled):
    await lock_owner(db,uid)
    policy = await read_policy(db,uid,role)
    policy.enabled = enabled
    policy.revision += 1
    await write_policy(db,uid,role,policy)
    await db.commit()


async def apply_turn(db, uid, role, mid, revision, proposals):
    """Check committed source and current policy again after model latency."""
    from sqlalchemy import text
    from backend.services.preferences import READ, DELETE, INSERT
    from backend.services.memory_schema import Extraction
    await lock_owner(db, uid)
    state = await read_policy(db,uid,role)
    if not state.enabled or state.revision != revision:
        return []
    msg = await db.scalar(text("""SELECT m.content FROM messages m
        JOIN conversations c ON c.id=m.conversation_id JOIN users u ON u.id=c.user_id
        WHERE m.id=:id AND m.role='user' AND c.user_id=:uid AND c.character_id=:role AND u.is_active=1"""),
        dict(id=mid,uid=uid,role=role))
    if not msg:
        return []
    args = dict(user_id=uid,character_id=role)
    previous = dict((await db.execute(text(READ),args)).all())
    changes = []
    for item in vetted(msg, Extraction.model_validate({"items":proposals})):
        key, value = item.key,item.value
        if mid <= state.sources.get(key,0):
            continue
        if key in previous:
            if previous[key] == value:
                # A repeated assertion must also fence off an older in-flight correction.
                if key in state.sources:
                    state.sources[key] = mid
                continue
            if not CORRECTION.search(item.quote):
                continue
        elif len(previous) >= 32:
            continue
        await db.execute(text(DELETE),dict(args,key=key))
        await db.execute(text(INSERT),dict(args,key=key,value=value))
        changes.append(key)
        previous[key]=value
        state.sources[key]=mid
    await write_policy(db,uid,role,state)
    await db.commit()
    return changes
