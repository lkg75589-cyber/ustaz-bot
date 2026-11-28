import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_normalizer():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "_normalize_chat_title"
    )
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {}
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["_normalize_chat_title"]


class ChatTitleNormalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.normalize = staticmethod(load_normalizer())

    def test_collapses_whitespace_and_trims(self):
        self.assertEqual(self.normalize("  فيزياء   -   الفصل الأول  "), "فيزياء - الفصل الأول")

    def test_rejects_empty_titles(self):
        self.assertIsNone(self.normalize("   "))

    def test_accepts_exact_52_character_limit(self):
        self.assertEqual(self.normalize("س" * 52), "س" * 52)

    def test_rejects_titles_longer_than_52_characters(self):
        self.assertIsNone(self.normalize("س" * 53))

    def test_rejects_non_string_values(self):
        self.assertIsNone(self.normalize({"title": "x"}))


if __name__ == "__main__":
    unittest.main()
