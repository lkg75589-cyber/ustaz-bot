import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"


def load_pin_normalizer():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "_normalize_chat_pin"
    )
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {}
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["_normalize_chat_pin"]


class ChatPinValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.normalize = staticmethod(load_pin_normalizer())

    def test_accepts_true_and_false(self):
        self.assertIs(self.normalize(True), True)
        self.assertIs(self.normalize(False), False)

    def test_rejects_string_and_integer_values(self):
        self.assertIsNone(self.normalize("true"))
        self.assertIsNone(self.normalize(1))
        self.assertIsNone(self.normalize(0))
        self.assertIsNone(self.normalize(None))


if __name__ == "__main__":
    unittest.main()
