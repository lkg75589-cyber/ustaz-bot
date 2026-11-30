import ast
import re
import unicodedata
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def normalize(value):
    value = unicodedata.normalize("NFKC", str(value or "")).lower()
    value = value.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه",
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    }))
    return re.sub(r"\s+", " ", value).strip()


def load_curriculum_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted_functions = {
        "resolve_study_subject", "curriculum_catalogue_response", "is_curriculum_subject_reply",
        "is_curriculum_catalogue_followup",
    }
    wanted_assignments = {
        "_SIXTH_SCIENTIFIC_CHAPTER_OUTLINES", "_CURRICULUM_ORDINALS", "_SUBJ_KW",
    }
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_functions:
            nodes.append(node)
        elif isinstance(node, ast.Assign):
            names = {target.id for target in node.targets if isinstance(target, ast.Name)}
            if names & wanted_assignments:
                nodes.append(node)

    subjects = {
        "math": {"name": "الرياضيات"},
        "physics": {"name": "الفيزياء"},
        "chemistry": {"name": "الكيمياء"},
        "biology": {"name": "الأحياء"},
        "arabic": {"name": "العربي"},
    }

    def guess_subject(question):
        value = normalize(question)
        for key, aliases in {
            "math": ("رياضيات", "حساب"),
            "physics": ("فيزياء",),
            "chemistry": ("كيمياء", "كيميا"),
            "biology": ("احياء",),
            "arabic": ("عربي", "قواعد"),
        }.items():
            if any(alias in value for alias in aliases):
                return key
        return None

    namespace = {
        "re": re,
        "SUBJECTS": subjects,
        "SIXTH_SCIENTIFIC_SUBJECTS": frozenset(subjects),
        "ar_norm": normalize,
        "guess_subject": guess_subject,
        "subj_name": lambda subject: subjects.get(subject, {}).get("name", "عام"),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class CurriculumCatalogueRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_curriculum_helpers()

    def test_subject_is_inferred_before_answer_and_retrieval(self):
        resolve = self.helpers["resolve_study_subject"]
        self.assertEqual(
            resolve("", "عن شنو يحچي الفصل الاول بالرياضيات للسادس اعدادي"),
            "math",
        )

    def test_explicit_subject_is_not_overridden_by_a_keyword_in_question(self):
        resolve = self.helpers["resolve_study_subject"]
        self.assertEqual(resolve("physics", "قارن رياضيات وفيزياء"), "physics")

    def test_missing_subject_requests_clarification_instead_of_guessing(self):
        answer = self.helpers["curriculum_catalogue_response"](
            "شنو اول موضوع بكتاب السادس اعدادي", ""
        )
        self.assertIsNotNone(answer)
        self.assertIn("اكتب اسم المادة", answer)
        self.assertNotIn("القواعد النحوية", answer)

    def test_math_chapter_one_uses_the_limited_catalogue_record(self):
        answer = self.helpers["curriculum_catalogue_response"](
            "عن شنو يحچي الفصل الاول بالرياضيات للسادس اعدادي", ""
        )
        self.assertIn("الأعداد المركبة", answer)
        self.assertIn("الوحدة التخيلية", answer)
        self.assertIn("ليس اقتباساً أو تلخيصاً متحققاً من صفحات PDF", answer)
        self.assertIn("إذا فرعك أدبي", answer)

    def test_first_topic_followup_returns_the_actual_first_lesson(self):
        combined_question = (
            "عن شنو يحچي الفصل الاول بالرياضيات للسادس اعدادي "
            "وشنو اول موضوع بالفصل"
        )
        answer = self.helpers["curriculum_catalogue_response"](combined_question, "math")
        self.assertIn("أول درس بالفصل الأول", answer)
        self.assertIn("الحاجة إلى توسيع مجموعة الأعداد الحقيقية", answer)
        self.assertIn("x² = -1", answer)
        self.assertNotIn("المفهوم الأساسي للموضوع", answer)

    def test_curriculum_catalogue_followup_is_detected_only_after_a_chapter_question(self):
        check = self.helpers["is_curriculum_catalogue_followup"]
        recent = [
            {"role": "user", "content": "عن شنو يحچي الفصل الاول بالرياضيات للسادس اعدادي"},
            {"role": "assistant", "content": "الفصل الأول بالرياضيات هو الأعداد المركبة"},
        ]
        self.assertTrue(check("وشنو اول موضوع بالفصل", recent))
        self.assertTrue(check("وشنو اول درس بالفصل", recent))
        self.assertFalse(check("وضح اكثر", recent))
        self.assertFalse(check("حل المثال", recent))
        unrelated = [
            {"role": "user", "content": "حل المعادلة 2x + 5 = 9"},
            {"role": "assistant", "content": "الحل هو x=2"},
        ]
        self.assertFalse(check("وشنو اول موضوع بالفصل", unrelated))

    def test_student_reply_with_subject_continues_the_pending_catalogue_question(self):
        recent = [
            {"role": "user", "content": "شنو اول موضوع بكتاب السادس اعدادي"},
            {"role": "assistant", "content": "حتى أحدد لك أول موضوع بدون تخمين، اكتب اسم المادة أولاً"},
        ]
        check = self.helpers["is_curriculum_subject_reply"]
        self.assertTrue(check("رياضيات", recent))
        self.assertFalse(check("رياضيات وفيزياء", recent))
        self.assertFalse(check("رياضيات", [
            {"role": "assistant", "content": "هلا، شلون أساعدك؟"},
        ]))

    def test_multi_subject_short_reply_is_not_accepted_as_single_subject(self):
        check = self.helpers["is_curriculum_subject_reply"]
        recent = [
            {"role": "user", "content": "شنو اول موضوع بكتاب السادس اعدادي"},
            {"role": "assistant", "content": "حتى أحدد لك أول موضوع بدون تخمين، اكتب اسم المادة أولاً"},
        ]
        self.assertFalse(check("رياضيات وفيزياء", recent))
        self.assertTrue(check("رياضيات", recent))

    def test_literary_track_is_not_answered_with_scientific_record(self):
        answer = self.helpers["curriculum_catalogue_response"](
            "شنو الفصل الاول بالرياضيات للسادس الادبي", ""
        )
        self.assertIn("يخص السادس العلمي", answer)
        self.assertNotIn("الأعداد المركبة", answer)

    def test_unverified_subject_chapter_does_not_get_fabricated(self):
        answer = self.helpers["curriculum_catalogue_response"](
            "شنو الفصل الاول بكتاب العربي للسادس العلمي", ""
        )
        self.assertIn("ما عندي حالياً فهرس متحقق", answer)
        self.assertIn("أرسل صورة الفهرس", answer)
        self.assertNotIn("الاسم والفعل والحرف", answer)

    def test_unknown_math_chapter_is_not_substituted_with_chapter_one(self):
        answer = self.helpers["curriculum_catalogue_response"](
            "اشرح الفصل الثاني بالرياضيات للسادس العلمي", ""
        )
        self.assertIn("ما عندي حالياً فهرس متحقق", answer)
        self.assertNotIn("الأعداد المركبة", answer)

    def test_normal_math_question_keeps_the_existing_answer_pipeline(self):
        answer = self.helpers["curriculum_catalogue_response"](
            "حل المعادلة 2x + 5 = 9", "math"
        )
        self.assertIsNone(answer)

    def test_main_answer_path_uses_the_curriculum_guard(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        calls = {
            item.func.id for item in ast.walk(node)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
        }
        self.assertIn("resolve_study_subject", calls)
        self.assertIn("curriculum_catalogue_response", calls)
        self.assertIn("is_curriculum_catalogue_followup", calls)


if __name__ == "__main__":
    unittest.main()
