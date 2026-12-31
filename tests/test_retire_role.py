import importlib.util
import tempfile
import unittest
from pathlib import Path
from backend.roles import RETIRED_ID
from backend.retire_role import purge


@unittest.skipUnless(importlib.util.find_spec("sqlalchemy"), "needs SQLAlchemy")
class RetireRoleTests(unittest.TestCase):
    def test_dry_run_shared_audio_and_repeated_migration(self):
        import sqlalchemy as sa
        engine = sa.create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("1234567890.mp3", "abcdef1234.mp3"):
                (root / name).touch()
            with engine.begin() as db:
                for table, fields in [("characters","id"),("character_personas","character_id"),
                        ("conversations","id, character_id"),("messages","conversation_id,voice_url"),
                        ("chat_preference","character_id")]:
                    db.exec_driver_sql(f"CREATE TABLE {table} ({fields})")
                for role in [RETIRED_ID, "pure"]:
                    for table in ["characters","character_personas","chat_preference"]:
                        db.exec_driver_sql(f"INSERT INTO {table} VALUES (?)",(role,))
                    db.exec_driver_sql("INSERT INTO conversations VALUES (?,?)",(role,role))
                    db.exec_driver_sql("INSERT INTO messages VALUES (?,?)",(role,"/audio/1234567890.mp3"))
                db.exec_driver_sql("INSERT INTO messages VALUES (?,?)",(RETIRED_ID,"/audio/abcdef1234.mp3"))
            before = purge(engine,root)
            self.assertTrue((root / "abcdef1234.mp3").exists())
            self.assertEqual(before["messages"],2)
            self.assertEqual(before,purge(engine,root,True))
            self.assertFalse((root / "abcdef1234.mp3").exists())
            self.assertTrue((root / "1234567890.mp3").exists())
            self.assertEqual(sum(purge(engine,root,True).values()),0)
            with engine.connect() as db:
                self.assertEqual(db.exec_driver_sql("SELECT conversation_id FROM messages").all(),[("pure",)])
