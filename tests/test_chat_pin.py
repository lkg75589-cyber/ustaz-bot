import ast
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_pin_api():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "api_chat_pin"
    )
    namespace = {
        "_app_chat_id": lambda body: (
            int(body.get("chat_id"))
            if str(body.get("chat_id", "")).isdigit() and int(body.get("chat_id")) > 0
            else None
        ),
        "err": lambda message, status=400: {
            "ok": False, "error": message, "status": status
        },
        "now_iso": lambda: "2026-11-28T12:00:00",
        "db_event": lambda *args: None,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["api_chat_pin"]


class ChatPinApiTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.row_factory = sqlite3.Row
        self.con.executescript(
            """
            CREATE TABLE messages(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE chat_pins(
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                pinned_at TEXT NOT NULL,
                PRIMARY KEY(user_id, chat_id)
            );
            INSERT INTO messages(user_id, chat_id, role, content, source, created_at)
            VALUES(7, 123, 'user', 'مرحبا', 'miniapp', '2026-11-28T10:00:00');
            """
        )

        @contextmanager
        def db():
            try:
                yield self.con
                self.con.commit()
            except Exception:
                self.con.rollback()
                raise

        self.pin_api = load_pin_api()
        self.pin_api.__globals__["db"] = db

    def tearDown(self):
        self.con.close()

    def test_pins_existing_conversation(self):
        result = self.pin_api(7, {}, {"chat_id": 123, "pinned": True})
        self.assertTrue(result["ok"])
        self.assertTrue(result["pinned"])
        row = self.con.execute(
            "SELECT user_id, chat_id FROM chat_pins"
        ).fetchone()
        self.assertEqual((row["user_id"], row["chat_id"]), (7, 123))

    def test_unpins_existing_conversation(self):
        self.pin_api(7, {}, {"chat_id": 123, "pinned": True})
        result = self.pin_api(7, {}, {"chat_id": 123, "pinned": False})
        self.assertTrue(result["ok"])
        self.assertFalse(result["pinned"])
        self.assertEqual(
            self.con.execute("SELECT COUNT(*) FROM chat_pins").fetchone()[0], 0
        )

    def test_rejects_another_users_conversation(self):
        result = self.pin_api(8, {}, {"chat_id": 123, "pinned": True})
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 404)
        self.assertEqual(
            self.con.execute("SELECT COUNT(*) FROM chat_pins").fetchone()[0], 0
        )

    def test_rejects_invalid_chat_id(self):
        result = self.pin_api(7, {}, {"chat_id": "not-an-id", "pinned": True})
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 400)

    def test_only_boolean_true_pins(self):
        result = self.pin_api(7, {}, {"chat_id": 123, "pinned": "true"})
        self.assertTrue(result["ok"])
        self.assertFalse(result["pinned"])


if __name__ == "__main__":
    unittest.main()
