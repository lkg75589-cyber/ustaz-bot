import ast
import re
import unittest
import unicodedata
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_dialect_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {
        "_TASHKEEL", "_AR_DIGITS", "_STOP", "ar_norm", "_STOP_N",
        "_stem", "_SUBJ_KW", "guess_subject",
        "_Q_PROB", "_Q_COMP", "_Q_DEF", "_Q_EXM", "_Q_EXP", "question_type",
    }
    nodes = []
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.FunctionDef)):
            names = (
                [t.id for t in node.targets if isinstance(t, ast.Name)]
                if isinstance(node, ast.Assign) else [node.name]
            )
            if any(name in wanted for name in names):
                nodes.append(node)
    namespace = {"re": re, "unicodedata": unicodedata}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class IraqiDialectRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_dialect_helpers()

    def test_common_iraqi_subject_spellings(self):
        guess = self.helpers["guess_subject"]
        self.assertEqual(guess("اشرحلي قوانين الفيزياء"), "physics")
        self.assertEqual(guess("سؤال بالكيميا"), "chemistry")
        self.assertEqual(guess("مسألة بالفيزيا"), "physics")

    def test_iraqi_calculation_phrases_are_problem_questions(self):
        classify = self.helpers["question_type"]
        self.assertEqual(classify("شكد يساوي 5 × 3؟"), "problem")
        self.assertEqual(classify("احسبلي قيمة س"), "problem")
        self.assertEqual(classify("طلعلي الناتج"), "problem")

    def test_iraqi_definition_and_example_phrases(self):
        classify = self.helpers["question_type"]
        self.assertEqual(classify("شنو معنى البناء الضوئي؟"), "definition")
        self.assertEqual(classify("انطيني مثال على الخلية"), "example")
        self.assertEqual(classify("دزلي مثال على القانون"), "example")

    def test_iraqi_explanation_and_comparison_phrases(self):
        classify = self.helpers["question_type"]
        self.assertEqual(classify("شلون يصير الانقسام؟"), "explain")
        self.assertEqual(classify("شنو يختلف عن التفاعل الثاني"), "compare")

    def test_standard_arabic_routing_remains_supported(self):
        classify = self.helpers["question_type"]
        self.assertEqual(classify("ما هو البناء الضوئي؟"), "definition")
        self.assertEqual(classify("قارن بين الخليتين"), "compare")
        self.assertEqual(classify("اشرح قانون نيوتن"), "explain")


if __name__ == "__main__":
    unittest.main()
