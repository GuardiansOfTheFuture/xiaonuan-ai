"""Compare shipped personas to new installations without connecting to a live database."""
import importlib.util
import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path

from backend.roles import ACTIVE


class DefaultRoles(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("sqlalchemy"), "needs SQLAlchemy")
    def test_install_and_fallback_agree(self):
        from backend.models.character import _FALLBACK

        sql = (Path(__file__).resolve().parents[1] / "sql/seed.sql").read_text("utf-8")
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE characters (id, name, avatar, voice, tts_model, `group`, description);
                CREATE TABLE character_personas (character_id, base_prompt, emotion_styles, intent_styles);
            """)
            for statement in sql.split(";"):
                if "INSERT INTO characters " in statement or "INSERT INTO character_personas " in statement:
                    db.execute(statement)
            rows = db.execute("""
                SELECT c.id, c.name, c.description, p.base_prompt, p.emotion_styles, p.intent_styles
                FROM characters c JOIN character_personas p ON p.character_id=c.id
            """).fetchall()
        self.assertCountEqual([r[0] for r in rows], ACTIVE)
        for cid, name, description, prompt, emotion, intent in rows:
            role = _FALLBACK[cid]
            self.assertEqual(role["name"], name)
            self.assertEqual(role["description"], description)
            self.assertEqual(role["base_persona"], prompt)
            self.assertEqual(role["emotion_styles"], json.loads(emotion))
            self.assertEqual(role["intent_styles"], json.loads(intent))
