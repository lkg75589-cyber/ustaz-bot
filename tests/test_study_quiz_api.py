"""Unit tests for the reviewed-question quiz API without importing or starting the bot."""
import ast
from pathlib import Path
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot.py"


def load_api_quiz():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"api_quiz", "quiz_public_questions"}
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    namespace = {
        "_subj": lambda body: body.get("subject", "") if body.get("subject") in {"math", "physics"} else "",
        "_API_HITS": {},
        "hit_limited": lambda *args, **kwargs: False,
        "err": lambda message, code=400: {"error": message, "_code": code},
        "qb_pick": Mock(return_value=[{
            "q": "سؤال تجريبي",
            "options": ["أ", "ب", "ج", "د"],
            "answer": 1,
            "explain": "شرح",
        }]),
        "chapter_get": lambda chapter_id: {
            7: {"id": 7, "subject": "math", "title": "الفصل الأول"},
            8: {"id": 8, "subject": "physics", "title": "فصل فيزياء"},
        }.get(chapter_id),
        "set_ctx": Mock(),
        "quiz_attempt_create": Mock(return_value="attempt-test"),
        "STATS": {"quizzes": 0},
        "subj_name": lambda subject: {"math": "الرياضيات", "physics": "الفيزياء"}.get(subject, "عام"),
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["api_quiz"], namespace


class ApiQuizTests(unittest.TestCase):
    def setUp(self):
        self.api, self.ns = load_api_quiz()

    def test_uses_reviewed_bank_and_records_chapter_context(self):
        result = self.api(44, {}, {
            "subject": "math",
            "chapter_ids": [7],
            "count": 5,
        })
        self.assertEqual(result["questions"][0]["q"], "سؤال تجريبي")
        self.assertTrue(result["grounded"])
        self.assertEqual(result["chapter_id"], 7)
        self.assertEqual(result["attempt_id"], "attempt-test")
        self.ns["quiz_attempt_create"].assert_called_once_with(
            44, "math", 7, "chapter", self.ns["qb_pick"].return_value
        )
        self.assertNotIn("answer", result["questions"][0])
        self.assertNotIn("qid", result["questions"][0])
        self.ns["qb_pick"].assert_called_once_with(
            "math", "الفصل الأول", 5, uid=44, strict_topic=True
        )
        self.ns["set_ctx"].assert_called_once_with(
            44, "math", 7, "الفصل الأول"
        )
        self.assertEqual(self.ns["STATS"]["quizzes"], 1)

    def test_does_not_mix_questions_from_other_chapters_for_topic_quiz(self):
        self.api(44, {}, {"subject": "math", "chapter_ids": [7], "count": 3})
        self.assertTrue(self.ns["qb_pick"].call_args.kwargs["strict_topic"])

    def test_returns_clear_error_when_approved_bank_is_empty(self):
        self.ns["qb_pick"].return_value = []
        result = self.api(44, {}, {"subject": "math", "count": 5})
        self.assertEqual(result["_code"], 404)
        self.assertEqual(self.ns["STATS"]["quizzes"], 0)

    def test_rejects_unknown_subject_before_reading_question_bank(self):
        result = self.api(44, {}, {"subject": "unknown", "count": 5})
        self.assertIn("_code", result)
        self.ns["qb_pick"].assert_not_called()

    def test_rejects_question_counts_outside_supported_range(self):
        result = self.api(44, {}, {"subject": "math", "count": 20})
        self.assertIn("_code", result)
        self.ns["qb_pick"].assert_not_called()

    def test_ignores_chapters_from_a_different_subject(self):
        self.api(44, {}, {"subject": "math", "chapter_ids": [8], "count": 3})
        self.ns["qb_pick"].assert_called_once_with(
            "math", "", 3, uid=44, strict_topic=False
        )


if __name__ == "__main__":
    unittest.main()
