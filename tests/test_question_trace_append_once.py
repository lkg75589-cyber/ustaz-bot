import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tools import question_trace


class QuestionTraceAppendOnceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(
            question_trace, "_PATH", Path(self.temp.name) / "traces.jsonl"
        )
        self.patch.start()
        self.running_patch = mock.patch.dict(question_trace._RUNNING, {}, clear=True)
        self.running_patch.start()
        self.prune_patch = mock.patch.object(
            question_trace, "_LAST_PRUNE_MONOTONIC", time.monotonic()
        )
        self.prune_patch.start()
        question_trace._CTX.trace_id = None
        question_trace._CTX.part = None
        question_trace._CTX.total = None

    def tearDown(self):
        question_trace._CTX.trace_id = None
        question_trace._CTX.part = None
        question_trace._CTX.total = None
        self.prune_patch.stop()
        self.running_patch.stop()
        self.patch.stop()
        self.temp.cleanup()

    def test_hot_path_does_not_read_or_rewrite_history_and_appends_once(self):
        path = question_trace._PATH
        path.write_text(
            "".join(json.dumps({"id": f"Q-old-{i}", "ts": 1}) + "\n" for i in range(200)),
            encoding="utf-8",
        )
        original = path.read_text(encoding="utf-8")
        with mock.patch.object(question_trace, "_read_rows", side_effect=AssertionError("history read on hot path")):
            trace_id = question_trace.begin_trace("سؤال تجريبي", "telegram", "physics")
            for index in range(22):
                self.assertTrue(question_trace.record_event(f"stage_{index}", f"مرحلة {index}"))
            self.assertTrue(question_trace.finish_trace("إجابة", False, "telegram", {"subject": "physics"}))
        after = path.read_text(encoding="utf-8")
        self.assertTrue(after.startswith(original))
        self.assertEqual(len(after.splitlines()), 201)
        saved = json.loads(after.splitlines()[-1])
        self.assertEqual(saved["id"], trace_id)
        self.assertEqual(saved["status"], "complete")
        self.assertEqual(len(saved["events"]), 23)

    def test_expired_history_is_compacted_only_on_hourly_prune(self):
        path = question_trace._PATH
        now = time.time()
        path.write_text(
            json.dumps({"id": "Q-expired", "ts": now - question_trace._RETENTION - 10}) + "\n"
            + json.dumps({"id": "Q-recent", "ts": now}) + "\n",
            encoding="utf-8",
        )
        question_trace._LAST_PRUNE_MONOTONIC = time.monotonic() - question_trace._PRUNE_INTERVAL_SECONDS - 1
        trace_id = question_trace.begin_trace("سؤال جديد", "telegram", "physics")
        self.assertTrue(question_trace.finish_trace("جواب", False, "telegram", {}))
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        ids = {row["id"] for row in rows}
        self.assertNotIn("Q-expired", ids)
        self.assertIn("Q-recent", ids)
        self.assertIn(trace_id, ids)

    def test_running_trace_is_visible_without_disk_write(self):
        with mock.patch.object(question_trace, "_append_row", side_effect=AssertionError("early write")):
            trace_id = question_trace.begin_trace("سؤال حي", "app", "chemistry")
            question_trace.record_event("retrieval", "استرجاع", "running")
            self.assertEqual(question_trace.get_trace(trace_id)["status"], "running")
            self.assertEqual(question_trace.list_traces()[0]["status"], "running")

    def test_finished_trace_is_persisted_and_retrievable(self):
        trace_id = question_trace.begin_trace("سؤال مكتمل", "telegram", "biology")
        question_trace.record_event("retrieval", "البحث", "ok")
        self.assertTrue(question_trace.finish_trace("جواب", False, "telegram", {"subject": "biology"}))
        self.assertEqual(question_trace.get_trace(trace_id)["answer"], "جواب")


if __name__ == "__main__":
    unittest.main()
