import ast
import json
import re
import secrets
import sqlite3
import unittest
from datetime import datetime, timedelta
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_attempt_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"quiz_attempt_create", "quiz_attempt_consume"}
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
        or isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "QUIZ_ATTEMPT_TTL"
            for target in node.targets
        )
    ]

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE quiz_attempts(
            id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, subject TEXT NOT NULL,
            chapter_id INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL,
            questions TEXT NOT NULL, created_at TEXT NOT NULL,
            consumed INTEGER NOT NULL DEFAULT 0
        )
    """)
    connection.commit()

    class Database:
        def __enter__(self):
            return connection

        def __exit__(self, exc_type, exc, tb):
            if exc_type:
                connection.rollback()
            else:
                connection.commit()
            return False

    namespace = {
        "db": Database,
        "json": json,
        "re": re,
        "secrets": secrets,
        "datetime": datetime,
        "timedelta": timedelta,
        "now_iso": lambda: datetime.utcnow().isoformat(timespec="seconds"),
        "SUBJECTS": {"general": {}, "math": {}, "physics": {}, "biology": {}},
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace, connection


def sample_questions():
    return [
        {"q": "سؤال أول", "options": ["أ", "ب", "ج", "د"], "answer": 1, "explain": "شرح أول"},
        {"q": "سؤال ثان", "options": ["أ", "ب", "ج", "د"], "answer": 2, "explain": "شرح ثان"},
        {"q": "خطأ محفوظ", "options": ["أ", "ب", "ج", "د"], "answer": 1, "mid": 55},
        {"q": "خطأ محفوظ تم إصلاحه", "options": ["أ", "ب", "ج", "د"], "answer": 0, "mid": 56},
    ]


class ServerVerifiedQuizAttemptTests(unittest.TestCase):
    def setUp(self):
        self.ns, self.connection = load_attempt_helpers()

    def test_server_calculates_score_and_uses_server_owned_question_context(self):
        create = self.ns["quiz_attempt_create"]
        consume = self.ns["quiz_attempt_consume"]
        attempt_id = create(100, "math", 7, "chapter", sample_questions())
        self.assertTrue(attempt_id)

        # Ignore any score/subject the client might try to invent: only these selections are evaluated.
        result = consume(100, attempt_id, [1, 0, 0, 0], "quiz")
        self.assertEqual(result["score"], 2)
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["subject"], "math")
        self.assertEqual(result["chapter_id"], 7)
        self.assertEqual(result["kind"], "chapter")
        self.assertEqual([item["q"] for item in result["wrong"]], ["سؤال ثان"])
        self.assertEqual(result["fixed"], [56])

    def test_attempt_is_bound_to_the_user(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "physics", 0, "normal", sample_questions())
        self.assertIsNone(self.ns["quiz_attempt_consume"](200, attempt_id, [1, 2, 1, 0], "quiz"))
        self.assertIsNotNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 0], "quiz"))

    def test_attempt_can_be_consumed_only_once(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        first = self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 0], "quiz")
        second = self.ns["quiz_attempt_consume"](100, attempt_id, [0, 0, 0, 0], "quiz")
        self.assertIsNotNone(first)
        self.assertIsNone(second)

    def test_challenge_attempt_cannot_be_used_for_regular_quiz_result(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "biology", 0, "challenge", sample_questions())
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 0], "quiz"))
        self.assertIsNotNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 0], "challenge"))

    def test_invalid_or_incomplete_selections_do_not_consume_attempt(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2], "quiz"))
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, True], "quiz"))
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 4], "quiz"))
        self.assertIsNotNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 0], "quiz"))

    def test_expired_attempt_is_rejected_and_deleted(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        old = (datetime.utcnow() - timedelta(hours=5)).isoformat(timespec="seconds")
        self.connection.execute("UPDATE quiz_attempts SET created_at=? WHERE id=?", (old, attempt_id))
        self.connection.commit()
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, [1, 2, 1, 0], "quiz"))
        row = self.connection.execute("SELECT 1 FROM quiz_attempts WHERE id=?", (attempt_id,)).fetchone()
        self.assertIsNone(row)

    def test_attempt_creation_rejects_invalid_answer_keys(self):
        questions = [{"q": "غير صالح", "options": ["أ", "ب"], "answer": 3}]
        self.assertIsNone(self.ns["quiz_attempt_create"](100, "math", 0, "normal", questions))


if __name__ == "__main__":
    unittest.main()
