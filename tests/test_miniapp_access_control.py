import ast
import hashlib
import unittest
from pathlib import Path
from types import SimpleNamespace


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


def load_dispatch():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    handler = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "Handler"
    )
    method = next(
        node for node in handler.body
        if isinstance(node, ast.FunctionDef) and node.name == "_dispatch"
    )
    namespace = {
        "db_is_banned": lambda _uid: False,
        "maint_on": lambda: False,
        "is_admin": lambda _uid: False,
        "fsub_missing": lambda _uid: [],
        "_API_HITS": {},
        "hit_limited": lambda *_args, **_kwargs: False,
        "log": SimpleNamespace(exception=lambda *_args, **_kwargs: None),
        "re": __import__("re"),
        "maint_msg": lambda: "",
        "err": lambda message, code=400: {"error": message, "_code": code},
    }
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_dispatch"], namespace


def load_session_make(cache):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    method = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "session_make"
    )

    class FakeDB:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, _sql, _params=()):
            return None

    namespace = {
        "secrets": SimpleNamespace(token_urlsafe=lambda _n: "fresh-session-token"),
        "hashlib": hashlib,
        "db": FakeDB,
        "now_iso": lambda: "2026-12-01T00:00:00",
        "_SESS_CACHE": cache,
    }
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["session_make"]


class MiniAppAccessControlTests(unittest.TestCase):
    def test_banned_user_is_rejected_before_any_api_handler_runs(self):
        dispatch, namespace = load_dispatch()
        namespace["db_is_banned"] = lambda uid: uid == 123
        calls = []

        class FakeHandler:
            path = "/api/chat"

            def _json(self, code, payload):
                self.response = (code, payload)

        handler = FakeHandler()
        dispatch(handler, lambda *_args: calls.append("called") or {"ok": True},
                 {"id": 123}, {})

        self.assertEqual(handler.response[0], 403)
        self.assertIn("تم تقييد", handler.response[1]["error"])
        self.assertEqual(calls, [])

    def test_active_user_reaches_api_handler(self):
        dispatch, _namespace = load_dispatch()

        class FakeHandler:
            path = "/api/chat"

            def _json(self, code, payload):
                self.response = (code, payload)

        handler = FakeHandler()
        dispatch(handler, lambda *_args: {"ok": True}, {"id": 456}, {})
        self.assertEqual(handler.response, (200, {"ok": True}))

    def test_new_login_invalidates_cached_sessions_that_may_have_been_evicted(self):
        cache = {
            "old-session-hash": ({"id": 999}, 123.0),
        }
        make_session = load_session_make(cache)
        self.assertEqual(make_session(123), "fresh-session-token")
        self.assertEqual(cache, {})


if __name__ == "__main__":
    unittest.main()
