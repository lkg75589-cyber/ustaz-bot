import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "dashboard" / "index.html"


class DashboardSafeRenderingTests(unittest.TestCase):
    def test_dashboard_does_not_insert_metric_data_as_html(self):
        source = DASHBOARD.read_text(encoding="utf-8")
        match = re.search(r"<script>([\\s\\S]*?)</script>", source)
        self.assertIsNotNone(match, "dashboard script was not found")
        script = match.group(1)

        self.assertNotRegex(script, r"\\.innerHTML\\s*=")
        self.assertIn("document.createElement", script)
        self.assertIn(".textContent", script)

    def test_dashboard_renders_only_known_stage_labels(self):
        source = DASHBOARD.read_text(encoding="utf-8")
        self.assertIn(
            "Object.prototype.hasOwnProperty.call(labels, key)",
            source,
        )
        self.assertIn("Object.freeze({", source)


if __name__ == "__main__":
    unittest.main()
