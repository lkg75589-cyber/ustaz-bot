import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_policy():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    function = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_answer_cache_allowed"
    )
    subjects_node = next(
        item for item in tree.body
        if isinstance(item, ast.Assign)
        and any(
            isinstance(target, ast.Name)
            and target.id == "SIXTH_SCIENTIFIC_SUBJECTS"
            for target in item.targets
        )
    )
    value = subjects_node.value
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "frozenset":
        subjects = frozenset(ast.literal_eval(value.args[0]))
    else:
        subjects = ast.literal_eval(value)
    namespace = {"SIXTH_SCIENTIFIC_SUBJECTS": subjects}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_answer_cache_allowed"], subjects


class ScientificAnswerCachePolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        allowed, subjects = load_policy()
        cls.allowed = staticmethod(allowed)
        cls.subjects = subjects

    def test_bypasses_old_answers_for_every_configured_sixth_scientific_subject(self):
        self.assertTrue(self.subjects)
        for subject in self.subjects:
            with self.subTest(subject=subject):
                self.assertFalse(self.allowed(subject))

    def test_does_not_use_cache_when_subject_cannot_be_identified(self):
        self.assertFalse(self.allowed(""))
        self.assertFalse(self.allowed(None))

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
