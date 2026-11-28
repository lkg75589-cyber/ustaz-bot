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

    def test_chat_list_errors_are_visible_and_retryable(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("S.chatListError", html)
        self.assertIn("data-act=\"retryChats\"", html)
        self.assertIn("retryChats: () => refreshChats()", html)

    def test_self_update_uses_this_repo_when_setting_is_blank(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        self.assertIn('(_env("GITHUB_REPO") or "lkg75589-cyber/ustaz-bot")', backend)


if __name__ == "__main__":
    unittest.main()
