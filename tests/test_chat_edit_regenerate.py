import ast
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_rerun_helper(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "_rerun_last_chat_answer"
    )
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["_rerun_last_chat_answer"]


class ChatEditAndRegenerateTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            "CREATE TABLE messages(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, "
            "chat_id INTEGER, role TEXT, content TEXT, source TEXT, created_at TEXT)"
        )
        self.conn.executemany(
            "INSERT INTO messages(user_id,chat_id,role,content,source,created_at) VALUES(?,?,?,?,?,?)",
            [
                (7, 123, "user", "السؤال الأصلي", "miniapp", "t1"),
                (7, 123, "assistant", "الجواب القديم", "miniapp", "t2"),
                (7, 456, "user", "محادثة ثانية", "miniapp", "t3"),
                (8, 123, "user", "حساب آخر", "miniapp", "t4"),
            ],
        )
        self.conn.commit()
        self.calls = []

        @contextmanager
        def db():
            yield self.conn
            self.conn.commit()

        def ask_teacher(uid, question, *args, **kwargs):
            self.calls.append((uid, question, kwargs))
            return "جواب جديد", []

        self.ns = {
            "db": db,
            "_app_chat_id": lambda body: int(body.get("chat_id") or 0) if int(body.get("chat_id") or 0) > 0 else None,
            "err": lambda message, status=400: {"error": message, "status": status},
            "ask_teacher": ask_teacher,
            "heavy_api": lambda uid, fn: fn(),
            "fmt_sources": lambda hits: [],
            "now_iso": lambda: "t5",
            "STATS": {"requests": 0},
        }
        self.rerun = load_rerun_helper(self.ns)

    def tearDown(self):
        self.conn.close()

    def rows(self):
        return self.conn.execute(
            "SELECT user_id,chat_id,role,content,source FROM messages "
            "WHERE user_id=7 AND chat_id=123 AND source='miniapp' ORDER BY id"
        ).fetchall()

    def test_edit_replaces_latest_question_and_answer(self):
        result = self.rerun(7, {}, {"chat_id": 123, "message_id": 1}, "السؤال المعدّل")
        self.assertEqual(result["answer"], "جواب جديد")
        self.assertEqual([(r["role"], r["content"]) for r in self.rows()], [
            ("user", "السؤال المعدّل"), ("assistant", "جواب جديد")
        ])
        self.assertEqual(self.calls[0][2]["history_before_id"], 1)
        self.assertTrue(self.calls[0][2]["nocache"])
        self.assertFalse(self.calls[0][2]["save"])

    def test_regenerate_keeps_original_question(self):
        result = self.rerun(7, {}, {"chat_id": 123, "message_id": 1})
        self.assertTrue(result["answer"])
        self.assertEqual(self.rows()[0]["content"], "السؤال الأصلي")
        self.assertEqual(self.rows()[1]["content"], "جواب جديد")

    def test_rejects_message_from_another_account(self):
        result = self.rerun(8, {}, {"chat_id": 123, "message_id": 1})
        self.assertEqual(result["status"], 404)
        self.assertEqual(self.calls, [])

    def test_rejects_non_latest_user_message(self):
        self.conn.execute(
            "INSERT INTO messages(user_id,chat_id,role,content,source,created_at) "
            "VALUES(7,123,'user','سؤال أحدث','miniapp','t6')"
        )
        self.conn.commit()
        result = self.rerun(7, {}, {"chat_id": 123, "message_id": 1}, "محاولة تعديل قديم")
        self.assertEqual(result["status"], 409)
        self.assertEqual(self.calls, [])

    def test_provider_failure_does_not_mutate_saved_history(self):
        before = [(r["role"], r["content"]) for r in self.rows()]
        def fail(*args, **kwargs):
            raise RuntimeError("provider unavailable")
        self.ns["ask_teacher"] = fail
        with self.assertRaises(RuntimeError):
            self.rerun(7, {}, {"chat_id": 123, "message_id": 1}, "سؤال جديد")
        after = [(r["role"], r["content"]) for r in self.rows()]
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
