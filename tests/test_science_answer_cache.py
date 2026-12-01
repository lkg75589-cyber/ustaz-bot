import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_policy():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_answer_cache_allowed"
    )
    namespace = {"SIXTH_SCIENTIFIC_SUBJECTS": {"math", "physics", "chemistry", "biology", "english", "arabic", "islamic", "french"}}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_answer_cache_allowed"]


class ScientificAnswerCachePolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.allowed = staticmethod(load_policy())

    def test_bypasses_old_answers_for_sixth_scientific_subjects(self):
        for subject in ("physics", "chemistry", "biology", "math"):
            with self.subTest(subject=subject):
                self.assertFalse(self.allowed(subject))

    def test_bypasses_cache_for_all_sixth_curriculum_subjects(self):
        for subject in ("math", "physics", "chemistry", "biology", "english", "arabic", "islamic", "french"):
            with self.subTest(subject=subject):
                self.assertFalse(self.allowed(subject))

    def test_keeps_cache_for_non_curriculum_context(self):
        self.assertTrue(self.allowed("general_chat"))

    def test_respects_existing_cache_bypass_conditions(self):
        self.assertFalse(self.allowed("english", nocache=True))
        self.assertFalse(self.allowed("english", multi=[1, 2]))
        self.assertFalse(self.allowed("english", from_image=True))
        self.assertFalse(self.allowed("english", group=True))
        self.assertFalse(self.allowed("english", intent="follow"))


if __name__ == "__main__":
    unittest.main()
