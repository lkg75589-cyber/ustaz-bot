import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.export_reviewed_sft import export_approved_queue


class ReviewedSFTExportTests(unittest.TestCase):
    def _db(self, path, rows):
        with sqlite3.connect(path) as con:
            con.execute("CREATE TABLE review_items (id TEXT PRIMARY KEY,payload TEXT NOT NULL,status TEXT NOT NULL,created_at INTEGER NOT NULL,reviewed_at INTEGER,reviewer TEXT,decision_note TEXT)")
            con.executemany("INSERT INTO review_items VALUES(?,?,?,?,?,?,?)", rows)

    def _row(self, item_id, question, payload=None, status="approved", reviewer="teacher"):
        item = payload or {
            "subject": "رياضيات", "question": question, "proposed_answer": "الجواب الصحيح",
            "source_title": "كتاب الرياضيات", "edition": "2026-2027", "page": 12,
            "evidence": "نص الدليل من الصفحة",
        }
        return (item_id, json.dumps(item, ensure_ascii=False), status, 1, 2, reviewer, "")

    def test_exports_only_approved_items_with_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = Path(tmp)/"review.sqlite", Path(tmp)/"data.jsonl"
            self._db(db, [self._row("a", "ما هو السؤال؟"), self._row("b", "سؤال pending", status="pending")])
            report = export_approved_queue(db, out)
            rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(report["approved_records"], 1)
            self.assertEqual(len(rows), 1)
            self.assertIn("الصفحة: 12", rows[0]["text"])
            self.assertNotIn("نص الدليل من الصفحة", rows[0]["text"])
            self.assertEqual(rows[0]["provenance"]["reviewer"], "teacher")
            self.assertEqual(len(rows[0]["provenance"]["evidence_sha256"]), 64)

    def test_question_variants_share_a_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = Path(tmp)/"review.sqlite", Path(tmp)/"data.jsonl"
            self._db(db, [self._row("a", "ما هو السؤال؟"), self._row("b", "ما هو السؤال؟")])
            export_approved_queue(db, out)
            rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows[0]["split"], rows[1]["split"])

    def test_private_student_fields_are_rejected_recursively(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = Path(tmp)/"review.sqlite", Path(tmp)/"data.jsonl"
            payload = {
                "subject": "رياضيات", "question": "س", "proposed_answer": "ج",
                "source_title": "كتاب", "edition": "2027", "page": 1,
                "evidence": "دليل", "metadata": {"telegram_id": "123"},
            }
            self._db(db, [self._row("a", "س", payload)])
            with self.assertRaises(ValueError):
                export_approved_queue(db, out)

    def test_more_private_identity_keys_are_rejected_recursively(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = Path(tmp)/"review.sqlite", Path(tmp)/"data.jsonl"
            payload = {
                "subject": "رياضيات", "question": "س", "proposed_answer": "ج",
                "source_title": "كتاب", "edition": "2027", "page": 1,
                "evidence": "دليل", "metadata": {"student_name": "طالب", "telegram-username": "secret"},
            }
            self._db(db, [self._row("a", "س", payload)])
            with self.assertRaises(ValueError):
                export_approved_queue(db, out)

    def test_three_independent_questions_produce_all_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = Path(tmp)/"review.sqlite", Path(tmp)/"data.jsonl"
            rows = [self._row("a", "سؤال رياضيات"), self._row("b", "سؤال فيزياء"), self._row("c", "سؤال كيمياء")]
            self._db(db, rows)
            export_approved_queue(db, out)
            splits = {json.loads(x)["split"] for x in out.read_text(encoding="utf-8").splitlines()}
            self.assertEqual(splits, {"train", "validation", "test"})

    def test_unreviewed_or_missing_provenance_never_enters_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = Path(tmp)/"review.sqlite", Path(tmp)/"data.jsonl"
            payload = {"subject": "رياضيات", "question": "س", "proposed_answer": "ج"}
            self._db(db, [self._row("a", "س", payload)])
            with self.assertRaises(ValueError):
                export_approved_queue(db, out)


if __name__ == "__main__":
    unittest.main()
