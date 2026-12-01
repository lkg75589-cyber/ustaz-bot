import ast
import re
import unicodedata
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_guess_subject():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    assignments = []
    guess = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "_SUBJ_KW" for t in node.targets
        ):
            assignments.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == "guess_subject":
            guess = node
    if len(assignments) < 1 or guess is None:
        raise AssertionError("subject classifier definitions not found")

    def ar_norm(value):
        value = unicodedata.normalize("NFKC", value or "").lower()
        value = value.translate(str.maketrans({
            "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"
        }))
        return re.sub(r"\\s+", " ", value).strip()

    namespace = {"re": re, "ar_norm": ar_norm}
    exec(compile(ast.Module(body=[assignments[0], guess], type_ignores=[]),
                 str(SOURCE), "exec"), namespace)
    return namespace["guess_subject"]


class CapacitorSubjectDetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guess = staticmethod(load_guess_subject())

    def test_capacitor_question_is_routed_to_physics(self):
        for question in ("كيفية شحن المتسعة", "شلون تنشحن المكثفة", "شحن مكثف كهربائي"):
            with self.subTest(question=question):
                self.assertEqual(self.guess(question), "physics")


if __name__ == "__main__":
    unittest.main()
