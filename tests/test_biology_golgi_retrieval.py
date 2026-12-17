import ast
import math
import re
import unittest
import unicodedata
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def ar_norm(value):
    value = unicodedata.normalize("NFKC", str(value or ""))
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Cf")
    value = re.sub(r"[\\u0617-\\u061A\\u064B-\\u0652\\u0640]", "", value)
    value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
    return value.lower()


def load_helpers(source_rows=None, search_rows=None):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {
        "_is_biology_golgi_question",
        "_golgi_query_variants",
        "_golgi_relevance",
        "_rank_biology_golgi_hits",
        "search_textbook_chunks",
        "_relevant_hits",
    }
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    calls = []
    events = []
    books = list(source_rows or [{
        "id": 2,
        "title": "كتاب الأحياء - الطبعة الثانية عشرة 2025",
        "kind": "book",
        "year": 2025,
        "subject": "biology",
        "source_pages": 228,
    }])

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
            return FakeRows([dict(row) for row in books if row.get("subject") == subject])

    def fake_search_chunks(query, subject="", limit=5, **kwargs):
        calls.append((query, subject, limit, kwargs))
        allowed_ids = kwargs.get("source_ids")
        rows = list(search_rows or [])
        if allowed_ids is not None:
            rows = [dict(row) for row in rows if row.get("sid") in allowed_ids]
        return rows[:limit]

    namespace = {
        "re": re,
        "math": math,
        "ar_norm": ar_norm,
        "db": lambda: FakeDB(),
        "SIXTH_SCIENTIFIC_SUBJECTS": frozenset({
            "math", "physics", "chemistry", "biology",
            "english", "arabic", "islamic", "french",
        }),
        "guess_subject": lambda _question: "biology",
        "_latest_student_book_year": lambda _rows, _subject: 2025,
        "is_latest_student_textbook_source": lambda row, latest: row.get("year") == latest,
        "_is_capacitor_charging_question": lambda _question, _subject: False,
        "search_chunks": fake_search_chunks,
        "route_args": lambda _qtype: {"exclude_ct": ("front", "exercise")},
        "_trace_event": lambda *args, **kwargs: events.append((args, kwargs)),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace, calls, events


class BiologyGolgiRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.negative = {
            "rid": 11,
            "sid": 2,
            "page": 11,
            "cov": 5,
            "qn": 5,
            "raw": (
                "لا يحوي سايتوبلازم الخلية بدائية النواة عضيات غشائية "
                "كأجسام كولجي والمايتوكوندريا."
            ),
        }
        self.definition = {
            "rid": 16,
            "sid": 2,
            "page": 16,
            "cov": 4,
            "qn": 5,
            "raw": (
                "جهاز كوجي (Golgi Apparatus). يعد جهاز كوجي جهازاً افرازياً خلوياً، "
                "ويمثل موقعاً خاصاً في السايتوبلازم بين النواة والغشاء البلازمي."
            ),
        }
        self.structure = {
            "rid": 17,
            "sid": 2,
            "page": 17,
            "cov": 4,
            "qn": 5,
            "raw": (
                "يتألف جهاز كوجي من الصهاريج (Cisternae) والحويصلات (Vesicles) "
                "والفجوات (Vacuoles)، ويسهم في افراز السكريات والبروتينات."
            ),
        }
        self.incidental = {
            "rid": 14,
            "sid": 2,
            "page": 14,
            "cov": 4,
            "qn": 5,
            "raw": "شكل تخطيطي للخلية الحيوانية يتضمن جهاز كولجي وحويصلة كولجي في السايتوبلازم.",
        }
        self.exercise = {
            "rid": 46,
            "sid": 2,
            "page": 46,
            "cov": 4,
            "qn": 5,
            "raw": "السؤال الرابع: اكمل العبارات التالية: يتكون جهاز كولجي من ثلاث ردهات هي ........................",
        }
        self.dotted_prompt = {
            "rid": 48,
            "sid": 2,
            "page": 48,
            "cov": 4,
            "qn": 5,
            "raw": "ما وظيفة جهاز كولجي في تعديل البروتينات ....................",
        }

    def test_question_detection_is_scoped_to_biology(self):
        helpers, _calls, _events = load_helpers()
        detect = helpers["_is_biology_golgi_question"]
        self.assertTrue(detect("عرف جهاز كولجي", "biology"))
        self.assertTrue(detect("ما وظيفة جهاز جولجي؟", "biology"))
        self.assertTrue(detect("Explain Golgi apparatus", "biology"))
        self.assertTrue(detect("عرف جهاز كوجي", "biology"))
        self.assertFalse(detect("عرف جهاز كولجي", "physics"))

    def test_query_variants_cover_arabic_ocr_and_english_spellings(self):
        helpers, _calls, _events = load_helpers()
        variants = helpers["_golgi_query_variants"]("عرف جهاز كولجي")
        combined = " ".join(variants).lower()
        for term in ("كولجي", "جولجي", "كوجي", "golgi apparatus", "cisternae"):
            self.assertIn(term, combined)

    def test_ranker_rejects_negative_prokaryote_mention_and_prefers_definition(self):
        helpers, _calls, _events = load_helpers()
        rank = helpers["_rank_biology_golgi_hits"]
        ranked = rank([self.negative, self.incidental, self.exercise, self.dotted_prompt, self.structure, self.definition])
        self.assertEqual([item["page"] for item in ranked], [16, 17])
        self.assertEqual(ranked[0]["topic_key"], "golgi_definition")
        self.assertTrue(ranked[0]["definition_priority"])
        self.assertNotIn(11, [item["page"] for item in ranked])

    def test_search_expands_queries_filters_edition_and_returns_definition_pages(self):
        sources = [
            {
                "id": 1, "title": "كتاب الأحياء 2023", "kind": "book",
                "year": 2023, "subject": "biology", "source_pages": 271,
            },
            {
                "id": 2, "title": "كتاب الأحياء - الطبعة الثانية عشرة 2025",
                "kind": "book", "year": 2025, "subject": "biology",
                "source_pages": 228,
            },
        ]
        helpers, calls, events = load_helpers(
            source_rows=sources,
            search_rows=[self.negative, self.incidental, self.exercise, self.dotted_prompt, self.structure, self.definition],
        )
        hits = helpers["search_textbook_chunks"]("عرف جهاز كولجي", "biology", 5, "define")
        self.assertEqual([item["page"] for item in hits], [16, 17])
        self.assertGreater(len(calls), 1)
        self.assertTrue(all(call[3]["source_ids"] == [2] for call in calls))
        self.assertTrue(any(event[0][0] == "golgi_relevance_filter" for event in events))

    def test_relevant_hits_keeps_ranked_golgi_results(self):
        helpers, _calls, _events = load_helpers()
        ranked = helpers["_rank_biology_golgi_hits"]([
            self.negative, self.definition, self.structure,
        ])
        filtered = helpers["_relevant_hits"](ranked)
        self.assertEqual([item["page"] for item in filtered], [16, 17])


if __name__ == "__main__":
    unittest.main()
