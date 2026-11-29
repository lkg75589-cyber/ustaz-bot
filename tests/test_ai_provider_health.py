"""Regression tests for periodic AI provider health and owner-only release reports."""
import ast
import unittest
from pathlib import Path
from unittest.mock import MagicMock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot (11).py"


def load_function(name, namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == name)
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace[name]


class AIProviderHealthTests(unittest.TestCase):
    def test_model_ranking_prefers_healthy_fast_model(self):
        lock = MagicMock()
        lock.__enter__ = Mock(return_value=None)
        lock.__exit__ = Mock(return_value=False)
        state = {
            "lock": lock,
            "checked_at": 100.0,
            "models": {
                "groq/slow": [{"key": 1, "ok": True, "ms": 800}],
                "groq/fast": [{"key": 1, "ok": True, "ms": 120}],
                "groq/broken": [{"key": 1, "ok": False, "ms": 0}],
            },
        }
        rank = load_function("ai_health_models", {
            "AI_HEALTH": state,
            "time": type("Clock", (), {"time": staticmethod(lambda: 110.0)}),
            "AI_HEALTH_INTERVAL": 120,
        })
        self.assertEqual(rank("groq", ["slow", "broken", "fast"]), ["fast", "slow", "broken"])

    def test_key_ranking_prefers_healthy_fast_key_without_dropping_fallbacks(self):
        lock = Mock()
        lock.__enter__ = Mock(return_value=None)
        lock.__exit__ = Mock(return_value=False)
        state = {
            "lock": lock,
            "checked_at": 100.0,
            "models": {"groq/model": [
                {"key": 1, "ok": False, "ms": 0},
                {"key": 2, "ok": True, "ms": 200},
                {"key": 3, "ok": True, "ms": 90},
            ]},
        }
        rank = load_function("ai_health_keys", {
            "AI_HEALTH": state,
            "time": type("Clock", (), {"time": staticmethod(lambda: 110.0)}),
            "AI_HEALTH_INTERVAL": 120,
        })
        self.assertEqual(rank("groq", "model", ["k1", "k2", "k3"]), [2, 1, 0])

    def test_health_loop_interval_is_two_minutes(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("AI_HEALTH_INTERVAL = 120", source)
        self.assertIn("threading.Thread(target=ai_health_loop", source)
        self.assertIn("max_tokens\": 1", source)

    def test_release_report_is_sent_to_owner_ids_only(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index('if "VERSION_REPORT.html" in changed:')
        end = source.index("    return changed", start)
        block = source[start:end]
        self.assertIn("for owner_id in sorted(OWNER_IDS)", block)
        self.assertIn("bot.send_document(owner_id", block)
        self.assertNotIn("admins_cached", block)
        self.assertNotIn("is_admin", block)

    def test_report_is_in_auto_update_file_list(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('"VERSION_REPORT.html"', source)
        report = (ROOT / "VERSION_REPORT.html").read_text(encoding="utf-8")
        self.assertIn("كل 120 ثانية", report)
        self.assertIn("OWNER_ID", report)


if __name__ == "__main__":
    unittest.main()
