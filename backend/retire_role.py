"""Run offline with writers stopped. Dry-run unless --apply is passed."""
import argparse
import re
from pathlib import Path

from backend.roles import RETIRED_ID

# Child rows first, including installations without cascading foreign keys.
TARGETS = {
    "messages": "conversation_id IN (SELECT id FROM conversations WHERE character_id=:role)",
    "chat_preference": "character_id=:role",
    "character_personas": "character_id=:role",
    "conversations": "character_id=:role",
    "characters": "id=:role",
}


def purge(engine, folder: Path, apply=False):
    from sqlalchemy import text
    params = {"role": RETIRED_ID}
    files = set()
    with engine.begin() as conn:
        counts = {table: conn.scalar(text(f"SELECT COUNT(*) FROM {table} WHERE {predicate}"), params)
                  for table, predicate in TARGETS.items()}
        if not apply:
            return counts
        urls = set(conn.scalars(text("SELECT voice_url FROM messages WHERE " + TARGETS["messages"]), params))
        for table, predicate in TARGETS.items():
            conn.execute(text(f"DELETE FROM {table} WHERE {predicate}"), params)
        for url in urls:
            match = re.fullmatch(r"/audio/([0-9a-f]{10}\.mp3)", url or "")
            if match and not conn.scalar(text("SELECT 1 FROM messages WHERE voice_url=:url LIMIT 1"), {"url": url}):
                files.add(folder / match[1])
    # Never unlink on rollback. Report every filesystem failure to the operator.
    failures = []
    for file in files:
        try:
            file.unlink(missing_ok=True)
        except OSError:
            failures.append(str(file))
    if failures:
        raise OSError(f"数据库已清理，以下文件需单独清理 {failures}")
    return counts


if __name__ == "__main__":
    from backend.config import settings
    from sqlalchemy import create_engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print("已删除" if args.apply else "预计删除",
          purge(create_engine(settings.mysql_url_sync), Path("data/audio"), args.apply))
