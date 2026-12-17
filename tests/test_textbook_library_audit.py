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
        connection.executescript("""
            CREATE TABLE sources (
                id INTEGER PRIMARY KEY, title TEXT, kind TEXT,
                subject TEXT, year INTEGER, pages INTEGER
            );
            CREATE TABLE chunks (
                raw TEXT, norm TEXT, page INTEGER,
                subject TEXT, source_id INTEGER
            );
            INSERT INTO sources VALUES
                (1, 'كتاب الأحياء 2027', 'book', 'biology', 2027, 300),
                (2, 'كتاب الفيزياء 2027', 'book', 'physics', 2027, 250),
                (3, 'ملزمة أحياء', 'mulzama', 'biology', 2027, 100);
            INSERT INTO chunks VALUES
                ('مقطع أحياء', 'مقطع احياء', 10, 'biology', 1),
                ('', '', 11, 'physics', 1),
                ('مقطع يتيم', 'مقطع يتيم', 1, 'biology', 999);
        """)
        connection.commit()
        connection.close()

    def tearDown(self):
        self.temp.cleanup()

    def test_reports_book_coverage_and_mismatched_subjects(self):
        report = audit_database(self.path)
        summary = report["summary"]
        self.assertTrue(report["read_only"])
        self.assertEqual(summary["book_sources"], 2)
        self.assertEqual(summary["books_with_chunks"], 1)
        self.assertEqual(summary["books_without_chunks"], 1)
        self.assertEqual(summary["orphan_chunks"], 1)
        self.assertEqual(summary["empty_book_chunks"], 1)
        biology = next(x for x in report["books"] if x["source_id"] == 1)
        self.assertIn("subject_mismatch", biology["warnings"])
        self.assertIn("empty_chunks", biology["warnings"])
        physics = next(x for x in report["books"] if x["source_id"] == 2)
        self.assertIn("no_indexed_chunks", physics["warnings"])

    def test_does_not_modify_database(self):
        before = self.path.stat().st_size
        audit_database(self.path)
        self.assertEqual(self.path.stat().st_size, before)
        connection = sqlite3.connect(self.path)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM sources").fetchone()[0], 3)
        connection.close()

    def test_json_cli_is_machine_readable(self):
        from contextlib import redirect_stdout
        from io import StringIO

        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--database", str(self.path), "--json"]), 0)
        report = json.loads(output.getvalue())
        self.assertTrue(report["read_only"])
        self.assertEqual(report["summary"]["book_sources"], 2)

    def test_missing_database_fails_without_creating_it(self):
        missing = self.path.parent / "missing.sqlite3"
        self.assertFalse(missing.exists())
        with self.assertRaises(FileNotFoundError):
            audit_database(missing)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
