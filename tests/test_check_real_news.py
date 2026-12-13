import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from main import init_db


class DeliveryCheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def run_check(self, path):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "check_real_news.py")],
            env=dict(os.environ, DB_PATH=str(path)), text=True, capture_output=True,
        )

    def test_read_the_selected_snapshot_even_with_uri_characters(self):
        history = self.directory / "events.db"
        snapshot = self.directory / "events.db#snapshot?100%"
        with closing(sqlite3.connect(history)) as con:
            init_db(con, [])
            con.execute("""INSERT INTO events
                (id,title,canonical_title,source,category,priority,trust,discovered,last_seen)
                VALUES ('1','Fixture story','fixture','sample','general','P2','A',0,0)""")
            con.execute("""INSERT INTO outbox (event_id,priority,due_at,status,telegram_message_id,sent_at)
                VALUES ('1','P2',0,'sent',123,60)""")
            con.commit()
        with closing(sqlite3.connect(snapshot)) as con:
            init_db(con, [])

        selected = self.run_check(snapshot)
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.assertTrue(selected.stdout.startswith("NOT YET CONFIRMED"), selected.stdout)
        original = self.run_check(history)
        self.assertEqual(original.returncode, 0, original.stderr)
        self.assertIn("id=123", original.stdout)

    def test_uninitialized_database_reports_a_read_error(self):
        path = self.directory / "empty.db"
        path.touch()
        result = self.run_check(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(path), result.stderr)
        self.assertIn("no such table", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(path.stat().st_size, 0)
