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
    wanted = {"quiz_attempt_create", "quiz_attempt_pick", "quiz_attempt_consume", "quiz_public_questions"}
    nodes = [
        node for node in tree.body
        if (
            isinstance(node, ast.FunctionDef) and node.name in wanted
        ) or (
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "QUIZ_ATTEMPT_TTL"
                    for target in node.targets)
        )
    ]

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE quiz_attempts(
            id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, subject TEXT NOT NULL,
            chapter_id INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL,
            questions TEXT NOT NULL, selections TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL, consumed INTEGER NOT NULL DEFAULT 0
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
        {"q": "سؤال أول", "options": ["أ", "ب", "ج", "د"], "answer": 1, "explain": "شرح أول", "qid": 10},
        {"q": "سؤال ثان", "options": ["أ", "ب", "ج", "د"], "answer": 2, "explain": "شرح ثان", "qid": 11},
        {"q": "خطأ محفوظ", "options": ["أ", "ب", "ج", "د"], "answer": 1, "mid": 55},
        {"q": "خطأ محفوظ تم إصلاحه", "options": ["أ", "ب", "ج", "د"], "answer": 0, "mid": 56},
    ]


def submit_selections(namespace, uid, attempt_id, selections, expected_kind="any"):
    pick = namespace["quiz_attempt_pick"]
    for index, selected in enumerate(selections):
        result = pick(uid, attempt_id, index, selected, expected_kind)
        if result is None:
            return None
    return namespace["quiz_attempt_consume"](
        uid, attempt_id, "challenge" if expected_kind == "challenge" else "quiz"
    )


class ServerVerifiedQuizAttemptTests(unittest.TestCase):
    def setUp(self):
        self.ns, self.connection = load_attempt_helpers()

    def test_server_calculates_score_and_uses_server_owned_question_context(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 7, "chapter", sample_questions())
        result = submit_selections(self.ns, 100, attempt_id, [1, 0, 0, 0])
        self.assertEqual(result["score"], 2)
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["subject"], "math")
        self.assertEqual(result["chapter_id"], 7)
        self.assertEqual(result["kind"], "chapter")
        self.assertEqual([item["q"] for item in result["wrong"]], ["سؤال ثان"])
        self.assertEqual(result["fixed"], [56])

    def test_reopening_daily_challenge_replaces_unfinished_attempt(self):
        create = self.ns["quiz_attempt_create"]
        first = create(100, "biology", 0, "challenge", sample_questions())
        second = create(100, "biology", 0, "challenge", sample_questions())
        self.assertNotEqual(first, second)
        remaining = self.connection.execute(
            "SELECT id FROM quiz_attempts WHERE user_id=100 AND kind='challenge' AND consumed=0"
        ).fetchall()
        self.assertEqual([row["id"] for row in remaining], [second])

    def test_answer_keys_and_question_bank_ids_are_not_sent_to_browser(self):
        public = self.ns["quiz_public_questions"](sample_questions())
        self.assertEqual(len(public), 4)
        for question in public:
            self.assertNotIn("answer", question)
            self.assertNotIn("qid", question)
            self.assertNotIn("mid", question)
        self.assertEqual(public[0]["q"], "سؤال أول")
        self.assertEqual(public[0]["options"], ["أ", "ب", "ج", "د"])

    def test_attempt_is_bound_to_the_user(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "physics", 0, "normal", sample_questions())
        self.assertIsNone(self.ns["quiz_attempt_pick"](200, attempt_id, 0, 1))
        self.assertIsNone(self.ns["quiz_attempt_consume"](200, attempt_id, "quiz"))
        result = submit_selections(self.ns, 100, attempt_id, [1, 2, 1, 0])
        self.assertIsNotNone(result)

    def test_attempt_can_be_consumed_only_once(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        first = submit_selections(self.ns, 100, attempt_id, [1, 2, 1, 0])
        second = self.ns["quiz_attempt_consume"](100, attempt_id, "quiz")
        self.assertIsNotNone(first)
        self.assertIsNone(second)

    def test_challenge_attempt_cannot_be_used_for_regular_quiz_result(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "biology", 0, "challenge", sample_questions())
        self.assertIsNotNone(self.ns["quiz_attempt_pick"](100, attempt_id, 0, 1, "challenge"))
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, "quiz"))
        result = submit_selections(self.ns, 100, attempt_id, [1, 2, 1, 0], "challenge")
        self.assertIsNotNone(result)
        self.assertEqual(result["kind"], "challenge")

    def test_invalid_or_incomplete_selections_do_not_consume_attempt(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        self.assertIsNone(self.ns["quiz_attempt_pick"](100, attempt_id, 0, True))
        self.assertIsNone(self.ns["quiz_attempt_pick"](100, attempt_id, 0, 9))
        self.assertIsNone(self.ns["quiz_attempt_pick"](100, attempt_id, 1, 2))
        self.assertIsNone(self.ns["quiz_attempt_consume"](100, attempt_id, "quiz"))
        self.assertIsNotNone(submit_selections(self.ns, 100, attempt_id, [1, 2, 1, 0]))

    def test_selections_are_sequential_and_cannot_be_changed_after_locking(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        first = self.ns["quiz_attempt_pick"](100, attempt_id, 0, 1)
        repeat = self.ns["quiz_attempt_pick"](100, attempt_id, 0, 1)
        changed = self.ns["quiz_attempt_pick"](100, attempt_id, 0, 2)
        skipped = self.ns["quiz_attempt_pick"](100, attempt_id, 2, 1)
        self.assertTrue(first["correct"])
        self.assertEqual(first, repeat)
        self.assertIsNone(changed)
        self.assertIsNone(skipped)

    def test_expired_attempt_is_rejected_and_deleted(self):
        attempt_id = self.ns["quiz_attempt_create"](100, "math", 0, "normal", sample_questions())
        old = (datetime.utcnow() - timedelta(hours=5)).isoformat(timespec="seconds")
        self.connection.execute("UPDATE quiz_attempts SET created_at=? WHERE id=?", (old, attempt_id))
        self.connection.commit()
        self.assertIsNone(self.ns["quiz_attempt_pick"](100, attempt_id, 0, 1))
        row = self.connection.execute("SELECT 1 FROM quiz_attempts WHERE id=?", (attempt_id,)).fetchone()
        self.assertIsNone(row)

    def test_attempt_creation_rejects_invalid_answer_keys(self):
        questions = [{"q": "غير صالح", "options": ["أ", "ب"], "answer": 3}]
        self.assertIsNone(self.ns["quiz_attempt_create"](100, "math", 0, "normal", questions))


if __name__ == "__main__":
    unittest.main()
