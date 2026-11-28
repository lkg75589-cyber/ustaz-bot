"""Tests for daily challenge selection from the reviewed question bank."""
import ast
import json
import random
from pathlib import Path
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot (11).py"


class NoSource(Exception):
    pass


class FakeConnection:
    def __init__(self, subjects):
        self.subjects = subjects
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if "SELECT subject FROM qbank" in sql:
            return [{"subject": value} for value in self.subjects]
        return []


def load_challenge_generator(subjects, questions):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_gen_challenge"
    )
    connection = FakeConnection(subjects)
    namespace = {
        "db": lambda: connection,
        "qb_pick": Mock(return_value=questions),
        "NoSource": NoSource,
        "random": random,
        "json": json,
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_gen_challenge"], namespace, connection


class DailyChallengeTests(unittest.TestCase):
    def setUp(self):
        self.questions = [
            {"q": f"سؤال {i}", "options": ["أ", "ب", "ج", "د"], "answer": 0}
            for i in range(5)
        ]

    def test_uses_five_reviewed_questions_from_a_subject_with_enough_items(self):
        generate, ns, connection = load_challenge_generator(["math", "physics"], self.questions)
        result = generate("2026-11-28", lambda: None)
        self.assertEqual(len(result["questions"]), 5)
        self.assertIn(result["subject"], {"math", "physics"})
        ns["qb_pick"].assert_called_once_with(result["subject"], "", 5, uid=None)
        self.assertTrue(any("INSERT OR IGNORE INTO daily_challenge" in sql for sql, _ in connection.statements))

    def test_reports_no_challenge_when_no_subject_has_five_approved_questions(self):
        generate, ns, _ = load_challenge_generator([], self.questions)
        with self.assertRaises(NoSource):
            generate("2026-11-28", lambda: None)
        ns["qb_pick"].assert_not_called()

    def test_rejects_short_bank_instead_of_publishing_an_incomplete_challenge(self):
        generate, ns, _ = load_challenge_generator(["math"], self.questions[:4])
        with self.assertRaises(NoSource):
            generate("2026-11-28", lambda: None)


if __name__ == "__main__":
    unittest.main()
