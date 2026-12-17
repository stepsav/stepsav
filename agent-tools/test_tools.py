import unittest
from tools_demo import connect, request_callback, search


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.db = connect()
        self.addCleanup(self.db.close)
        self.db.executemany("INSERT INTO knowledge VALUES (?, ?, ?)", [
            ("a", "public-a", "Доставка за два дня"),
            ("b", "private-b", "Доставка в пятницу"),
        ])

    def callback(self, workspace="a", lead="demo", confirmed=True):
        return request_callback(self.db, workspace, "req-1", lead, confirmed=confirmed)

    def test_scope_before_returning_sources(self):
        self.assertEqual(search(self.db, "a", "доставка"), [
            {"source": "public-a", "excerpt": "Доставка за два дня"}
        ])
        self.assertEqual(search(self.db, "a", "пятницу"), [])

    def test_empty_and_fts_syntax(self):
        self.assertEqual(search(self.db, "a", '***"'), [])
        self.assertEqual(search(self.db, "a", "доставка OR пятницу"), [])

    def test_confirmation_required(self):
        self.assertEqual(self.callback(confirmed=False)["status"], "needs_confirmation")
        self.assertEqual(self.db.execute("SELECT count(*) FROM callbacks").fetchone()[0], 0)

    def test_replay_creates_one_record(self):
        self.assertEqual(self.callback(), self.callback())
        self.assertEqual(self.db.execute("SELECT count(*) FROM callbacks").fetchone()[0], 1)

    def test_conflicting_replay_rejected(self):
        self.callback()
        with self.assertRaises(ValueError):
            self.callback(lead="other")

    def test_workspaces_can_reuse_event_ids(self):
        self.assertNotEqual(self.callback()["id"], self.callback(workspace="b")["id"])
