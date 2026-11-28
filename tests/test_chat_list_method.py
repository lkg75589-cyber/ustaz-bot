import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ChatListMethodTests(unittest.TestCase):
    def test_chat_list_requests_use_post_body(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("api('/api/chats', {})", html)
        self.assertIn("api('/api/chats', { q:", html)
        self.assertNotIn("api('/api/chats')", html)

    def test_chat_list_endpoint_is_registered_as_post(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        self.assertIn('"/api/chats": api_chat_list', backend)
        routes = backend.split("ROUTES_POST =", 1)[1].split("\n", 1)[0]
        self.assertIn('"/api/chats": api_chat_list', routes)


if __name__ == "__main__":
    unittest.main()
