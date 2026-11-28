import ast
import re
import unicodedata
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def build_classifier():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted_functions = {"ar_norm", "_wre", "classify_intent"}
    wanted_assignments = {
        "_TASHKEEL", "_AR_DIGITS", "_STOP_N", "_STUDY_CUES",
        "_CHAT_RE", "_FOLLOW_RE", "_FOLLOW_FILL", "_QWORD", "_IDENT",
    }
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_functions:
            nodes.append(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = {t.id for t in targets if isinstance(t, ast.Name)}
            if names & wanted_assignments:
                nodes.append(node)
    namespace = {"re": re, "unicodedata": unicodedata}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    namespace["_STOP_N"] = set()
    return namespace["classify_intent"]


class IraqiFollowUpIntentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classify = staticmethod(build_classifier())

    def test_common_iraqi_followups_keep_context(self):
        for phrase in (
            "وضحلي اكثر",
            "اشرحلي هاي النقطة",
            "ما افتهمت",
            "ما استوعبت",
            "عيدلي",
            "مثال ثاني",
            "مثال ابسط",
            "شلون يعني",
            "شنو تقصد",
            "زيدني",
            "كمل شرحك",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(self.classify(phrase), "follow")

    def test_new_study_questions_are_not_misclassified_as_followups(self):
        for phrase in (
            "اشرحلي قانون نيوتن",
            "شلون احل المعادلة",
            "مثال على قانون الجيب",
            "وضحلي موضوع الخلية",
            "شنو تقصد بالتمثيل الضوئي في الاحياء",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(self.classify(phrase), "study")

    def test_social_greeting_remains_chat(self):
        self.assertEqual(self.classify("هلا"), "chat")

    def test_full_comparison_question_remains_study(self):
        self.assertEqual(self.classify("شنو الفرق بين الانقسام المتساوي والمنصف"), "study")


if __name__ == "__main__":
    unittest.main()
