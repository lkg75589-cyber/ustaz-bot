import ast
import re
import unicodedata
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def function_node(name):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    return next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


def load_function(name, namespace=None):
    scope = dict(namespace or {})
    node = function_node(name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), scope)
    return scope[name]


def normalize(value):
    value = unicodedata.normalize("NFKC", str(value or "")).lower()
    value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
    return re.sub(r"\s+", " ", value).strip()


class TextbookQuestionBankTests(unittest.TestCase):
    def test_question_chunk_filter_supports_english_and_french_latin_text(self):
        bad = ("الفهرس", "المحتويات", "حقوق الطبع", "ردمك")
        check = load_function("qb_good_chunk", {"re": re, "QB_BAD_CHUNK": bad})
        english = ("The cell contains genetic material and controls many of its activities. " * 9)
        french = ("La cellule contient du matériel génétique et contrôle ses activités. " * 9)
        self.assertTrue(check({"raw": english}, "english"))
        self.assertTrue(check({"raw": french}, "french"))
        self.assertFalse(check({"raw": english}, "biology"))

    def test_arabic_chunk_filter_keeps_arabic_subjects(self):
        bad = ("الفهرس", "المحتويات", "حقوق الطبع", "ردمك")
        check = load_function("qb_good_chunk", {"re": re, "QB_BAD_CHUNK": bad})
        arabic = ("تتكون الخلية من مكونات متعددة، ولكل مكون وظيفة محددة في استمرار النشاط الحيوي. " * 8)
        self.assertTrue(check({"raw": arabic}, "biology"))

    def test_english_and_french_question_prompts_are_language_aware(self):
        prompt = load_function("qb_gen_prompt")
        chunk = {"raw": "The cell contains genetic material and controls its activities."}
        english = prompt(chunk, 3, "english")
        french = prompt(chunk, 3, "french")
        self.assertIn("كتاب الإنكليزي", english)
        self.assertIn("كتاب الفرنسي", french)
        self.assertIn("لا تترجمه", english)
        self.assertIn("ممنوع استخدام أي معلومة من خارج المقطع", french)

    def test_question_generation_requests_only_student_book_chunks(self):
        node = function_node("qb_cycle")
        calls = [
            n for n in ast.walk(node)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id == "random_chunks"
        ]
        self.assertTrue(calls)
        self.assertTrue(any(
            any(k.arg == "kinds" and isinstance(k.value, ast.Tuple)
                and len(k.value.elts) == 1
                and isinstance(k.value.elts[0], ast.Constant)
                and k.value.elts[0].value == "book"
                for k in call.keywords)
            for call in calls
        ))
        self.assertTrue(any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id == "is_latest_student_textbook_source"
            for n in ast.walk(node)
        ))

    def test_student_quiz_picker_joins_source_and_checks_student_book(self):
        node = function_node("qb_pick")
        source = ast.get_source_segment(SOURCE.read_text(encoding="utf-8"), node)
        self.assertIn("JOIN sources s ON s.id=q.source_id", source)
        self.assertIn("is_latest_student_textbook_source", source)
        self.assertIn("SIXTH_SCIENTIFIC_SUBJECTS", source)

    def test_audit_matches_answer_text_and_arabic_letter_after_normalization(self):
        choice = load_function("_book_audit_choice", {
            "re": re,
            "_qb_fix_ar": normalize,
        })
        options = ["الانقسام المتساوي", "الانقسام الاختزالي", "التنفس الخلوي", "البناء الضوئي"]
        self.assertEqual(choice("الاختيار الصحيح: الانقسام الاختزالي", options), 1)
        self.assertEqual(choice("الاختيار الصحيح: ج", options), 2)
        self.assertIsNone(choice("قد تكون الإجابة الأولى أو الثانية", options))


if __name__ == "__main__":
    unittest.main()
