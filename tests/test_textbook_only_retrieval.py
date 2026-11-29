import ast
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_helpers(search_results=None):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"search_textbook_chunks", "textbook_miss_answer", "textbook_search_error_answer", "textbook_cache_is_safe", "is_student_book_title", "is_student_textbook_source"}
    nodes = [
        node for node in tree.body
        if (
            isinstance(node, ast.FunctionDef) and node.name in wanted
        ) or (
            isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name)
                and target.id == "_NON_STUDENT_BOOK_TITLE_MARKERS"
                for target in node.targets
            )
        )
    ]
    calls = []

    def fake_search_chunks(*args, **kwargs):
        calls.append((args, kwargs))
        return list(search_results or [])

    namespace = {
        "re": re,
        "search_chunks": fake_search_chunks,
        "route_args": lambda qtype: {"exclude_ct": ("front", "exercise")} if qtype == "definition" else {},
        "subj_name": lambda subject: {"biology": "الأحياء", "math": "الرياضيات"}.get(subject, "عام"),
        "CURRICULUM_PROFILE": "iq-sixth-scientific-2026-2027-textbook-v1",
        "SIXTH_SCIENTIFIC_SUBJECTS": frozenset({"math", "physics", "chemistry", "biology", "english", "arabic", "islamic"}),
        "guess_subject": lambda value: "biology" if "وراثة" in (value or "") else None,
        "ar_norm": lambda value: (value or "").replace("ة", "ه").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").lower(),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace, calls


class TextbookOnlyRetrievalTests(unittest.TestCase):
    def test_answer_search_requests_book_kind_only(self):
        helpers, calls = load_helpers()
        result = helpers["search_textbook_chunks"]("اشرح الوراثة", "biology", 5, "definition")
        self.assertEqual(result, [])
        args, kwargs = calls[0]
        self.assertEqual(args, ("اشرح الوراثة", "biology", 5))
        self.assertEqual(kwargs["kinds"], ("book",))
        self.assertEqual(kwargs["exclude_ct"], ("front", "exercise"))

    def test_answer_search_never_uses_default_mixed_sources(self):
        helpers, calls = load_helpers()
        result = helpers["search_textbook_chunks"]("احسب المسألة", "math")
        self.assertEqual(result, [])
        self.assertEqual(calls[0][1], {"kinds": ("book",)})

    def test_fallback_results_from_other_subject_are_removed(self):
        helpers, _calls = load_helpers([
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027"},
            {"kind": "mulzama", "subject": "biology", "title": "ملزمة الاحياء 2027"},
            {"kind": "book", "subject": "history", "title": "كتاب التاريخ 2027"},
        ])
        hits = helpers["search_textbook_chunks"]("اشرح", "biology")
        self.assertEqual(hits, [{"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"}])

    def test_student_textbook_classifier_keeps_current_student_activity_book(self):
        helpers, _calls = load_helpers()
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الانكليزي النشاط للصف السادس العلمي 2027"
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الرياضيات السادس العلمي", "year": 2027
        }))

    def test_student_textbook_classifier_rejects_unknown_or_old_editions(self):
        helpers, _calls = load_helpers()
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي"
        }))
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي 2026"
        }))
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي 2027", "year": 2025
        }))

    def test_student_textbook_classifier_rejects_teacher_guides_enrichment_and_notes(self):
        helpers, _calls = load_helpers()
        for title in (
            "كتاب دليل مدرس الرياضيات السادس العلمي 2027",
            "كتاب الفيزياء السادس العلمي للمتميزين 2027",
            "ملزمة كيمياء السادس العلمي 2027",
            "كتاب الاحياء المؤشر 2027",
        ):
            with self.subTest(title=title):
                self.assertFalse(helpers["is_student_textbook_source"]({
                    "kind": "book", "title": title
                }))
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "qa", "title": "كتاب الاحياء 2027"
        }))

    def test_unknown_subject_does_not_search_across_all_books(self):
        helpers, calls = load_helpers([
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"kind": "book", "subject": "history", "title": "كتاب التاريخ 2027"},
            {"kind": "book", "subject": "general", "title": "كتاب عام 2027"},
        ])
        hits = helpers["search_textbook_chunks"]("اشرح")
        self.assertEqual(hits, [])
        self.assertEqual(calls, [])

    def test_subject_can_be_inferred_from_question_text(self):
        helpers, calls = load_helpers([
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027"},
        ])
        hits = helpers["search_textbook_chunks"]("اشرح الوراثة")
        self.assertEqual(hits, [{"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"}])
        self.assertEqual(calls[0][0][1], "biology")

    def test_missing_textbook_passage_does_not_guess(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_miss_answer"]("biology")
        self.assertIn("الكتاب المدرسي", message)
        self.assertIn("ما راح أخمّن", message)
        self.assertIn("صورة صفحة السؤال", message)

    def test_search_failure_is_not_reported_as_missing_textbook_content(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_search_error_answer"]()
        self.assertIn("خلل مؤقت", message)
        self.assertIn("ما راح أخمّن", message)

    def test_similar_cache_requires_current_profile_and_book_sources(self):
        helpers, _calls = load_helpers()
        current_book = {"kind": "book", "profile": "iq-sixth-scientific-2026-2027-textbook-v1"}
        legacy_book = {"kind": "book"}
        worksheet = {"kind": "mulzama", "profile": "iq-sixth-scientific-2026-2027-textbook-v1"}
        self.assertTrue(helpers["textbook_cache_is_safe"]([current_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([legacy_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([worksheet]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([]))

    def test_curriculum_profile_invalidates_legacy_answer_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('CURRICULUM_PROFILE = "iq-sixth-scientific-2026-2027-textbook-v1"', source)
        self.assertIn("CURRICULUM_PROFILE +", source)
        self.assertIn("textbook-miss", source)
        self.assertIn("textbook-search-error", source)


if __name__ == "__main__":
    unittest.main()
