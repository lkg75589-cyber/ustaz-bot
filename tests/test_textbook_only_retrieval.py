import ast
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_helpers(search_results=None):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"search_textbook_chunks", "textbook_fallback_instruction", "textbook_cache_is_safe", "is_student_book_title", "is_student_textbook_source", "is_legacy_french_book", "_book_edition_year", "_latest_student_book_years"}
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
        "CURRICULUM_PROFILE": "iq-sixth-scientific-latest-official-textbook-first-v3",
        "SIXTH_SCIENTIFIC_SUBJECTS": frozenset({"math", "physics", "chemistry", "biology", "english", "arabic", "islamic", "french"}),
        "threading": __import__("threading"),
        "time": __import__("time"),
        "_BOOK_EDITION_CACHE": {"at": __import__("time").time(), "years": {"math": 2027, "physics": 2027, "biology": 2027, "english": 2027, "french": 2027}},
        "_BOOK_EDITION_CACHE_LOCK": __import__("threading").Lock(),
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
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027", "edition_status": "approved"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027", "edition_status": "approved"},
            {"kind": "mulzama", "subject": "biology", "title": "ملزمة الاحياء 2027"},
            {"kind": "book", "subject": "history", "title": "كتاب التاريخ 2027"},
        ])
        hits = helpers["search_textbook_chunks"]("اشرح", "biology")
        self.assertEqual(hits, [{"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027", "edition_status": "approved"}])

    def test_student_textbook_classifier_keeps_current_student_activity_book(self):
        helpers, _calls = load_helpers()
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "english", "title": "كتاب الانكليزي النشاط للصف السادس العلمي 2027", "edition_status": "approved"
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "math", "title": "كتاب الرياضيات السادس العلمي", "year": 2027, "edition_status": "approved"
        }))

    def test_current_2027_french_book_is_not_rejected_for_having_80_pages(self):
        helpers, _calls = load_helpers()
        self.assertTrue(helpers["is_student_book_title"]({
            "kind": "book", "subject": "french", "title": "كتاب الفرنسي السادس العلمي 2027", "pages": 80
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "french", "title": "كتاب الفرنسي السادس العلمي 2027",
            "year": 2027, "pages": 80, "edition_status": "approved"
        }))
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "french", "title": "كتاب الفرنسي المنهج الجديد 2025",
            "year": 2025, "pages": 173
        }))
        self.assertFalse(helpers["is_student_book_title"]({
            "kind": "book", "subject": "french", "title": "كتاب الفرنسي المنهج القديم 2025", "pages": 80
        }))

    def test_unapproved_candidate_books_are_not_used_for_student_answers(self):
        helpers, _calls = load_helpers()
        base = {
            "kind": "book", "subject": "biology",
            "title": "كتاب الاحياء السادس العلمي 2027", "year": 2027,
        }
        candidate = dict(base, edition_status="candidate")
        approved = dict(base, edition_status="approved")
        self.assertFalse(helpers["is_student_textbook_source"](candidate))
        self.assertTrue(helpers["is_student_textbook_source"](approved))

    def test_unverified_legacy_book_is_not_used_without_owner_approval(self):
        helpers, _calls = load_helpers()
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "biology",
            "title": "كتاب الاحياء السادس العلمي 2027", "year": 2027,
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
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027", "edition_status": "approved"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027", "edition_status": "approved"},
        ])
        hits = helpers["search_textbook_chunks"]("اشرح الوراثة")
        self.assertEqual(hits, [{"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027", "edition_status": "approved"}])
        self.assertEqual(calls[0][0][1], "biology")

    def test_missing_textbook_passage_still_instructs_model_to_answer(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_fallback_instruction"](False)
        self.assertIn("لم يعثر البحث", message)
        self.assertIn("لا تتوقف ولا ترفض السؤال", message)
        self.assertIn("معرفتك العلمية الموثوقة", message)
        self.assertIn("لا تنسب الحل إلى الكتاب", message)

    def test_search_failure_still_instructs_model_to_answer(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_fallback_instruction"](True)
        self.assertIn("تعذّر الوصول", message)
        self.assertIn("لا تتوقف ولا ترفض السؤال", message)
        self.assertIn("لا تخترع مرجعاً أو صفحة", message)

    def test_no_textbook_result_does_not_short_circuit_before_model_call(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        source = ast.get_source_segment(SOURCE.read_text(encoding="utf-8"), node)
        self.assertIn("textbook_fallback_instruction(search_failed)", source)
        self.assertIn("ans = llm(system, history, user_msg", source)
        self.assertNotIn("textbook_miss_answer(subject)", source)
        self.assertNotIn("textbook_search_error_answer()", source)

    def test_answers_without_book_evidence_are_not_stored_as_bookgrounded_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("if generic and ck and hits and len(ans) >= 80: cache_put", source)

    def test_similar_cache_requires_current_profile_and_book_sources(self):
        helpers, _calls = load_helpers()
        current_book = {"kind": "book", "profile": "iq-sixth-scientific-latest-official-textbook-first-v3"}
        legacy_book = {"kind": "book"}
        worksheet = {"kind": "mulzama", "profile": "iq-sixth-scientific-latest-official-textbook-first-v3"}
        self.assertTrue(helpers["textbook_cache_is_safe"]([current_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([legacy_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([worksheet]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([]))

    def test_curriculum_profile_invalidates_legacy_answer_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('CURRICULUM_PROFILE = "iq-sixth-scientific-latest-official-textbook-first-v3"', source)
        self.assertIn("CURRICULUM_PROFILE +", source)
        self.assertIn("def textbook_fallback_instruction", source)
        self.assertNotIn("def textbook_miss_answer", source)
        self.assertNotIn("def textbook_search_error_answer", source)


if __name__ == "__main__":
    unittest.main()
