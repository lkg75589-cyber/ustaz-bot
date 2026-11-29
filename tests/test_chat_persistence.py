import ast
import random
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_chat_functions(namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {
        "db_save_message", "_app_chat_id", "_chat_search_pattern",
        "api_chat", "api_chat_list",
    }
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace


class ChatPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            CREATE TABLE users(user_id INTEGER PRIMARY KEY, joined_at TEXT, last_seen TEXT);
            CREATE TABLE messages(
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,
                source TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE chat_titles(
                user_id INTEGER, chat_id INTEGER, title TEXT,
                updated_at TEXT, PRIMARY KEY(user_id,chat_id)
            );
            CREATE TABLE chat_pins(
                user_id INTEGER, chat_id INTEGER, pinned_at TEXT,
                PRIMARY KEY(user_id,chat_id)
            );
        """)
        self.conn.commit()

        @contextmanager
        def db():
            yield self.conn
            self.conn.commit()

        self.calls = []
        def ask_teacher(uid, message, *args, **kwargs):
            self.calls.append((uid, message, kwargs))
            if self.fail_generation:
                raise RuntimeError("model unavailable")
            return "جواب الأستاذ", []

        self.fail_generation = False
        namespace = {
            "db": db,
            "now_iso": lambda: "2026-11-28T17:00:00",
            "random": random,
            "heavy_api": lambda uid, fn: fn(),
            "ask_teacher": ask_teacher,
            "err": lambda message, status=400: {"error": message, "status": status},
            "fmt_sources": lambda hits: [],
            "STATS": {"requests": 0},
        }
        # Avoid probabilistic pruning in the real db_save_message helper.
        namespace["random"] = type("NoPrune", (), {"random": staticmethod(lambda: 1.0)})()
        self.ns = load_chat_functions(namespace)

    def tearDown(self):
        self.conn.close()

    def stored(self):
        return self.conn.execute(
            "SELECT role,content,source,chat_id FROM messages ORDER BY id"
        ).fetchall()

    def test_prompt_is_saved_before_model_and_assistant_after_success(self):
        result = self.ns["api_chat"](7, {"first_name": "طالب"}, {
            "message": "اشرح قانون نيوتن", "chat_id": 123
        })
        self.assertEqual(result["answer"], "جواب الأستاذ")
        rows = self.stored()
        self.assertEqual([(r["role"], r["content"]) for r in rows], [
            ("user", "اشرح قانون نيوتن"), ("assistant", "جواب الأستاذ")
        ])
        self.assertEqual(self.calls[0][2]["save"], False)
        self.assertEqual(self.calls[0][2]["history_before_id"], 1)

    def test_failed_model_keeps_prompt_searchable(self):
        self.fail_generation = True
        with self.assertRaises(RuntimeError):
            self.ns["api_chat"](7, {"first_name": "طالب"}, {
                "message": "ابحث عن التسارع المركزي", "chat_id": 555
            })
        rows = self.stored()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["role"], "user")
        result = self.ns["api_chat_list"](7, {}, {"q": "التسارع المركزي"})
        self.assertEqual([chat["id"] for chat in result["chats"]], [555])

    def test_message_id_is_returned_for_history_cutoff(self):
        message_id = self.ns["db_save_message"](9, "user", "سؤال", "miniapp", 900)
        self.assertEqual(message_id, 1)

    def test_image_prompt_is_saved_before_ocr_and_generation_is_not_double_saved(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("def api_ocr(")
        end = source.index("\ndef api_opinion(", start)
        body = source[start:end]
        self.assertLess(body.index('db_save_message(uid, "user"'), body.index("read_image_for_question(img, mime)"))
        self.assertIn("save=False", body)
        self.assertIn('db_save_message(uid, "assistant"', body)


class ChatPersistenceUiTests(unittest.TestCase):
    def test_failed_send_refreshes_history_and_chat_list(self):
        html = (SOURCE.parent / "index.html").read_text(encoding="utf-8")
        start = html.index("async function sendChat()")
        end = html.index("\nfunction fileToJpeg", start)
        send = html[start:end]
        self.assertIn("await syncChatHistory()", send)
        self.assertIn("await refreshChats()", send)

    def test_search_errors_are_visible_and_retryable(self):
        html = (SOURCE.parent / "index.html").read_text(encoding="utf-8")
        self.assertIn("S.chatListError", html)
        self.assertIn("retryChats", html)
        self.assertIn("data-act=\"retryChats\"", html)


if __name__ == "__main__":
    unittest.main()
