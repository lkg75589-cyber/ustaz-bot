import json
import tempfile
import unittest
from pathlib import Path

from tools.export_dashboard_metrics import build_metrics, export_metrics


class DashboardMetricsExportTests(unittest.TestCase):
    def test_exports_only_aggregate_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            output = Path(tmp) / "public" / "metrics.json"
            events.write_text(json.dumps({
                "request_id": "private-request-id",
                "question_sha256": "private-question-hash",
                "decision": "candidate_for_review",
                "stage_status": {"context": "ok", "textbook_retrieval": "ok",
                                 "evidence": "ok"},
                "provider_status": {"ollama:model": "ok"},
                "intent": "study",
                "raw_question": "لا يجب أن يظهر",
                "raw_answer": "لا يجب أن يظهر",
            }, ensure_ascii=False) + "\n", encoding="utf-8")
            result = export_metrics(events, output)
            public = output.read_text(encoding="utf-8")
            self.assertEqual(result["total_questions"], 1)
            self.assertEqual(result["with_sources"], 1)
            self.assertEqual(result["candidate_for_review"], 1)
            self.assertEqual(result["answered"], 0)
            self.assertEqual(result["stages"]["model"], 1)
            self.assertEqual(result["stages"]["parallel_ai"], 0)
            self.assertNotIn("private-request-id", public)
            self.assertNotIn("private-question-hash", public)
            self.assertNotIn("لا يجب أن يظهر", public)
            self.assertEqual(json.loads(public)["status"], "live")

    def test_missing_events_remains_not_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = build_metrics(Path(tmp) / "missing.jsonl")
            self.assertEqual(result["status"], "awaiting_bot_integration")
            self.assertEqual(result["total_questions"], 0)

    def test_unexpected_json_decision_types_do_not_crash_aggregate_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            rows = [
                {"decision": ["not", "hashable"], "stage_status": [], "provider_status": {"bad": {"nested": True}}},
                {"decision": {"unexpected": "object"}},
                {"decision": "answered", "stage_status": {"answer": "ok"}},
            ]
            events.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            result = build_metrics(events)
            self.assertEqual(result["total_questions"], 3)
            self.assertEqual(result["answered"], 1)
            self.assertEqual(result["candidate_for_review"], 0)
            self.assertEqual(result["stages"]["answer"], 1)

    def test_provider_fallback_failures_are_not_counted_as_request_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            events.write_text(json.dumps({
                "decision": "answered",
                "stage_status": {"retrieval": "ok", "answer": "ok"},
                "provider_status": {"groq": "error", "gemini": "ok"},
            }) + "\n", encoding="utf-8")
            result = build_metrics(events)
            self.assertEqual(result["answered"], 1)
            self.assertEqual(result["stages"]["error"], 0)
            self.assertEqual(result["stages"]["provider_errors"], 1)

    def test_request_level_stage_failure_remains_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            events.write_text(json.dumps({
                "decision": "review_required",
                "stage_status": {"retrieval": "timeout"},
                "provider_status": {"groq": "error"},
            }) + "\n", encoding="utf-8")
            result = build_metrics(events)
            self.assertEqual(result["stages"]["error"], 1)
            self.assertEqual(result["stages"]["provider_errors"], 1)

    def test_exact_successful_bot_row_does_not_count_error_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            # This is the exact stage shape emitted by bot._record_dashboard_event.
            events.write_text(json.dumps({
                "decision": "answered",
                "stage_status": {
                    "received": "ok", "context": "ok", "retrieval": "empty",
                    "evidence": "missing", "model": "ok", "answer": "ok",
                    "error": "ok",
                },
                "provider_status": {"model": "ok"},
                "intent": "study",
                "cache_hit": False,
                "subject_resolved": True,
                "indexed_year": 2027,
            }) + "\n", encoding="utf-8")
            result = build_metrics(events)
            self.assertEqual(result["schema_version"], 2)
            self.assertEqual(result["total_questions"], 1)
            self.assertEqual(result["study_questions"], 1)
            self.assertEqual(result["answered"], 1)
            self.assertEqual(result["study_answered"], 1)
            self.assertEqual(result["stages"]["error"], 0)
            self.assertEqual(result["stages"]["received"], 1)

    def test_source_rate_excludes_chat_and_legacy_unknown_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            rows = [
                {
                    "decision": "answered",
                    "stage_status": {"retrieval": "ok", "answer": "ok", "error": "ok"},
                    "provider_status": {"model": "ok"},
                    "intent": "chat",
                },
                {
                    "decision": "answered",
                    "stage_status": {"retrieval": "ok", "answer": "ok", "error": "ok"},
                    "provider_status": {"model": "ok"},
                    "intent": "study",
                    "subject_resolved": True,
                    "cache_hit": True,
                },
                {
                    "decision": "answered",
                    "stage_status": {"retrieval": "ok", "answer": "ok", "error": "ok"},
                    "provider_status": {"model": "ok"},
                },
            ]
            events.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )
            result = build_metrics(events)
            self.assertEqual(result["total_questions"], 3)
            self.assertEqual(result["study_questions"], 1)
            self.assertEqual(result["chat_questions"], 1)
            self.assertEqual(result["unknown_intent_questions"], 1)
            self.assertEqual(result["with_sources"], 1)
            self.assertEqual(result["study_with_sources"], 1)
            self.assertEqual(result["study_cache_hits"], 1)
            self.assertEqual(result["subject_resolved"], 1)
            self.assertEqual(result["stages"]["error"], 0)

    def test_malformed_lines_are_ignored_and_errors_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"
            events.write_text("not-json\n" + json.dumps({
                "decision": "review_required",
                "stage_status": {"textbook_retrieval": "timeout"},
                "provider_status": {"local_model": "error"},
            }) + "\n", encoding="utf-8")
            result = build_metrics(events)
            self.assertEqual(result["total_questions"], 1)
            self.assertEqual(result["stages"]["error"], 1)
            self.assertEqual(result["stages"]["retrieval"], 0)


if __name__ == "__main__":
    unittest.main()
