import ast
import contextlib
import re
import sqlite3
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_search_chunks(connection, use_fts=False):
    """Load the real search_chunks function against a tiny in-memory SQLite fixture."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    fn = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "search_chunks"
    )
    hit_cols = next(
        item for item in tree.body
        if isinstance(item, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "_HIT_COLS" for target in item.targets)
    )
    fuzzy_helpers = [
        item for item in tree.body
        if isinstance(item, ast.FunctionDef)
        and item.name in {"_token_edit_close", "_fuzzy_book_candidates"}
    ]
    module = ast.Module(body=[hit_cols] + fuzzy_helpers + [fn], type_ignores=[])

    @contextlib.contextmanager
    def db():
        yield connection

    class Log:
        @staticmethod
        def warning(*args, **kwargs):
            pass

    namespace = {
        "sqlite3": sqlite3,
        "log": Log(),
        "db": db,
        "tokens": lambda value: re.findall(r"\w+", (value or "").lower()),
        "HAS_FTS": use_fts,
        "HIDDEN_KINDS": set(),
        "_CM": {"ok": False},
        "SUBJECTS": {"biology": {}, "chemistry": {}},
    }
    exec(compile(module, str(SOURCE), "exec"), namespace)
    search = namespace["search_chunks"]
    search._token_edit_close = namespace["_token_edit_close"]
    return search


class SearchFallbackRankingTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript("""
            CREATE TABLE sources (
                id INTEGER PRIMARY KEY,
                title TEXT,
                kind TEXT,
                year INTEGER,
                pages INTEGER DEFAULT 0,
                round TEXT
            );
            CREATE TABLE chunks (
                raw TEXT,
                norm TEXT,
                page INTEGER,
                subject TEXT,
                source_id INTEGER
            );
            INSERT INTO sources(id, title, kind, year, pages, round)
            VALUES (1, 'كتاب الأحياء', 'book', 2025, 402, '');
        """)
        # أول 400 مقطع تحتوي كلمة عامة واحدة فقط؛ المقطع الأشد صلة يأتي بعدها.
        self.connection.executemany(
            "INSERT INTO chunks(raw, norm, page, subject, source_id) VALUES (?, ?, ?, ?, ?)",
            [
                (f"نص عام {i}", "common", i, "biology", 1)
                for i in range(400)
            ] + [
                ("النص الأكثر صلة", "common specific", 401, "biology", 1)
            ],
        )
        self.search = load_search_chunks(self.connection)

    def tearDown(self):
        self.connection.close()

    def test_fallback_ranks_stronger_matches_before_limit(self):
        hits = self.search("common specific", limit=5)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["page"], 401)
        self.assertEqual(hits[0]["cov"], 2)

    def test_identical_fragments_on_same_page_are_deduplicated_before_ranking(self):
        self.connection.executemany(
            "INSERT INTO chunks(raw, norm, page, subject, source_id) VALUES (?, ?, ?, ?, ?)",
            [
                ("نسخة نصية مكررة", "shared topic", 402, "biology", 1)
                for _index in range(12)
            ],
        )
        hits = self.search("shared topic", limit=5)
        same_page = [hit for hit in hits if hit["page"] == 402]
        self.assertEqual(len(same_page), 1)
        self.assertEqual(same_page[0]["cov"], 2)

    def test_fts_candidates_are_deduplicated_before_top_k(self):
        self.connection.execute("DROP TABLE chunks")
        self.connection.execute(
            "CREATE VIRTUAL TABLE chunks USING fts5("
            "raw UNINDEXED, norm, page UNINDEXED, subject UNINDEXED, source_id UNINDEXED)"
        )
        self.connection.executemany(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            [
                ("نسخة نصية مكررة", "shared topic", 402, "biology", 1)
                for _index in range(20)
            ] + [
                ("المقطع الأقوى", "shared topic special", 403, "biology", 1)
            ],
        )
        search = load_search_chunks(self.connection, use_fts=True)
        hits = search("shared topic", limit=5, kinds=("book",))
        page_402 = [hit for hit in hits if hit["page"] == 402]
        page_403 = [hit for hit in hits if hit["page"] == 403]
        self.assertEqual(len(page_402), 1)
        self.assertEqual(len(page_403), 1)

    def test_different_raw_passages_with_same_norm_are_not_discarded(self):
        self.connection.executemany(
            "INSERT INTO chunks(raw, norm, page, subject, source_id) VALUES (?, ?, ?, ?, ?)",
            [
                ("شرح علمي أول", "shared topic", 404, "biology", 1),
                ("شرح علمي ثانٍ", "shared topic", 404, "biology", 1),
            ],
        )
        hits = self.search("shared topic", limit=10)
        same_page = [hit for hit in hits if hit["page"] == 404]
        self.assertEqual(len(same_page), 2)

    def test_fts_dedup_keeps_distinct_raw_passages_with_same_norm(self):
        self.connection.execute("DROP TABLE chunks")
        self.connection.execute(
            "CREATE VIRTUAL TABLE chunks USING fts5("
            "raw UNINDEXED, norm, page UNINDEXED, subject UNINDEXED, source_id UNINDEXED)"
        )
        self.connection.executemany(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            [
                ("شرح علمي أول", "shared topic", 404, "biology", 1),
                ("شرح علمي أول", "shared topic", 404, "biology", 1),
                ("شرح علمي ثانٍ", "shared topic", 404, "biology", 1),
            ],
        )
        search = load_search_chunks(self.connection, use_fts=True)
        hits = search("shared topic", limit=10, kinds=("book",))
        same_page = [hit for hit in hits if hit["page"] == 404]
        self.assertEqual(len(same_page), 2)

    def test_fuzzy_fallback_recovers_one_adjacent_ocr_transposition_in_selected_book(self):
        self.connection.execute(
            "INSERT INTO sources(id,title,kind,year,pages,round) VALUES (2,'كتاب الكيمياء','book',2027,288,'')"
        )
        self.connection.execute(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            ("تعريف التركيز الموالرية", "تعريف التركيز موالريه", 12, "chemistry", 2),
        )
        hits = self.search(
            "مولاريه", subject="chemistry", limit=5,
            kinds=("book",), source_ids=[2]
        )
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["page"], 12)
        self.assertTrue(hits[0]["fuzzy_match"])

    def test_fuzzy_fallback_requires_explicit_eligible_book_ids(self):
        self.connection.execute(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            ("تركيز الموالرية", "تركيز موالريه", 12, "biology", 1),
        )
        # Subject-only search is not sufficient: old editions could still exist for that subject.
        hits = self.search(
            "مولاريه", subject="biology", limit=5, kinds=("book",)
        )
        self.assertEqual(hits, [])

    def test_fuzzy_fallback_never_reads_a_different_book_or_subject(self):
        self.connection.execute(
            "INSERT INTO sources(id,title,kind,year,pages,round) VALUES (2,'كتاب الكيمياء','book',2027,288,'')"
        )
        self.connection.execute(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            ("تركيز الموالرية", "تركيز موالريه", 12, "chemistry", 2),
        )
        # The matching passage is deliberately excluded from the requested source IDs.
        hits = self.search(
            "مولاريه", subject="chemistry", limit=5,
            kinds=("book",), source_ids=[1]
        )
        self.assertEqual(hits, [])

    def test_one_edit_match_supports_substitution_insertion_and_transposition(self):
        _token_edit_close = self.search._token_edit_close
        self.assertTrue(_token_edit_close("موالريه", "مولاريه"))
        self.assertTrue(_token_edit_close("الفيزياء", "الفيزياا"))
        self.assertTrue(_token_edit_close("مغناطيسي", "مغناطيس"))
        self.assertFalse(_token_edit_close("كهرباء", "مغناطيسي"))
        self.assertFalse(_token_edit_close("ph", "pH"))

    def test_fallback_still_respects_requested_subject(self):
        self.connection.execute(
            "INSERT INTO chunks(raw, norm, page, subject, source_id) VALUES (?, ?, ?, ?, ?)",
            ("مقطع خارج المادة", "common specific", 999, "physics", 1),
        )
        hits = self.search("common specific", subject="biology", limit=5)
        self.assertNotIn(999, [hit["page"] for hit in hits])


    def test_fuzzy_fallback_finds_older_match_after_more_than_5000_newer_chunks(self):
        # The correct OCR-near passage is deliberately oldest; newer unrelated
        # chunks must not hide it behind an arbitrary rowid window.
        self.connection.execute(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            ("تركيز الموالرية", "موالريه", 777, "biology", 1),
        )
        self.connection.executemany(
            "INSERT INTO chunks(raw,norm,page,subject,source_id) VALUES(?,?,?,?,?)",
            [
                (f"نص غير مطابق {index}", f"unrelatedtoken{index:05d}", 1000 + index, "biology", 1)
                for index in range(5001)
            ],
        )
        hits = self.search(
            "مولاريه", subject="biology", limit=5,
            kinds=("book",), source_ids=[1]
        )
        self.assertTrue(hits)
        self.assertEqual(hits[0]["page"], 777)
        self.assertTrue(hits[0]["fuzzy_match"])



if __name__ == "__main__":
    unittest.main()
