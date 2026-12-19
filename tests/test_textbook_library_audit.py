import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.audit_textbook_library import audit_database, main


class TextbookLibraryAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "teacher.sqlite3"
        connection = sqlite3.connect(self.path)
        connection.executescript(
            """
            CREATE TABLE sources (
                id INTEGER PRIMARY KEY,
                title TEXT,
                kind TEXT,
                subject TEXT,
                year INTEGER,
                pages INTEGER,
                chunks INTEGER
            );
            CREATE TABLE chunks (
                norm TEXT,
                raw TEXT,
                source_id INTEGER,
                subject TEXT,
                page INTEGER
            );
            INSERT INTO sources VALUES
                (1, 'كتاب الكيمياء 2027', 'book', 'chemistry', 2027, 200, 2),
                (2, 'كتاب الفيزياء 2027', 'book', 'physics', 2027, 240, 2),
                (3, 'كتاب الأحياء 2027', 'book', 'biology', 2027, 300, 0),
                (4, 'ملزمة فيزياء', 'mulzama', 'physics', 2027, 50, 1);
            INSERT INTO chunks VALUES
                ('المولاريه وعدد المولات', 'المولارية وعدد المولات', 1, 'chemistry', 18),
                ('حساب المولاريه وحجم المحلول', 'حساب المولارية وحجم المحلول', 1, 'chemistry', 19),
                ('التيارات الدوامه وقانون فاراداي', 'التيارات الدوامية وقانون فاراداي', 2, 'physics', 62),
                ('قانون لنز والفيض المغناطيسي', 'قانون لنز والفيض المغناطيسي', 2, 'physics', 63),
                ('مقطع يتيم', 'مقطع يتيم', 999, 'physics', 1),
                ('مقطع ملزمة', 'مقطع ملزمة', 4, 'physics', 1);
            """
        )
        connection.commit()
        connection.close()

    def tearDown(self):
        self.temp.cleanup()

    def test_reports_book_coverage_metadata_mismatch_and_subjects(self):
        report = audit_database(self.path)
        summary = report["summary"]
        self.assertTrue(report["read_only"])
        self.assertEqual(summary["book_sources"], 3)
        self.assertEqual(summary["books_with_chunks"], 2)
        self.assertEqual(summary["books_without_chunks"], 1)
        self.assertEqual(summary["books_with_chunk_count_mismatch"], 1)
        self.assertEqual(summary["orphan_chunks"], 1)
        self.assertEqual(summary["actual_book_chunks"], 4)
        physics = next(book for book in report["books"] if book["source_id"] == 2)
        self.assertNotIn("subject_mismatch", physics["warnings"])

    def test_probe_terms_find_only_book_sources_and_never_emit_chunk_text(self):
        report = audit_database(self.path)
        probes = {item["id"]: item for item in report["retrieval_probes"]}
        self.assertEqual(probes["molarity"]["matching_book_count"], 1)
        self.assertEqual(probes["eddy_currents"]["matching_book_count"], 1)
        self.assertEqual(probes["faraday_lenz"]["matching_book_count"], 1)
        encoded = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("مقطع يتيم", encoded)
        self.assertNotIn("مقطع ملزمة", encoded)
        self.assertNotIn("حساب المولارية وحجم المحلول", encoded)

    def test_database_is_opened_read_only(self):
        before = self.path.read_bytes()
        report = audit_database(self.path)
        after = self.path.read_bytes()
        self.assertTrue(report["read_only"])
        self.assertEqual(before, after)

    def test_json_cli_is_machine_readable(self):
        from contextlib import redirect_stdout
        from io import StringIO

        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--database", str(self.path), "--json"]), 0)
        report = json.loads(output.getvalue())
        self.assertTrue(report["read_only"])
        self.assertEqual(report["audit_version"], 2)

    def test_missing_database_fails_without_creating_it(self):
        missing = self.path.parent / "missing.sqlite3"
        self.assertFalse(missing.exists())
        with self.assertRaises(FileNotFoundError):
            audit_database(missing)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
