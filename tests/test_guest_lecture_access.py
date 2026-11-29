"""Public lecture access must work in the PWA without an account."""
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class GuestLectureAccessTests(unittest.TestCase):
    def test_unauthenticated_start_opens_guest_lecture_library(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("if (!INIT && !SESS) return bootGuest();", html)
        self.assertIn("function bootGuest()", html)
        self.assertIn('data-act="guestPlay"', html)
        self.assertIn("function guestWatchHtml()", html)
        self.assertIn("youtube-nocookie.com/embed/", html)

    def test_guest_search_uses_only_public_lecture_endpoint(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("api('/api/public/yt_home'", html)
        self.assertIn("guestSearch:", html)
        self.assertIn("guestYoutube:", html)

    def test_public_endpoint_is_handled_before_authentication(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        handler = backend.split("    def do_POST(self):", 1)[1].split("\ndef web_supervisor", 1)[0]
        public_at = handler.index('if path == "/api/public/yt_home":')
        auth_at = handler.index("user = self._auth()")
        self.assertLess(public_at, auth_at)
        self.assertIn('hit_limited(_IP_HITS, ("public-yt", self._ip()), 12, 60)', handler)
        self.assertIn('hit_limited(_API_HITS, ("public-yt-global",), 60, 60)', handler)

    def test_public_handler_forces_general_discovery_without_user_identity(self):
        backend = (ROOT / "bot (11).py").read_text(encoding="utf-8")
        self.assertIn('def api_public_yt_home(body):', backend)
        self.assertIn('public_body["mode"] = "all"', backend)
        self.assertIn('return api_yt_home(0, {"first_name": "زائر"}, public_body)', backend)


if __name__ == "__main__":
    unittest.main()
