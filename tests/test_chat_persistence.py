import ast
import random as random_module
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_chat_api(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"db_save_message", "api_chat"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["api_chat"], namespace["db_save_message"]


class ChatPromptPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE users(user_id INTEGER PRIMARY KEY, joined_at TEXT, last_seen TEXT)"
        )
        self.conn.execute(
            "CREATE TABLE messages(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, "
            "chat_id INTEGER, role TEXT, content TEXT, source TEXT, created_at TEXT)"
        )
        self.conn.commit()
        self.calls = []

        @contextmanager
        def db():
            yield self.conn
            self.conn.commit()

        def ask_teacher(uid, message, *args, **kwargs):
            self.calls.append((uid, message, kwargs))
            if self.fail_provider:
                raise RuntimeError("model unavailable")
            return "جواب الأستاذ", []

        self.fail_provider = False
        self.ns = {
            "db": db,
            "now_iso": lambda: "2026-11-28T00:00:00",
            "random": SimpleNamespace(random=lambda: 1.0),
            "_app_chat_id": lambda body: int(body.get("chat_id") or 0),
            "err": lambda message, status=400: {"error": message, "status": status},
            "ask_teacher": ask_teacher,
            "fmt_sources": lambda hits: [],
            "STATS": {"requests": 0},
            "heavy_api": lambda uid, fn: fn(),
        }
        self.api, self.save_message = load_chat_api(self.ns)

    def tearDown(self):
        self.conn.close()

    def messages(self):
        return self.conn.execute(
            "SELECT id,role,content,source FROM messages "
            "WHERE user_id=7 AND chat_id=123 ORDER BY id"
        ).fetchall()

    def test_prompt_is_saved_before_generation_and_answer_is_saved_once(self):
        result = self.api(7, {"first_name": "طالب"}, {"chat_id": 123, "message": "اشرح قانون نيوتن"})
        self.assertEqual(result["answer"], "جواب الأستاذ")
        rows = self.messages()
        self.assertEqual([(r[1], r[2], r[3]) for r in rows], [
            ("user", "اشرح قانون نيوتن", "miniapp"),
            ("assistant", "جواب الأستاذ", "miniapp"),
        ])
        self.assertFalse(self.calls[0][2]["save"])
        self.assertEqual(self.calls[0][2]["history_before_id"], rows[0][0])

    def test_prompt_remains_saved_when_model_provider_fails(self):
        self.fail_provider = True
        with self.assertRaisesRegex(RuntimeError, "model unavailable"):
            self.api(7, {"first_name": "طالب"}, {"chat_id": 123, "message": "سؤال ما حصل جواب"})
        rows = self.messages()
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0][1], rows[0][2]), ("user", "سؤال ما حصل جواب"))

    def test_message_save_returns_stable_database_id(self):
        message_id = self.save_message(7, "user", "رسالة محفوظة", "miniapp", 123)
        self.assertIsInstance(message_id, int)
        self.assertGreater(message_id, 0)
        row = self.conn.execute("SELECT content FROM messages WHERE id=?", (message_id,)).fetchone()
        self.assertEqual(row[0], "رسالة محفوظة")


if __name__ == "__main__":
    unittest.main()
