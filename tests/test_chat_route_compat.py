import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ChatListRouteCompatibilityTests(unittest.TestCase):
    def test_chat_list_is_available_through_get_and_post(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        get_routes = backend.split("ROUTES_GET =", 1)[1].split("\n", 1)[0]
        post_routes = backend.split("ROUTES_POST =", 1)[1].split("\n", 1)[0]
        self.assertIn('"/api/chats": api_chat_list', get_routes)
        self.assertIn('"/api/chats": api_chat_list', post_routes)

    def test_search_failure_is_visible_and_retryable_in_drawer(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("S.chatListError = 'تعذّر تحميل المحادثات:", html)
        self.assertIn('data-act="retryChatList"', html)
        self.assertIn("retryChatList: () => refreshChats()", html)

    def test_self_update_targets_this_public_repository_by_default(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        self.assertIn('(_env("GITHUB_REPO") or "lkg75589-cyber/ustaz-bot")', backend)


if __name__ == "__main__":
    unittest.main()
