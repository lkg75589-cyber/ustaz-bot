import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_audit():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef)
        and item.name == "_existing_book_index_issues"
    )
    namespace = {"page_corrupt": lambda _raw: False}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_existing_book_index_issues"]


class MissingBookPageAuditTests(unittest.TestCase):
    def setUp(self):
        self.audit = load_audit()

    def run_audit(self, indexed_pages, expected_pages):
        rows = [{"page": page, "raw": "test book text"} for page in indexed_pages]
        class Connection:
            def execute(self, _sql, _params):
                return self
            def fetchall(self):
                return rows
        return self.audit(1, expected_pages, Connection())

    def test_one_unaccounted_page_is_suspect(self):
        result = self.run_audit(range(1, 10), 10)
        self.assertEqual(result["missing_pages"], [10])
        self.assertEqual(result["suspect_pages"], [10])

    def test_two_unaccounted_pages_are_both_suspect(self):
        result = self.run_audit(range(1, 9), 10)
        self.assertEqual(result["missing_pages"], [9, 10])
        self.assertEqual(result["suspect_pages"], [9, 10])

    def test_complete_page_coverage_has_no_missing_page_warning(self):
        result = self.run_audit(range(1, 11), 10)
        self.assertEqual(result["missing_pages"], [])
        self.assertEqual(result["suspect_pages"], [])

    def test_multiple_missing_pages_are_all_reported(self):
        result = self.run_audit([1, 3, 5, 7, 9], 10)
        self.assertEqual(result["missing_pages"], [2, 4, 6, 8, 10])
        self.assertEqual(result["suspect_pages"], [2, 4, 6, 8, 10])


if __name__ == "__main__":
    unittest.main()
