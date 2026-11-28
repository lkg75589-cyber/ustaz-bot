import ast
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_history_helpers(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    nodes = [
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name in {"db_history", "db_history_before"}
    ]
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace


class ChatMemoryIsolationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            "CREATE TABLE messages(id INTEGER PRIMARY KEY, user_id INTEGER, chat_id INTEGER, "
            "role TEXT, content TEXT, source TEXT, created_at TEXT)"
        )
        self.conn.executemany(
            "INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
            [
                (1, 7, 101, "user", "موضوع المحادثة الأولى", "miniapp", "t1"),
                (2, 7, 101, "assistant", "جواب المحادثة الأولى", "miniapp", "t2"),
                (3, 7, 202, "user", "موضوع المحادثة الثانية", "miniapp", "t3"),
                (4, 8, 101, "user", "محادثة مستخدم آخر", "miniapp", "t4"),
                (5, 7, 101, "user", "رسالة تيليجرام", "telegram", "t5"),
            ],
        )
        self.conn.commit()

        @contextmanager
        def db():
            yield self.conn

        self.ns = load_history_helpers({"db": db})

    def tearDown(self):
        self.conn.close()

    def test_history_is_scoped_by_user_chat_and_source(self):
        rows = self.ns["db_history"](7, 101, 10, source="miniapp")
        self.assertEqual([r["content"] for r in rows], [
            "موضوع المحادثة الأولى", "جواب المحادثة الأولى"
        ])

    def test_history_before_id_excludes_current_and_later_messages(self):
        rows = self.ns["db_history_before"](7, 101, 2, 10, source="miniapp")
        self.assertEqual([r["content"] for r in rows], ["موضوع المحادثة الأولى"])

    def test_new_conversation_does_not_read_previous_conversation(self):
        rows = self.ns["db_history"](7, 202, 10, source="miniapp")
        self.assertEqual([r["content"] for r in rows], ["موضوع المحادثة الثانية"])


if __name__ == "__main__":
    unittest.main()
