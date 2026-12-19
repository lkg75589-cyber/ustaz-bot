import ast
import re
import unicodedata
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_subject_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted_functions = {"ar_norm", "guess_subject", "resolve_study_subject"}
    wanted_assignments = {"_TASHKEEL", "_AR_DIGITS", "_SUBJ_KW"}
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_functions:
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in wanted_assignments
            for target in node.targets
        ):
            nodes.append(node)

    namespace = {
        "re": re,
        "unicodedata": unicodedata,
        "SUBJECTS": {
            "general": {"name": "عام"},
            "biology": {"name": "الأحياء"},
            "physics": {"name": "الفيزياء"},
        },
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class ArabicSubjectDetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_subject_helpers()

    def test_exact_user_question_resolves_to_biology(self):
        resolve = self.helpers["resolve_study_subject"]
        self.assertEqual(resolve("", "عرف جهاز كولجي"), "biology")

    def test_colgi_spelling_variants_resolve_to_biology(self):
        detect = self.helpers["guess_subject"]
        for question in (
            "عرف جهاز كولجي",
            "عرّف جهاز جولجي",
            "ما وظيفة جهاز كولجي؟",
            "اشرح عضيات الخلية وجهاز كولجي",
        ):
            with self.subTest(question=question):
                self.assertEqual(detect(question), "biology")

    def test_invisible_format_marks_are_ignored_inside_subject_keyword(self):
        detect = self.helpers["guess_subject"]
        for question in (
            "عرف جهاز كول\u200cجي",
            "عرف جهاز كول\u200dجي",
            "عرف جهاز كول\u200fجي",
        ):
            with self.subTest(question=question):
                self.assertEqual(detect(question), "biology")

    def test_tatweel_and_persian_keyboard_letters_are_normalized(self):
        detect = self.helpers["guess_subject"]
        self.assertEqual(detect("عرف جهاز كولـجي"), "biology")
        self.assertEqual(detect("عرف جهاز کولجی"), "biology")

    def test_explicit_subject_remains_authoritative(self):
        resolve = self.helpers["resolve_study_subject"]
        self.assertEqual(resolve("physics", "عرف جهاز كولجي"), "physics")

    def test_subject_detection_covers_other_curriculum_subjects(self):
        detect = self.helpers["guess_subject"]
        cases = {
            "اشرح مادة الكيمياء": "chemistry",
            "حل مسألة رياضيات": "math",
            "اشرح قواعد اللغة العربية": "arabic",
            "اشرح مادة الانكليزي": "english",
            "ما معنى سورة قرآنية": "islamic",
            "ما عاصمة العراق في التاريخ": "history",
            "ما تضاريس الجغرافية": "geography",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(detect(question), expected)

    def test_physics_questions_are_not_misclassified_as_arabic_or_math(self):
        detect = self.helpers["guess_subject"]
        cases = {
            "اشرح قواعد كيرشوف": "physics",
            "احسب سرعة السيارة نحو الشمال": "physics",
            "حساب المقاومة المكافئة": "physics",
            "شنو قانون أوم": "physics",
            "اشرح التيارات الدوامية": "physics",
            "وضح قانون فاراداي وقانون لنز": "physics",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(detect(question), expected)

    def test_chemistry_concepts_resolve_without_the_subject_name(self):
        detect = self.helpers["guess_subject"]
        cases = {
            "ما هو الرقم الهيدروجيني": "chemistry",
            "احسب المولارية": "chemistry",
            "احسب تركيز المحلول": "chemistry",
            "اشرح الجدول الدوري": "chemistry",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(detect(question), expected)

    def test_ambiguous_generic_words_do_not_force_a_subject(self):
        detect = self.helpers["guess_subject"]
        for question in ("اشرح قواعد", "نحو الشمال", "احسب", "الحموض الأمينية"):
            with self.subTest(question=question):
                self.assertIsNone(detect(question))

    def test_attached_iraqi_clitics_do_not_break_subject_detection(self):
        detect = self.helpers["guess_subject"]
        cases = {
            "سؤال بالكيميا": "chemistry",
            "ما المقصود بالسيتوبلازم": "biology",
            "ما المقصود بسرعة الضوء": "physics",
            "سؤال بالفيزياء": "physics",
            "ما معنى سورة قرآنية": "islamic",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(detect(question), expected)

    def test_reaction_rate_is_chemistry_not_physics(self):
        detect = self.helpers["guess_subject"]
        for question in (
            "ما سرعة التفاعل الكيميائي؟",
            "اشرح تأثير الحرارة على سرعة التفاعل",
            "احسب ثابت سرعة التفاعل",
            "ما رتبة التفاعل الكيميائي؟",
        ):
            with self.subTest(question=question):
                self.assertEqual(detect(question), "chemistry")

    def test_physics_speed_terms_remain_specific(self):
        detect = self.helpers["guess_subject"]
        self.assertEqual(detect("احسب سرعة السيارة نحو الشمال"), "physics")
        self.assertEqual(detect("ما المقصود بسرعة الضوء؟"), "physics")
        self.assertIsNone(detect("ما معنى السرعة؟"))

    def test_ph_is_matched_as_a_standalone_chemistry_symbol(self):
        detect = self.helpers["guess_subject"]
        self.assertEqual(detect("احسب قيمة pH للمحلول"), "chemistry")
        self.assertIsNone(detect("ما معنى كلمة phone في اللغة؟"))

    def test_ambiguous_question_does_not_force_a_subject(self):
        self.assertIsNone(self.helpers["guess_subject"]("اشرح هذا الموضوع"))

    def test_existing_physics_keyword_detection_is_preserved(self):
        detect = self.helpers["guess_subject"]
        self.assertEqual(detect("كيفية شحن المتسعة"), "physics")


if __name__ == "__main__":
    unittest.main()
