import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def extract_history_policy():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    ask = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_ask_one")
    assignment = next(
        n for n in ask.body
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "history" for t in n.targets)
    )
    source_policy = next(
        n for n in ask.body
        if isinstance(n, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "prior_history" for target in n.targets)
    )
    channel_source = next(
        n for n in ask.body
        if isinstance(n, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "chat_source" for target in n.targets)
    )
    return ast.unparse(assignment.value) + "\\n" + ast.unparse(source_policy.value) + "\\n" + ast.unparse(source_policy) + "\\n" + ast.unparse(channel_source)


class NewQuestionContextIsolationTests(unittest.TestCase):
    def test_history_is_empty_for_new_study_question(self):
        policy = extract_history_policy()
        self.assertIn("intent != 'follow'", policy)
        self.assertIn("[]", policy)

    def test_only_explicit_followup_can_load_previous_turns(self):
        policy = extract_history_policy()
        self.assertIn("intent != 'follow'", policy)
        self.assertIn("db_history", policy)
        self.assertIn("MAX_HISTORY", policy)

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
