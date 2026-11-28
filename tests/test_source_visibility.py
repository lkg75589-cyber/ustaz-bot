import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_source_display_rule():
    """Load the pure source-visibility rule without importing the bot."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "source_display_enabled"
    )
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {}
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["source_display_enabled"]


class SourceVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enabled = staticmethod(load_source_display_rule())

    def test_unset_setting_shows_references_by_default(self):
        self.assertTrue(self.enabled("__unset__"))

    def test_explicit_on_setting_shows_references(self):
        self.assertTrue(self.enabled("1"))

    def test_legacy_empty_off_setting_stays_off(self):
        self.assertFalse(self.enabled(""))

    def test_explicit_off_setting_stays_off(self):
        self.assertFalse(self.enabled("0"))

    def test_unavailable_setting_fails_closed(self):
        self.assertFalse(self.enabled(None))


if __name__ == "__main__":
    unittest.main()
