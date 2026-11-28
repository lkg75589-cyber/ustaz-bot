import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_chat_search_helper():
    source = (ROOT / "bot (11).py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_chat_search_pattern")
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {}
    exec(compile(module, "bot (11).py", "exec"), namespace)
    return namespace["_chat_search_pattern"]


class ChatMessageSearchTests(unittest.TestCase):
    def test_query_is_trimmed_and_whitespace_collapsed(self):
        helper = load_chat_search_helper()
        self.assertEqual(helper("  قانون   نيوتن  "), ("قانون نيوتن", "%قانون نيوتن%"))

    def test_sql_wildcards_are_escaped_as_literal_text(self):
        helper = load_chat_search_helper()
        self.assertEqual(helper("50%_\\x"), ("50%_\\x", "%50\\%\\_\\\\x%"))

    def test_empty_and_long_queries_are_bounded(self):
        helper = load_chat_search_helper()
        self.assertEqual(helper("   "), ("", ""))
        query, pattern = helper("ا" * 200)
        self.assertEqual(len(query), 120)
        self.assertEqual(len(pattern), 122)

    def test_search_is_owner_scoped_and_includes_message_content(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        self.assertIn("content LIKE ? ESCAPE", backend)
        self.assertIn("t.user_id=messages.user_id", backend)
        self.assertIn("t.chat_id=messages.chat_id", backend)

    def test_frontend_sends_search_term_and_ignores_stale_results(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("api('/api/chats', { q:", html)
        self.assertIn("seq !== chatSearchSeq", html)
        self.assertIn("scheduleChatSearch()", html)


if __name__ == "__main__":
    unittest.main()
