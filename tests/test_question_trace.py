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

    def test_free_text_credentials_are_redacted_before_persistence(self):
        secret = "sk-1234567890abcdefghijklmnop"
        bot_token = "123456:abcdefghijklmnopqrstuvwxyzABCDE"
        trace_id = question_trace.begin_trace(
            "سؤال api_key=" + secret, "telegram", "physics"
        )
        question_trace.record_event(
            "provider_attempt", "محاولة", "ok",
            "Authorization: Bearer abc.def.ghi",
            meta={"provider": "test", "reason": "token=" + secret,
                  "source_titles": ["عنوان?key=" + secret]},
        )
        question_trace.finish_trace(
            "الجواب " + secret + " " + bot_token, False, "telegram",
            {"subject": "physics", "hits": [
                {"title": "كتاب", "raw": "دليل access_token=" + secret}
            ]},
        )
        row = question_trace.get_trace(trace_id)
        serialized = str(row)
        self.assertNotIn(secret, serialized)
        self.assertNotIn(bot_token, serialized)
        self.assertIn("[REDACTED_KEY]", serialized)
        self.assertIn("[REDACTED_BOT_TOKEN]", serialized)
        self.assertIn("[REDACTED]", serialized)


    def test_redaction_runs_before_truncation_and_handles_bare_token_assignment(self):
        secret = "sk-1234567890abcdefghijklmnop"
        clipped = question_trace._redact_text("x" * 690 + secret, 700)
        self.assertNotIn(secret, clipped)
        self.assertNotIn("sk-1234567890", clipped)

        trace_id = question_trace.begin_trace("سؤال", "telegram", "physics")
        question_trace.finish_trace(
            "جواب", False, "telegram",
            {"subject": "physics", "provider_attempts": [
                {"provider": "test", "model": "m", "reason": "token=" + secret,
                 "status": "failed", "key_index": 1}
            ]},
        )
        row = question_trace.get_trace(trace_id)
        self.assertNotIn(secret, str(row["provider_attempts"]))
        self.assertIn("[REDACTED]", str(row["provider_attempts"]))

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


if __name__ == "__main__":
    unittest.main()
