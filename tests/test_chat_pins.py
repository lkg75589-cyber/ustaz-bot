import ast
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_pin_api(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "api_chat_pin"
    )
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["api_chat_pin"]


class ChatPinApiTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE messages(user_id INTEGER, chat_id INTEGER, source TEXT)"
        )
        self.conn.execute(
            "CREATE TABLE chat_pins(user_id INTEGER, chat_id INTEGER, pinned_at TEXT, "
            "PRIMARY KEY(user_id, chat_id))"
        )
        self.conn.execute(
            "INSERT INTO messages(user_id,chat_id,source) VALUES(7,123,'miniapp')"
        )
        self.conn.commit()

        @contextmanager
        def db():
            yield self.conn
            self.conn.commit()

        def chat_id(body):
            try:
                value = int(body.get("chat_id"))
            except (TypeError, ValueError):
                return None
            return value if value > 0 else None

        namespace = {
            "db": db,
            "_app_chat_id": chat_id,
            "err": lambda message, status=400: {"error": message, "status": status},
            "now_iso": lambda: "2026-11-28T00:00:00",
            "db_event": lambda *args: None,
        }
        self.api = load_pin_api(namespace)

    def tearDown(self):
        self.conn.close()

    def test_pins_owned_conversation(self):
        result = self.api(7, {}, {"chat_id": 123, "pinned": True})
        self.assertEqual(result, {"ok": True, "chat_id": 123, "pinned": True})
        row = self.conn.execute(
            "SELECT user_id,chat_id FROM chat_pins"
        ).fetchone()
        self.assertEqual(row, (7, 123))

    def test_unpins_owned_conversation(self):
        self.conn.execute(
            "INSERT INTO chat_pins(user_id,chat_id,pinned_at) VALUES(7,123,'then')"
        )
        result = self.api(7, {}, {"chat_id": 123, "pinned": False})
        self.assertEqual(result["pinned"], False)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM chat_pins").fetchone()[0], 0
        )

    def test_rejects_conversation_owned_by_another_user(self):
        result = self.api(8, {}, {"chat_id": 123, "pinned": True})
        self.assertEqual(result["status"], 404)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM chat_pins").fetchone()[0], 0
        )

    def test_rejects_non_boolean_pin_state(self):
        result = self.api(7, {}, {"chat_id": 123, "pinned": "true"})
        self.assertEqual(result["status"], 400)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM chat_pins").fetchone()[0], 0
        )

    def test_rejects_invalid_chat_id(self):
        result = self.api(7, {}, {"chat_id": -1, "pinned": True})
        self.assertEqual(result["status"], 400)


if __name__ == "__main__":
    unittest.main()
