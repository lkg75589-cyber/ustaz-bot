import ast
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_history_api(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "api_chat_history"
    )
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["api_chat_history"]


class ChatHistoryWindowTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            "CREATE TABLE messages(id INTEGER PRIMARY KEY, user_id INTEGER, chat_id INTEGER, "
            "role TEXT, content TEXT, source TEXT, created_at TEXT)"
        )
        self.conn.executemany(
            "INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
            [(i, 7, 123, "user" if i % 2 else "assistant", f"msg-{i}", "miniapp", f"t{i}") for i in range(1, 131)]
        )
        self.conn.commit()

        @contextmanager
        def db():
            yield self.conn

        self.api = load_history_api({
            "db": db,
            "_app_chat_id": lambda body: int(body.get("chat_id") or 0),
            "err": lambda message, status=400: {"error": message, "status": status},
            "display_history_content": lambda content: str(content or "").split("\\n\\n[النص المستخرج من الصورة - سياق داخلي]\\n", 1)[0],
        })

    def tearDown(self):
        self.conn.close()

    def test_returns_latest_120_messages_in_chronological_order_with_ids(self):
        result = self.api(7, {}, {"chat_id": 123})
        messages = result["messages"]
        self.assertEqual(len(messages), 120)
        self.assertEqual(messages[0]["id"], 11)
        self.assertEqual(messages[-1]["id"], 130)
        self.assertEqual(messages[0]["content"], "msg-11")
        self.assertEqual(messages[-1]["content"], "msg-130")


if __name__ == "__main__":
    unittest.main()
