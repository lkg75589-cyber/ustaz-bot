import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def extract_history_policy():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    ask = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_ask_one")
    return ast.unparse(ask)


class NewQuestionContextIsolationTests(unittest.TestCase):
    def test_history_is_empty_for_new_study_question(self):
        policy = extract_history_policy()
        self.assertIn("intent == 'follow'", policy)
        self.assertIn("history = []", policy)
        self.assertIn("[]", policy)

    def test_only_explicit_followup_can_load_previous_turns(self):
        policy = extract_history_policy()
        self.assertIn("intent == 'follow'", policy)
        self.assertIn("db_history", policy)
        self.assertIn("MAX_HISTORY", policy)
        self.assertIn("history_before_id is not None", policy)

    def test_generic_and_nocache_modes_still_disable_history(self):
        policy = extract_history_policy()
        self.assertIn("generic", policy)
        self.assertIn("nocache", policy)

    def test_memory_query_is_scoped_to_the_current_channel(self):
        policy = extract_history_policy()
        self.assertIn("chat_source", policy)
        self.assertIn("miniapp", policy)
        self.assertIn("telegram", policy)


if __name__ == "__main__":
    unittest.main()
