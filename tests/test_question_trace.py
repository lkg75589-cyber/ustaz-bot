import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

from tools import question_trace


class QuestionTraceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path_patch = mock.patch.object(
            question_trace, "_PATH", Path(self.temp.name) / "question_traces.jsonl"
        )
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

    def test_live_trace_is_visible_before_answer_and_finalizes(self):
        trace_id = question_trace.begin_trace("اشرح قانون نيوتن", "app", "physics")
        question_trace.record_event(
            "textbook_search", "البحث في الكتاب", "running", "جارٍ البحث"
        )
        live = question_trace.get_trace(trace_id)
        self.assertEqual(live["status"], "running")
        self.assertEqual(live["current_stage"], "البحث في الكتاب")
        self.assertEqual(question_trace.list_traces()[0]["status"], "running")

        question_trace.record_event(
            "provider_model_attempt", "Groq · model-x", "success",
            "نجحت المحاولة", 120, {"provider": "groq", "model": "model-x", "key_index": 1}
        )
        question_trace.finish_trace(
            ("الجواب النهائي", []), False, "app",
            {"subject": "physics", "prov": "groq",
             "hits": [{"title": "كتاب الفيزياء", "page": 23, "raw": "نص الدليل"}]},
            started_at=time.time() - 0.2,
        )
        done = question_trace.get_trace(trace_id)
        self.assertEqual(done["status"], "complete")
        self.assertEqual(done["answer"], "الجواب النهائي")
        self.assertEqual(done["sources"][0]["page"], 23)
        self.assertEqual(done["events"][-1]["key"], "final_answer")
        self.assertEqual(done["provider_attempts"][0]["model"], "model-x")

    def test_trace_context_is_thread_local(self):
        trace_id = question_trace.begin_trace("سؤال", "telegram", "math")
        result = []

        def worker():
            result.append(question_trace.record_event("other", "خيط آخر", "ok"))

        import threading
        thread = threading.Thread(target=worker)
        thread.start()
        thread.join()
        self.assertEqual(result, [False])
        self.assertIsNotNone(question_trace.get_trace(trace_id))


    def test_trace_metadata_drops_unapproved_secret_fields(self):
        clean = question_trace._safe_meta({
            "provider": "groq",
            "model": "model-x",
            "api_key": "must-not-be-stored",
            "authorization": "Bearer secret",
            "student_text": "private payload",
        })
        self.assertEqual(clean, {"provider": "groq", "model": "model-x"})

    def test_source_excerpt_is_bounded_and_unexpected_fields_are_omitted(self):
        excerpt = "دليل تجريبي " * 100
        clean = question_trace._clean_sources([{
            "title": "كتاب اختبار",
            "page": 7,
            "raw": excerpt,
            "api_key": "must-not-be-stored",
        }])
        self.assertEqual(len(clean), 1)
        self.assertLessEqual(len(clean[0]["excerpt"]), 700)
        self.assertNotIn("api_key", clean[0])
        self.assertEqual(clean[0]["page"], 7)


if __name__ == "__main__":
    unittest.main()
