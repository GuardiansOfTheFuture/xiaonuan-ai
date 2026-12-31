"""Supply explicit offsets for chat timestamps without changing stored values."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def database_zone(db: AsyncSession) -> timezone:
    # DATETIME columns use database CURRENT_TIMESTAMP. The host or phone may use
    # another zone. SQLite is UTC. Our MySQL instances use fixed offsets.
    if db.get_bind().dialect.name not in {"mysql", "mariadb"}:
        return timezone.utc
    offset = await db.scalar(text("SELECT TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), NOW())"))
    return timezone(timedelta(seconds=offset or 0))


def chat_time(value: str | datetime | None, zone: timezone) -> str:
    if not value:
        return ""
    when = datetime.fromisoformat(value) if isinstance(value, str) else value
    if when.tzinfo is None:
        when = when.replace(tzinfo=zone)
    return when.isoformat()
