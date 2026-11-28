import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ChatControlsWiringTests(unittest.TestCase):
    def test_edit_and_regenerate_endpoints_are_post_routes(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        routes = backend.split("ROUTES_POST =", 1)[1].split("\n", 1)[0]
        self.assertIn('"/api/chat_edit": api_chat_edit', routes)
        self.assertIn('"/api/chat_regenerate": api_chat_regenerate', routes)

    def test_history_exposes_message_ids_for_controls(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        start = backend.index("def api_chat_history(")
        end = backend.index("\ndef api_chat_delete(", start)
        self.assertIn("SELECT id,role,content,created_at", backend[start:end])
        self.assertIn("ORDER BY id DESC LIMIT 120", backend[start:end])

    def test_frontend_wires_edit_copy_and_regenerate_actions(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for action in ("editChatMessage", "copyChatMessage", "regenerateChatAnswer"):
            self.assertIn(f'data-act="{action}"', html)
            self.assertIn(f"{action}:", html)
        self.assertIn("api('/api/chat_edit'", html)
        self.assertIn("api('/api/chat_regenerate'", html)
        self.assertIn("api('/api/chat_history'", html)


if __name__ == "__main__":
    unittest.main()
