import json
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


    def test_credentials_are_redacted_from_question_events_answer_and_sources(self):
        secrets = [
            "sk-1234567890abcdefghijklmnop",
            "gsk_1234567890abcdefghijklmnop",
            "AIza1234567890abcdefghijklmnopqrst",
            "ghp_1234567890abcdefghijklmnopqrstuv",
            "github_pat_1234567890abcdefghijklmnopqrstuv",
            "123456:abcdefghijklmnopqrstuvwxyzABCDE",
        ]
        trace_id = question_trace.begin_trace(
            "سؤال " + " ".join(secrets), "telegram", "physics"
        )
        question_trace.record_event(
            "provider_attempt", "محاولة", "ok",
            "Authorization: Bearer abc.def.ghi",
            meta={
                "provider": "test",
                "reason": "token=" + secrets[0],
                "source_titles": ["عنوان?key=" + secrets[1]],
            },
        )
        question_trace.finish_trace(
            "الجواب " + " ".join(secrets), False, "telegram",
            {
                "subject": "physics",
                "hits": [{"title": "كتاب", "raw": "دليل access_token=" + secrets[0]}],
                "provider_attempts": [
                    {"provider": "test", "model": "m", "reason": "token=" + secrets[1],
                     "status": "failed", "key_index": 1}
                ],
            },
        )
        row = question_trace.get_trace(trace_id)
        serialized = json.dumps(row, ensure_ascii=False)
        for secret in secrets:
            with self.subTest(secret_prefix=secret[:8]):
                self.assertNotIn(secret, serialized)
        self.assertIn("[REDACTED_KEY]", serialized)
        self.assertIn("[REDACTED_GITHUB_TOKEN]", serialized)
        self.assertIn("[REDACTED_BOT_TOKEN]", serialized)
        self.assertIn("[REDACTED]", serialized)

    def test_redaction_happens_before_truncation_and_catches_bare_provider_keys(self):
        secret = "gsk_1234567890abcdefghijklmnop"
        clipped = question_trace._redact_text("x" * 690 + " " + secret, 700)
        self.assertNotIn(secret, clipped)
        self.assertNotIn("gsk_123456", clipped)

    def test_legacy_trace_rows_are_redacted_and_rewritten_on_read(self):
        secret = "sk-1234567890abcdefghijklmnop"
        trace_id = "Q-20261217-000000-abcdef"
        legacy = {
            "id": trace_id,
            "ts": time.time(),
            "question": "سؤال api_key=" + secret,
            "answer": "جواب " + secret,
            "events": [{"key": "provider", "label": "محاولة", "detail": "Bearer " + secret}],
            "provider_attempts": [
                {"provider": "test", "model": "m", "reason": "token=" + secret,
                 "status": "failed", "key_index": 1}
            ],
            "sources": [{"title": "كتاب", "excerpt": "دليل " + secret}],
        }
        question_trace._PATH.write_text(
            __import__("json").dumps(legacy, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        row = question_trace.get_trace(trace_id)
        persisted = question_trace._PATH.read_text(encoding="utf-8")

        self.assertNotIn(secret, __import__("json").dumps(row, ensure_ascii=False))
        # Reads are now side-effect free: legacy values are redacted in memory,
        # while the one-time migration is handled separately from hot trace events.
        self.assertIn(secret, persisted)

    def test_user_biology_question_is_preserved_in_real_trace_shape(self):
        question = "عرف جهاز كولجي"
        trace_id = question_trace.begin_trace(question, "telegram", "biology")
        question_trace.record_event(
            "subject_resolved", "تحديد المادة", "ok", "تم تحديد الأحياء",
            meta={"subject": "biology"},
        )
        question_trace.finish_trace(
            "مطلوب التحقق من دليل الكتاب", False, "telegram",
            {"subject": "biology", "kind": "study", "hits": []},
        )
        trace = question_trace.get_trace(trace_id)
        self.assertEqual(trace["question"], question)
        self.assertEqual(trace["subject"], "biology")
        self.assertEqual(trace["status"], "complete")
        self.assertEqual(trace["source_count"], 0)
        self.assertEqual(trace["events"][-1]["key"], "final_answer")

    def test_user_capacitor_question_is_preserved_in_real_trace_shape(self):
        question = "كيفية شحن المتسعة"
        trace_id = question_trace.begin_trace(question, "telegram", "physics")
        question_trace.record_event(
            "subject_resolved", "تحديد المادة", "ok", "تم تحديد الفيزياء",
            meta={"subject": "physics"},
        )
        question_trace.record_event(
            "textbook_search", "استرجاع مصادر الكتاب", "ok",
            "اكتمل البحث دون افتراض وجود مصدر",
            meta={"subject": "physics", "source_count": 0},
        )
        question_trace.finish_trace(
            "مطلوب التحقق من دليل الكتاب", False, "telegram",
            {"subject": "physics", "kind": "study", "hits": []},
        )
        trace = question_trace.get_trace(trace_id)
        self.assertEqual(trace["question"], question)
        self.assertEqual(trace["subject"], "physics")
        self.assertEqual(trace["status"], "complete")
        self.assertEqual(trace["source_count"], 0)
        self.assertEqual(
            [event["key"] for event in trace["events"]],
            ["subject_resolved", "textbook_search", "final_answer"],
        )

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
