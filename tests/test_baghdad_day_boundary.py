import ast
import unittest
from datetime import datetime as RealDateTime, timedelta
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_baghdad_clock(utc_value):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    names = {"baghdad_now", "today_key"}
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]

    class FrozenDateTime:
        @staticmethod
        def utcnow():
            return utc_value

    namespace = {
        "datetime": FrozenDateTime,
        "timedelta": timedelta,
        "BAGHDAD": timedelta(hours=3),
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["baghdad_now"], namespace["today_key"]


class BaghdadDailyBoundaryTests(unittest.TestCase):
    def test_day_remains_the_same_before_baghdad_midnight(self):
        now, today = load_baghdad_clock(RealDateTime(2026, 12, 1, 20, 59, 59))
        self.assertEqual(today(), "2026-12-01")
        self.assertEqual(now().hour, 23)

    def test_day_changes_at_baghdad_midnight_not_server_midnight(self):
        now, today = load_baghdad_clock(RealDateTime(2026, 12, 1, 21, 0, 0))
        self.assertEqual(today(), "2026-12-02")
        self.assertEqual(now().hour, 0)

    def test_week_boundary_helpers_use_the_shared_baghdad_clock(self):
        now, today = load_baghdad_clock(RealDateTime(2026, 12, 1, 21, 0, 0))
        self.assertEqual((now() - timedelta(days=6)).strftime("%Y-%m-%d"), "2026-11-26")
        self.assertEqual(today(), "2026-12-02")


if __name__ == "__main__":
    unittest.main()
