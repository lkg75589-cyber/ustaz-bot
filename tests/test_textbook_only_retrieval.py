import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"search_textbook_chunks", "textbook_miss_answer", "textbook_search_error_answer", "textbook_cache_is_safe"}
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    namespace = {
        "search_chunks": lambda *args, **kwargs: {"args": args, "kwargs": kwargs},
        "route_args": lambda qtype: {"exclude_ct": ("front", "exercise")} if qtype == "definition" else {},
        "subj_name": lambda subject: {"biology": "الأحياء", "math": "الرياضيات"}.get(subject, "عام"),
        "CURRICULUM_PROFILE": "iq-sixth-scientific-2026-2027-textbook-v1",
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class TextbookOnlyRetrievalTests(unittest.TestCase):
    def test_answer_search_requests_book_kind_only(self):
        helpers = load_helpers()
        result = helpers["search_textbook_chunks"]("اشرح الوراثة", "biology", 5, "definition")
        self.assertEqual(result["args"], ("اشرح الوراثة", "biology", 5))
        self.assertEqual(result["kwargs"]["kinds"], ("book",))
        self.assertEqual(result["kwargs"]["exclude_ct"], ("front", "exercise"))

    def test_answer_search_never_uses_default_mixed_sources(self):
        helpers = load_helpers()
        result = helpers["search_textbook_chunks"]("احسب المسألة", "math")
        self.assertEqual(result["kwargs"], {"kinds": ("book",)})

    def test_missing_textbook_passage_does_not_guess(self):
        helpers = load_helpers()
        message = helpers["textbook_miss_answer"]("biology")
        self.assertIn("الكتاب المدرسي", message)
        self.assertIn("ما راح أخمّن", message)
        self.assertIn("صورة صفحة السؤال", message)

    def test_search_failure_is_not_reported_as_missing_textbook_content(self):
        helpers = load_helpers()
        message = helpers["textbook_search_error_answer"]()
        self.assertIn("خلل مؤقت", message)
        self.assertIn("ما راح أخمّن", message)

    def test_similar_cache_requires_current_profile_and_book_sources(self):
        helpers = load_helpers()
        current_book = {"kind": "book", "profile": "iq-sixth-scientific-2026-2027-textbook-v1"}
        legacy_book = {"kind": "book"}
        worksheet = {"kind": "mulzama", "profile": "iq-sixth-scientific-2026-2027-textbook-v1"}
        self.assertTrue(helpers["textbook_cache_is_safe"]([current_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([legacy_book]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([worksheet]))
        self.assertFalse(helpers["textbook_cache_is_safe"]([]))

    def test_curriculum_profile_invalidates_legacy_answer_cache(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('CURRICULUM_PROFILE = "iq-sixth-scientific-2026-2027-textbook-v1"', source)
        self.assertIn("CURRICULUM_PROFILE +", source)
        self.assertIn("textbook-miss", source)
        self.assertIn("textbook-search-error", source)


if __name__ == "__main__":
    unittest.main()
