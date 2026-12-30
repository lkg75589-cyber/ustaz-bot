import ast
import logging
import re
import sqlite3
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_helpers(search_results=None, registered_sources=None):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {
        "search_textbook_chunks", "textbook_source_note", "textbook_cache_is_safe", "guard_unverified_curriculum_claim",
        "has_unverified_curriculum_scope_claim", "remove_unverified_curriculum_scope_claims",
        "is_student_book_title", "book_edition_year", "is_student_textbook_source",
        "_latest_student_book_year", "latest_student_book_year",
        "is_latest_student_textbook_source",
        "_is_capacitor_charging_question", "_capacitor_charge_query_variants",
        "_capacitor_charge_relevance", "_rank_capacitor_charging_hits",
        "_is_biology_golgi_question", "_golgi_query_variants", "_golgi_relevance",
        "_rank_biology_golgi_hits",
    }
    nodes = [
        node for node in tree.body
        if (
            isinstance(node, ast.FunctionDef) and node.name in wanted
        ) or (
            isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name)
                and target.id in {"_NON_STUDENT_BOOK_TITLE_MARKERS", "_KNOWN_STUDENT_BOOK_PAGE_COUNTS"}
                for target in node.targets
            )
        )
    ]
    calls = []
    source_rows = list(registered_sources if registered_sources is not None else (search_results or []))

    class FakeRows(list):
        def fetchall(self):
            return list(self)

    class FakeDB:
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def execute(self, _sql, params=()):
            subject = params[0] if params else ""
            return FakeRows([
                {**dict(row), "id": row.get("id", index + 1)}
                for index, row in enumerate(source_rows)
                if row.get("kind") == "book" and row.get("subject") == subject
            ])

    def fake_search_chunks(*args, **kwargs):
        calls.append((args, kwargs))
        rows = list(search_results or [])
        allowed = kwargs.get("source_ids")
        if allowed is not None:
            id_by_title = {
                row.get("title"): row.get("id", index + 1)
                for index, row in enumerate(source_rows)
            }
            filtered = []
            for row in rows:
                source_id = row.get("source_id", id_by_title.get(row.get("title")))
                if source_id in allowed:
                    result = dict(row)
                    if "source_id" in row:
                        result["source_id"] = source_id
                    filtered.append(result)
            rows = filtered
        return rows

    trace_events = []

    def record_trace(*args, **kwargs):
        trace_events.append(args + (kwargs.get("meta"),))

    namespace = {
        "re": re,
        "_trace_event": record_trace,
        "trace_events": trace_events,
        "db": lambda: FakeDB(),
        "search_chunks": fake_search_chunks,
        "route_args": lambda qtype: {"exclude_ct": ("front", "exercise")} if qtype == "definition" else {},
        "subj_name": lambda subject: {"biology": "الأحياء", "math": "الرياضيات", "physics": "الفيزياء"}.get(subject, "عام"),
        "CURRICULUM_PROFILE": "iq-sixth-scientific-latest-official-textbook-first-v7",
        "SIXTH_SCIENTIFIC_SUBJECTS": frozenset({"math", "physics", "chemistry", "biology", "english", "arabic", "islamic", "french"}),
        "guess_subject": lambda value: "biology" if "وراثة" in (value or "") else None,
        "ar_norm": lambda value: (value or "").replace("ة", "ه").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").lower(),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)

    # Use the real Arabic normalization and subject-keyword table here. The
    # other retrieval tests may inject a narrow subject stub, but this case
    # must exercise the exact question-to-subject path from the live bot.
    subject_nodes = [
        node for node in tree.body
        if (
            isinstance(node, ast.FunctionDef)
            and node.name in {"ar_norm", "guess_subject"}
        ) or (
            isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name)
                and target.id in {"_TASHKEEL", "_AR_DIGITS", "_SUBJ_KW"}
                for target in node.targets
            )
        )
    ]
    subject_namespace = {
        "re": re,
        "unicodedata": __import__("unicodedata"),
    }
    exec(
        compile(ast.Module(body=subject_nodes, type_ignores=[]), str(SOURCE), "exec"),
        subject_namespace,
    )
    namespace["guess_subject"] = subject_namespace["guess_subject"]
    return namespace, calls


class TextbookOnlyRetrievalTests(unittest.TestCase):

    def test_latest_edition_sources_are_filtered_before_fts_limit(self):
        old = {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2024",
               "year": 2024, "source_id": 1}
        current = {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2026",
                   "year": 2026, "source_id": 2}
        sources = [
            {"id": 1, **{k: v for k, v in old.items() if k != "source_id"}},
            {"id": 2, **{k: v for k, v in current.items() if k != "source_id"}},
        ]
        # Simulate FTS relevance returning many old-edition rows before the current edition.
        crowded_results = [dict(old, source_id=1) for _ in range(14)] + [current]
        helpers, calls = load_helpers(crowded_results, registered_sources=sources)
        hits = helpers["search_textbook_chunks"]("اشرح الوراثة", "biology", 5)
        self.assertEqual(hits, [current])
        self.assertEqual(calls[0][1]["source_ids"], [2])

    def test_answer_search_requests_book_kind_only(self):
        helpers, calls = load_helpers(
            registered_sources=[{"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"}]
        )
        result = helpers["search_textbook_chunks"]("اشرح الوراثة", "biology", 5, "definition")
        self.assertEqual(result, [])
        args, kwargs = calls[0]
        self.assertEqual(args, ("اشرح الوراثة", "biology", 5))
        self.assertEqual(kwargs["kinds"], ("book",))
        self.assertEqual(kwargs["source_ids"], [1])
        self.assertEqual(kwargs["exclude_ct"], ("front", "exercise"))

    def test_answer_search_never_uses_default_mixed_sources(self):
        helpers, calls = load_helpers(
            registered_sources=[{"kind": "book", "subject": "math", "title": "كتاب الرياضيات 2027"}]
        )
        result = helpers["search_textbook_chunks"]("احسب المسألة", "math")
        self.assertEqual(result, [])
        self.assertEqual(calls[0][1], {"kinds": ("book",), "source_ids": [1]})

    def test_golgi_question_without_selected_subject_searches_biology_book(self):
        source = {
            "id": 7,
            "kind": "book",
            "subject": "biology",
            "title": "كتاب الاحياء 2027",
            "year": 2027,
            "pages": 228,
            "chunks": 1,
        }
        hit = {
            "kind": "book",
            "subject": "biology",
            "title": "كتاب الاحياء 2027",
            "source_id": 7,
            "page": 24,
            "raw": "جهاز كولجي",
        }
        helpers, calls = load_helpers([hit], registered_sources=[source])

        result = helpers["search_textbook_chunks"](
            "عرف جهاز كولجي", subject="", limit=5, qtype="definition"
        )

        self.assertEqual(result, [hit])
        self.assertEqual(calls[0][0], ("عرف جهاز كولجي", "biology", 5))
        self.assertEqual(calls[0][1]["kinds"], ("book",))
        self.assertEqual(calls[0][1]["source_ids"], [7])

    def test_ambiguous_question_without_subject_does_not_search_any_book(self):
        source = {
            "id": 7,
            "kind": "book",
            "subject": "biology",
            "title": "كتاب الاحياء 2027",
            "year": 2027,
            "pages": 228,
            "chunks": 1,
        }
        helpers, calls = load_helpers(
            registered_sources=[source]
        )

        result = helpers["search_textbook_chunks"](
            "اشرح هذا الموضوع", subject="", limit=5, qtype="definition"
        )

        self.assertEqual(result, [])
        self.assertEqual(calls, [])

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

    def test_student_textbook_classifier_accepts_explicit_non_2027_editions(self):
        helpers, _calls = load_helpers()
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي"
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي 2026"
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي 2027", "year": 2025
        }))
        self.assertEqual(helpers["book_edition_year"]({
            "kind": "book", "title": "كتاب الفيزياء السادس العلمي 2027", "year": 2025
        }), 2025)
        self.assertEqual(helpers["book_edition_year"]({"year": "2026–٢٠٢٧"}), 2027)

    def test_latest_book_edition_is_selected_independently_per_subject(self):
        helpers, _calls = load_helpers()
        books = [
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2024", "year": 2024},
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2026", "year": 2026},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2025", "year": 2025},
            {"kind": "mulzama", "subject": "biology", "title": "ملزمة 2029", "year": 2029},
        ]
        latest = helpers["_latest_student_book_year"]
        self.assertEqual(latest(books, "biology"), 2026)
        self.assertEqual(latest(books, "physics"), 2025)

    def test_rejects_legacy_240_page_math_file_against_current_140_page_edition(self):
        helpers, _calls = load_helpers()
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "math", "title": "كتاب الرياضيات السادس العلمي 2027",
            "year": 2027, "source_pages": 240
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "math", "title": "كتاب الرياضيات السادس العلمي 2027",
            "year": 2027, "source_pages": 140
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "subject": "math", "title": "كتاب الرياضيات السادس العلمي 2027",
            "year": 2027, "source_pages": 112
        }))

    def test_student_textbook_classifier_rejects_teacher_guides_enrichment_and_notes(self):
        helpers, _calls = load_helpers()
        for title in (
            "كتاب دليل مدرس الرياضيات السادس العلمي 2027",
            "كتاب الفيزياء السادس العلمي للمتميزين 2027",
            "ملزمة كيمياء السادس العلمي 2027",
            "كتاب الاحياء المؤشر 2027",
            "كتاب الفرنسي السادس العلمي 2027",
            "كتاب الفرنسي المنهج القديم السادس العلمي 2025",
        ):
            with self.subTest(title=title):
                self.assertFalse(helpers["is_student_textbook_source"]({
                    "kind": "book", "title": title
                }))
        self.assertFalse(helpers["is_student_textbook_source"]({
            "kind": "qa", "title": "كتاب الاحياء 2027"
        }))
        self.assertTrue(helpers["is_student_textbook_source"]({
            "kind": "book", "title": "كتاب الفرنسي المنهج الجديد للسادس العلمي 2025", "year": 2025
        }))

    def test_unknown_subject_searches_each_supported_student_book_not_other_sources(self):
        books = [
            {"id": 1, "kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"id": 2, "kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027"},
            {"id": 3, "kind": "book", "subject": "chemistry", "title": "كتاب الكيمياء 2027"},
            {"id": 4, "kind": "book", "subject": "history", "title": "كتاب التاريخ 2027"},
            {"id": 5, "kind": "book", "subject": "general", "title": "كتاب عام 2027"},
            {"id": 6, "kind": "mulzama", "subject": "biology", "title": "ملزمة الاحياء 2027"},
        ]
        helpers, calls = load_helpers([], registered_sources=books)
        hits = helpers["search_textbook_chunks"]("اشرح البناء الضوئي")
        self.assertEqual(hits, [])
        self.assertEqual(
            [call[1]["source_ids"] for call in calls],
            [[1], [3], [2]],
        )
        self.assertTrue(all(call[1]["kinds"] == ("book",) for call in calls))

    def test_unknown_subject_selects_only_the_unique_strongest_book_match(self):
        books = [
            {"id": 1, "kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"id": 2, "kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027"},
        ]
        hits = [
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027", "source_id": 1,
             "cov": 3, "qn": 3, "raw": "شرح البناء الضوئي"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027", "source_id": 2,
             "cov": 2, "qn": 3, "raw": "شرح موضوع فيزياء"},
        ]
        helpers, calls = load_helpers(hits, registered_sources=books)
        found = helpers["search_textbook_chunks"]("اشرح البناء الضوئي")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["subject"], "biology")
        self.assertEqual(len(calls), 2)

    def test_unknown_subject_does_not_guess_when_two_books_match_equally(self):
        books = [
            {"id": 1, "kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"id": 2, "kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027"},
        ]
        hits = [
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027", "source_id": 1,
             "cov": 2, "qn": 3, "raw": "نص مشترك"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027", "source_id": 2,
             "cov": 2, "qn": 3, "raw": "نص مشترك"},
        ]
        helpers, _calls = load_helpers(hits, registered_sources=books)
        self.assertEqual(helpers["search_textbook_chunks"]("اشرح مفهوم معين"), [])

    def test_subject_can_be_inferred_from_question_text(self):
        helpers, calls = load_helpers([
            {"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"},
            {"kind": "book", "subject": "physics", "title": "كتاب الفيزياء 2027"},
        ])
        hits = helpers["search_textbook_chunks"]("اشرح الوراثة")
        self.assertEqual(hits, [{"kind": "book", "subject": "biology", "title": "كتاب الاحياء 2027"}])
        self.assertEqual(calls[0][0][1], "biology")

    def test_missing_physics_book_adds_an_honest_general_answer_source_note(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_source_note"]("physics", False, 0)
        self.assertIn("كتاب الفيزياء", message)
        self.assertIn("المعرفة العلمية العامة", message)
        self.assertIn("ليست نقلاً موثقاً", message)
        self.assertNotIn("/syncbooks import", message)

    def test_unknown_subject_note_does_not_block_the_model(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_source_note"]("", False, 0)
        self.assertIn("لم تتحدد مادة السؤال", message)
        self.assertIn("ليست نقلاً موثقاً", message)

    def test_textbook_search_error_allows_a_disclosed_general_answer(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_source_note"]("physics", True, 0)
        self.assertIn("تعذّر الوصول", message)
        self.assertIn("المعرفة العلمية العامة", message)
        self.assertNotIn("ما راح أخمّن", message)

    def test_indexed_book_without_matching_passage_gets_a_disclosed_fallback_note(self):
        helpers, _calls = load_helpers()
        message = helpers["textbook_source_note"]("physics", False, 2027)
        self.assertIn("2027", message)
        self.assertIn("لم أعثر على مقطع مطابق", message)
        self.assertIn("ليست نقلاً موثقاً", message)

    def test_missing_book_evidence_does_not_short_circuit_model_generation(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        source = ast.get_source_segment(SOURCE.read_text(encoding="utf-8"), node)
        self.assertIn("fallback_note = textbook_source_note(subject, search_failed, indexed_year) if not hits else \"\"", source)
        self.assertIn("ans = llm(system, history, user_msg", source)
        self.assertIn("guard_unverified_curriculum_claim(ans)", source)
        self.assertIn("غياب النتيجة لا يثبت غياب الموضوع", source)
        self.assertIn("متابعة توليد الجواب", source)
        self.assertNotIn("textbook_miss_answer", source)
        self.assertNotIn('"prov": "textbook-miss"', source)
        self.assertNotIn('"تجاوز توليد الجواب", "skipped"', source)
        # The no-hit branch is a trace/caveat only; it must never return before llm().
        function_ast = node
        no_hit_branches = [
            child for child in ast.walk(function_ast)
            if isinstance(child, ast.If)
            and ast.get_source_segment(SOURCE.read_text(encoding="utf-8"), child.test) == "not hits and not from_image"
        ]
        self.assertEqual(len(no_hit_branches), 1)
        self.assertFalse(any(isinstance(child, ast.Return) for child in no_hit_branches[0].body))


    def test_unverified_out_of_curriculum_claim_is_removed_from_answer(self):
        helpers, _calls = load_helpers()
        answer = "هذا الموضوع خارج المنهج. أقدر أشرح لك فكرته العلمية."
        guarded = helpers["guard_unverified_curriculum_claim"](answer)
        self.assertNotIn("هذا الموضوع خارج المنهج", guarded)
        self.assertIn("أقدر أشرح لك فكرته العلمية", guarded)
        self.assertIn("عدم ظهور نتيجة", guarded)

    def test_scope_guard_catches_the_reported_iraqi_wording(self):
        helpers, _calls = load_helpers()
        answer = "السؤال ما موجودة بمنهج السادس."
        guarded = helpers["guard_unverified_curriculum_claim"](answer)
        self.assertNotIn("السؤال ما موجودة بمنهج السادس", guarded)
        self.assertIn("لا أستطيع الجزم", guarded)

    def test_scope_guard_leaves_normal_answers_unchanged(self):
        helpers, _calls = load_helpers()
        answer = "جهاز كولجي عضية خلوية تسهم في تعديل المواد وتعبئتها."
        self.assertEqual(helpers["guard_unverified_curriculum_claim"](answer), answer)

    def test_scope_guard_catches_colloquial_claim_without_the_word_outside(self):
        helpers, _calls = load_helpers()
        answer = "هذا الموضوع مو ضمن المنهج."
        guarded = helpers["guard_unverified_curriculum_claim"](answer)
        self.assertNotIn("مو ضمن المنهج", guarded)
        self.assertIn("لا أستطيع الجزم", guarded)

    def test_curriculum_policy_forbids_claiming_absence_from_empty_search(self):
        source = SOURCE.read_text(encoding="utf-8")
        policy = source.split('TEXTBOOK_POLICY = """', 1)[1].split('"""', 1)[0]
        self.assertIn("يُمنع الحكم بأن السؤال أو الموضوع", policy)
        self.assertIn("لا تثبت غياب الموضوع", policy)

    def test_textbook_policy_allows_reliable_fallback_without_fake_citations(self):
        source = SOURCE.read_text(encoding="utf-8")
        policy = source.split('TEXTBOOK_POLICY = """', 1)[1].split('"""', 1)[0]
        self.assertIn("أجب من المعرفة العلمية الموثوقة", policy)
        self.assertIn("لا تخترع إحالة أو صفحة", policy)
        self.assertIn("غير موثق من كتاب الطالب المفهرس", policy)
        self.assertNotIn("لا تولّد جواباً منهجياً من المعرفة العامة", policy)

    def test_curriculum_questions_never_use_source_free_fixed_answers_or_bad_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        body = ast.get_source_segment(source, node)
        self.assertIn(
            "fixed_get(fk) if subject not in SIXTH_SCIENTIFIC_SUBJECTS else None",
            body,
        )
        self.assertIn(
            "not textbook_cache_is_safe(got[1])",
            body,
        )

    def test_answers_without_book_evidence_are_not_stored_as_bookgrounded_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("if generic and ck and hits and len(ans) >= 80: cache_put", source)

    def test_similar_cache_requires_current_profile_and_book_sources(self):
        helpers, _calls = load_helpers()
        current_book = {"kind": "book", "profile": "iq-sixth-scientific-latest-official-textbook-first-v7"}
        legacy_book = {"kind": "book"}
        worksheet = {"kind": "mulzama", "profile": "iq-sixth-scientific-latest-official-textbook-first-v7"}
        self.assertTrue(helpers["textbook_cache_is_safe"]([current_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([legacy_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([worksheet]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([]))

    def test_curriculum_profile_invalidates_legacy_answer_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('CURRICULUM_PROFILE = "iq-sixth-scientific-latest-official-textbook-first-v7"', source)
        self.assertIn("CURRICULUM_PROFILE +", source)
        self.assertIn("def textbook_source_note", source)
        self.assertNotIn("def textbook_fallback_instruction", source)
        self.assertNotIn("def textbook_search_error_answer", source)


class CurriculumScopeClaimRetryGuardTests(unittest.TestCase):
    def setUp(self):
        self.helpers, _calls = load_helpers()

    def test_detects_direct_arabic_out_of_curriculum_claims(self):
        detect = self.helpers["has_unverified_curriculum_scope_claim"]
        examples = (
            "هذا السؤال خارج المنهج.",
            "هذا الموضوع ليس ضمن المنهج.",
            "المعلومة غير موجودة في منهج السادس العلمي.",
            "هذا غير وارد بالمنهج.",
            "هذا الموضوع لا يدخل ضمن المنهج.",
            "هذا مو موجود بالمنهج.",
            "السؤال ما موجودة بمنهج السادس.",
        )
        for answer in examples:
            with self.subTest(answer=answer):
                self.assertTrue(detect(answer))

    def test_detects_direct_english_out_of_curriculum_claims(self):
        detect = self.helpers["has_unverified_curriculum_scope_claim"]
        for answer in (
            "This question is outside the curriculum.",
            "This topic is not in the syllabus.",
            "This is not covered by the curriculum.",
        ):
            with self.subTest(answer=answer):
                self.assertTrue(detect(answer))

    def test_does_not_flag_explanations_that_reject_the_false_inference(self):
        detect = self.helpers["has_unverified_curriculum_scope_claim"]
        self.assertFalse(detect("عدم العثور على مقطع لا يثبت أن السؤال خارج المنهج."))
        self.assertFalse(detect("لا يمكن الجزم بأنه خارج المنهج من نتيجة البحث وحدها."))
        self.assertFalse(detect("المعلومة موجودة ضمن منهج السادس العلمي."))

    def test_removes_only_the_unsupported_scope_sentence(self):
        clean = self.helpers["remove_unverified_curriculum_scope_claims"]
        answer = "هذا السؤال خارج المنهج. جهاز كولجي عضية تسهم في تعديل المواد وتغليفها."
        self.assertEqual(
            clean(answer),
            "جهاز كولجي عضية تسهم في تعديل المواد وتغليفها."
        )

    def test_scope_retry_is_buffered_and_final_text_is_checked_before_streaming(self):
        source = SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        body = ast.get_source_segment(source, node)
        self.assertIn("if has_unverified_curriculum_scope_claim(ans):", body)
        self.assertIn("corrected = llm(", body)
        self.assertIn("on_delta=None", body)
        self.assertIn("on_delta(ans)", body)
        self.assertIn("guard_unverified_curriculum_claim(ans)", body)

    def test_scope_guard_is_applied_to_cache_and_similar_fallback_answers(self):
        source = SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        body = ast.get_source_segment(source, node)
        self.assertGreaterEqual(body.count("guard_unverified_curriculum_claim(ans)"), 3)
        self.assertIn("أزيل ادعاء غير مسند من جواب مشابه محفوظ", body)

    def test_exact_cache_hit_is_sanitized_before_returning(self):
        source = SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(SOURCE))
        node = next(
            item for item in tree.body
            if isinstance(item, ast.FunctionDef) and item.name == "_ask_one"
        )
        cache_hit = next(
            item for item in ast.walk(node)
            if isinstance(item, ast.If)
            and isinstance(item.test, ast.Name)
            and item.test.id == "got"
        )
        hit_body = ast.get_source_segment(source, cache_hit)
        guard_at = hit_body.index("guard_unverified_curriculum_claim(ans)")
        return_at = hit_body.index("return ans, hits")
        self.assertIn("ans = guarded", hit_body)
        self.assertLess(guard_at, return_at)


    def test_profile_v7_invalidates_old_curriculum_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn(
            'CURRICULUM_PROFILE = "iq-sixth-scientific-latest-official-textbook-first-v7"',
            source
        )


class CapacitorChargingRetrievalTests(unittest.TestCase):
    def test_query_variants_cover_common_textbook_wording(self):
        helpers, _calls = load_helpers()
        variants = helpers["_capacitor_charge_query_variants"]("كيفية شحن المتسعة")
        self.assertIn("كيفية شحن المتسعة", variants)
        self.assertTrue(any("توصيل المتسعة ببطارية" in item for item in variants))
        self.assertTrue(any("قطبي البطارية" in item for item in variants))
        self.assertTrue(any("المكثف الكهربائي" in item for item in variants))

    def test_search_runs_all_expanded_variants_against_latest_physics_book(self):
        passage = {
            "kind": "book",
            "subject": "physics",
            "title": "كتاب الفيزياء السادس العلمي 2027",
            "year": 2027,
            "source_id": 1,
            "rid": 42,
            "page": 25,
            "raw": (
                "يتم شحن المتسعة بتوصيل صفيحتيها ببطارية، "
                "فيتراكم الشحن على الصفيحتين وينشأ فرق جهد بينهما."
            ),
            "cov": 4,
            "qn": 5,
        }
        source = {
            "id": 1,
            "kind": "book",
            "subject": "physics",
            "title": "كتاب الفيزياء السادس العلمي 2027",
            "year": 2027,
            "pages": 284,
        }
        helpers, calls = load_helpers([passage], registered_sources=[source])

        hits = helpers["search_textbook_chunks"]("كيفية شحن المتسعة", "physics", 5)
        expected_queries = helpers["_capacitor_charge_query_variants"]("كيفية شحن المتسعة")

        self.assertEqual([args[0] for args, _kwargs in calls], expected_queries)
        self.assertEqual(len(calls), len(expected_queries))
        for args, kwargs in calls:
            self.assertEqual(args[1:], ("physics", 15))
            self.assertEqual(kwargs["kinds"], ("book",))
            self.assertEqual(kwargs["source_ids"], [1])
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["topic_key"], "capacitor_charging")

        variant_events = [event for event in helpers["trace_events"] if event[0] == "textbook_query_variant"]
        self.assertEqual([event[3].split(" | ", 1)[0] for event in variant_events], expected_queries)
        self.assertTrue(all(event[2] == "success" for event in variant_events))
        relevance_events = [event for event in helpers["trace_events"] if event[0] == "capacitor_relevance_filter"]
        self.assertEqual(len(relevance_events), 1)
        self.assertIn("بعد إزالة التكرار: 1", relevance_events[0][3])
        self.assertIn("بعد فلتر الصلة: 1", relevance_events[0][3])

    def test_accepts_direct_battery_connection_explanation(self):
        helpers, _calls = load_helpers()
        passage = {
            "title": "شحن المتسعة",
            "raw": "يتم شحن المتسعة بتوصيل صفيحتيها ببطارية، فينشأ فرق جهد بين الصفيحتين وتتراكم الشحنة عليهما."
        }
        ranked = helpers["_rank_capacitor_charging_hits"]([passage])
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0]["topic_key"], "capacitor_charging")

    def test_rejects_discharged_or_dielectric_end_of_chapter_question(self):
        helpers, _calls = load_helpers()
        passage = {
            "title": "أسئلة الفصل الأول",
            "raw": "متسعة مشحونة مفصولة عن البطارية أدخلت مادة عازلة بين صفيحتيها وثابت العزل."
        }
        self.assertEqual(helpers["_rank_capacitor_charging_hits"]([passage]), [])

    def test_relevance_does_not_accept_generic_charged_capacitor_mention(self):
        helpers, _calls = load_helpers()
        positive, negative, score = helpers["_capacitor_charge_relevance"]({
            "raw": "متسعة مشحونة لها فرق جهد بين صفيحتيها."
        })
        self.assertGreaterEqual(negative, 2)
        self.assertLess(score, 4)


class SourceIdSqlFilterTests(unittest.TestCase):
    def _run_search(self, use_fts):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
        nodes = []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "search_chunks":
                nodes.append(node)
            elif isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "_HIT_COLS"
                for target in node.targets
            ):
                nodes.append(node)
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute(
            "CREATE TABLE sources(id INTEGER PRIMARY KEY, title TEXT, kind TEXT, "
            "year INTEGER, pages INTEGER, round TEXT)"
        )
        conn.executemany(
            "INSERT INTO sources(id,title,kind,year,pages,round) VALUES(?,?,?,?,?,?)",
            [(1, "Biology 2024", "book", 2024, 100, ""),
             (2, "Biology 2026", "book", 2026, 100, "")]
        )
        if use_fts:
            conn.execute(
                "CREATE VIRTUAL TABLE chunks USING fts5(raw, norm, page UNINDEXED, "
                "subject UNINDEXED, source_id UNINDEXED)"
            )
        else:
            conn.execute(
                "CREATE TABLE chunks(raw TEXT, norm TEXT, page INTEGER, "
                "subject TEXT, source_id INTEGER)"
            )
        rows = [
            (f"old edition passage {i}", "alpha beta", i, "biology", 1)
            for i in range(14)
        ] + [("current edition passage", "alpha beta", 1, "biology", 2)]
        conn.executemany(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            rows
        )
        namespace = {
            "sqlite3": sqlite3,
            # search_chunks is extracted in isolation, so provide its module-level subject map.
            "SUBJECTS": {"biology": {"name": "Biology"}, "general": {"name": "General"}},
            "logging": logging,
            "log": logging.getLogger("test-search"),
            "db": lambda: conn,
            "tokens": lambda value: value.split(),
            "HAS_FTS": use_fts,
            "HIDDEN_KINDS": frozenset(),
            "_CM": {"ok": False},
            "_HIT_COLS": (
                "c.raw raw, c.norm norm, c.page page, c.subject subject, "
                "c.source_id sid, s.title title, s.kind kind, s.year year, "
                "s.pages source_pages, s.round round"
            ),
        }
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
        try:
            return namespace["search_chunks"](
                "alpha beta", "biology", 5, kinds=("book",), source_ids=[2]
            )
        finally:
            conn.close()

    def test_fts5_filters_allowed_source_ids_before_top_14_limit(self):
        hits = self._run_search(use_fts=True)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["title"], "Biology 2026")
        self.assertEqual(hits[0]["raw"], "current edition passage")

    def test_like_fallback_filters_allowed_source_ids_in_sql(self):
        hits = self._run_search(use_fts=False)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["title"], "Biology 2026")
        self.assertEqual(hits[0]["raw"], "current edition passage")


if __name__ == "__main__":
    unittest.main()
