"""Tests for adaptive provider ordering based on observed runtime outcomes."""
import ast
import threading
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot.py"


def load_function(name, namespace):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace[name]


class ProviderHealthTests(unittest.TestCase):
    def test_healthy_provider_moves_ahead_of_unreliable_provider(self):
        rank = load_function("_rank_answer_order", {})
        baseline = ["groq", "mistral", "gemini", "openrouter", "qwen", "cerebras"]
        health = {
            "groq": {"ok": 2, "fail": 8, "avg_latency": 3.0},
            "mistral": {"ok": 9, "fail": 1, "avg_latency": 2.0},
            "gemini": {"ok": 2, "fail": 1, "avg_latency": 20.0},
            "openrouter": {"ok": 0, "fail": 5, "avg_latency": 10.0},
        }
        key_counts = {
            "groq": 1, "mistral": 2, "gemini": 3,
            "openrouter": 1, "qwen": 0, "cerebras": 0,
        }

        result = rank(baseline, health, key_counts)

        self.assertEqual(result[0], "mistral")
        self.assertEqual(result[-2:], ["qwen", "cerebras"])
        self.assertLess(result.index("mistral"), result.index("groq"))

    def test_fewer_than_three_samples_preserve_configured_order(self):
        rank = load_function("_rank_answer_order", {})
        baseline = ["groq", "mistral", "gemini", "openrouter", "qwen", "cerebras"]
        health = {"mistral": {"ok": 2, "fail": 0, "avg_latency": 0.2}}
        key_counts = {name: 1 for name in baseline}
        key_counts["qwen"] = 0
        key_counts["cerebras"] = 0

        result = rank(baseline, health, key_counts)

        self.assertEqual(result, baseline)

    def test_disabled_auto_order_keeps_manual_order_unchanged(self):
        rank = load_function("_rank_answer_order", {})
        baseline = ["cerebras", "qwen", "mistral", "groq"]
        result = rank(
            baseline,
            {"groq": {"ok": 20, "fail": 0, "avg_latency": 1.0}},
            {"groq": 2, "mistral": 1, "qwen": 0, "cerebras": 0},
            enabled=False,
        )
        self.assertEqual(result, baseline)

    def test_provider_health_records_success_failure_and_rolling_latency(self):
        namespace = {
            "_PROVIDER_HEALTH": {
                "groq": {"ok": 0, "fail": 0, "avg_latency": 0.0}
            },
            "_PROVIDER_HEALTH_LOCK": threading.Lock(),
        }
        record = load_function("_provider_health_record", namespace)

        record("groq", True, 2.0)
        record("groq", False, 5.0)

        self.assertEqual(namespace["_PROVIDER_HEALTH"]["groq"]["ok"], 1)
        self.assertEqual(namespace["_PROVIDER_HEALTH"]["groq"]["fail"], 1)
        self.assertAlmostEqual(namespace["_PROVIDER_HEALTH"]["groq"]["avg_latency"], 2.6)


if __name__ == "__main__":
    unittest.main()
