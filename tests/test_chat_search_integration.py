import ast
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_chat_list_api(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    nodes = [
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name in {"_chat_search_pattern", "api_chat_list"}
    ]
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["api_chat_list"]


class ChatSearchIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            CREATE TABLE messages(
                id INTEGER PRIMARY KEY, user_id INTEGER, chat_id INTEGER,
                role TEXT, content TEXT, source TEXT, created_at TEXT
            );
            CREATE TABLE chat_titles(
                user_id INTEGER, chat_id INTEGER, title TEXT,
                updated_at TEXT, PRIMARY KEY(user_id, chat_id)
            );
            CREATE TABLE chat_pins(
                user_id INTEGER, chat_id INTEGER, pinned_at TEXT,
                PRIMARY KEY(user_id, chat_id)
            );
        """)
        self.conn.executemany(
            "INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
            [
                (1, 7, 101, "user", "سؤال عن centripetal motion", "miniapp", "t1"),
                (2, 7, 101, "assistant", "Centripetal acceleration keeps a body on a circular path", "miniapp", "t2"),
                (3, 7, 202, "user", "ملاحظات عامة لا تحتوي كلمات البحث", "miniapp", "t3"),
                (4, 8, 303, "user", "centripetal motion in another account", "miniapp", "t4"),
                (5, 7, 404, "user", "السعر 50% تماماً", "miniapp", "t5"),
                (6, 7, 405, "user", "السعر 50XYZ", "miniapp", "t6"),
                (7, 7, 606, "user", "centripetal message from Telegram", "telegram", "t7"),
            ],
        )
        self.conn.execute(
            "INSERT INTO chat_titles(user_id,chat_id,title,updated_at) VALUES(7,202,'قوانين نيوتن المهمة','t8')"
        )
        # More than 80 newer conversations: a matching old chat must still be found by search.
        for offset in range(90):
            chat_id = 1000 + offset
            msg_id = 8 + offset
            self.conn.execute(
                "INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
                (msg_id, 7, chat_id, "user", f"محادثة حديثة رقم {offset}", "miniapp", f"t{msg_id}"),
            )
        self.conn.commit()

        @contextmanager
        def db():
            yield self.conn

        self.api = load_chat_list_api({"db": db})

    def tearDown(self):
        self.conn.close()

    def test_finds_old_chat_by_assistant_message_without_crossing_accounts(self):
        result = self.api(7, {}, {"q": "centripetal"})
        self.assertEqual([chat["id"] for chat in result["chats"]], [101])

    def test_finds_chat_by_custom_title(self):
        result = self.api(7, {}, {"q": "قوانين نيوتن"})
        self.assertEqual([chat["id"] for chat in result["chats"]], [202])
        self.assertEqual(result["chats"][0]["title"], "قوانين نيوتن المهمة")

    def test_like_wildcards_are_treated_literally(self):
        result = self.api(7, {}, {"q": "50%"})
        self.assertEqual([chat["id"] for chat in result["chats"]], [404])

    def test_empty_query_preserves_recent_80_limit(self):
        result = self.api(7, {}, {"q": ""})
        self.assertEqual(len(result["chats"]), 80)
        self.assertNotIn(101, [chat["id"] for chat in result["chats"]])


if __name__ == "__main__":
    unittest.main()
