import ast
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_subject_guess():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "guess_subject":
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "_SUBJ_KW"
            for target in node.targets
        ):
            nodes.append(node)

    def ar_norm(value):
        return (
            str(value or "").lower()
            .replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
            .replace("ة", "ه").replace("ى", "ي")
        )

    namespace = {"ar_norm": ar_norm, "re": re}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["guess_subject"]


class BiologyTermSubjectInferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guess_subject = staticmethod(load_subject_guess())

    def test_golgi_definition_is_inferred_as_biology(self):
        self.assertEqual(self.guess_subject("عرف جهاز كولجي"), "biology")
        self.assertEqual(self.guess_subject("عرف جهاز جولجي"), "biology")

    def test_common_organelle_questions_are_inferred_as_biology(self):
        for question in (
            "ما وظيفة الميتوكوندريا",
            "عرف الريبوسوم",
            "ما المقصود بالسيتوبلازم",
            "ما وظيفة الغشاء البلازمي",
            "ما هي الخلية الحيوانية",
        ):
            with self.subTest(question=question):
                self.assertEqual(self.guess_subject(question), "biology")

    def test_ambiguous_electrical_cell_is_not_misclassified_as_biology(self):
        self.assertIsNone(self.guess_subject("اشرح الخلية الكهربائية"))

    def test_explicit_subject_still_has_priority(self):
        self.assertEqual(self.guess_subject("فيزياء: عرف المتسعة"), "physics")


if __name__ == "__main__":
    unittest.main()
