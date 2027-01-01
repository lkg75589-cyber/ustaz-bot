import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import question_trace


ROOT = Path(__file__).resolve().parents[1]


def load_hit_serializers():
    source = (ROOT / "bot.py").read_text(encoding="utf-8")
    tree = ast.parse(source, filename="bot.py")
    names = {"_hit_ref", "_hit_min"}
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    if {node.name for node in nodes} != names:
        raise AssertionError("answer source serializers are missing")
    namespace = {"CURRICULUM_PROFILE": "test-profile"}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "bot.py", "exec"), namespace)
    return namespace["_hit_ref"], namespace["_hit_min"]


class SourceChunkIdentityTests(unittest.TestCase):
    def setUp(self):
        self.hit_ref, self.hit_min = load_hit_serializers()
        self.temp = tempfile.TemporaryDirectory()
        self.trace_path = Path(self.temp.name) / "traces.jsonl"
        self.path_patch = mock.patch.object(question_trace, "_PATH", self.trace_path)
        self.path_patch.start()
        question_trace._CTX.trace_id = None
        question_trace._CTX.part = None
        question_trace._CTX.total = None

    def tearDown(self):
        question_trace._CTX.trace_id = None
        question_trace._CTX.part = None
        question_trace._CTX.total = None
        self.path_patch.stop()
        self.temp.cleanup()

    def test_retrieved_rowid_survives_answer_ref_cache_and_trace(self):
        hit = {
            "rid": 731,
            "sid": 42,
            "page": 16,
            "title": "كتاب الأحياء",
            "kind": "book",
            "raw": "نص اختبار غير معتمد كمحتوى كتاب",
            "cov": 2,
            "qn": 2,
        }

        answer_ref = self.hit_ref(hit)
        cache_ref = self.hit_min(hit)
        self.assertEqual(answer_ref["chunk_rowid"], 731)
        self.assertEqual(cache_ref["chunk_rowid"], 731)

        trace_id = question_trace.begin_trace("عرف جهاز كولجي", "telegram", "biology")
        question_trace.finish_trace(
            "إجابة اختبارية", False, "telegram",
            {"subject": "biology", "kind": "study", "hits": [answer_ref, cache_ref]},
        )
        trace = question_trace.get_trace(trace_id)
        self.assertEqual(trace["sources"][0]["sid"], 42)
        self.assertEqual(trace["sources"][0]["chunk_rowid"], 731)
        self.assertEqual(trace["sources"][1]["chunk_rowid"], 731)

    def test_explicit_chunk_rowid_takes_precedence_over_legacy_rid(self):
        hit = {"rid": 10, "chunk_rowid": 99, "sid": 4, "page": 3, "raw": "test"}
        self.assertEqual(self.hit_ref(hit)["chunk_rowid"], 99)
        self.assertEqual(self.hit_min(hit)["chunk_rowid"], 99)

    def test_legacy_trace_sanitizer_preserves_numeric_chunk_rowid(self):
        row = {
            "id": "legacy",
            "sources": [{
                "sid": 42,
                "page": 16,
                "chunk_rowid": 731,
                "chunk_id": "biology:42:16",
            }],
        }
        cleaned = question_trace._sanitize_trace_row(row)
        self.assertEqual(cleaned["sources"][0]["chunk_rowid"], 731)
        self.assertEqual(cleaned["sources"][0]["sid"], 42)
        self.assertEqual(cleaned["sources"][0]["page"], 16)

    def test_legacy_jsonl_read_preserves_numeric_chunk_rowid(self):
        legacy = {
            "id": "Q-legacy",
            "ts": 1,
            "sources": [{
                "sid": 42,
                "page": 16,
                "chunk_rowid": 731,
                "chunk_id": "biology:42:16",
            }],
        }
        self.trace_path.write_text(
            json.dumps(legacy, ensure_ascii=False) + "\\n",
            encoding="utf-8",
        )
        rows = question_trace._read_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["sources"][0]["chunk_rowid"], 731)
        self.assertEqual(rows[0]["sources"][0]["sid"], 42)


if __name__ == "__main__":
    unittest.main()
