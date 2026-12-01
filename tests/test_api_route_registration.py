import ast
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "bot.py"
FRONTEND = ROOT / "index.html"

MANUAL_ROUTES = {
    "/api/auth/start",
    "/api/auth/poll",
    "/api/auth/logout",
    "/api/public/yt_home",
    "/api/version",
    "/api/maint",
}


def registered_routes():
    tree = ast.parse(BOT.read_text(encoding="utf-8"), filename=str(BOT))
    found = set()

    def add_dict(node):
        if not isinstance(node, ast.Dict):
            return
        for key in node.keys:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                found.add(key.value)

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in {"ROUTES_GET", "ROUTES_POST"}:
                    add_dict(node.value)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value
            func = call.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "update"
                and isinstance(func.value, ast.Name)
                and func.value.id in {"ROUTES_GET", "ROUTES_POST"}
                and call.args
            ):
                add_dict(call.args[0])
    return found | MANUAL_ROUTES


def frontend_routes():
    source = FRONTEND.read_text(encoding="utf-8")
    return {
        match.group(1).split("?", 1)[0]
        for match in re.finditer(r"\bapi\(\s*['\"\x60]([^'\"\x60]+)['\"\x60]", source)
        if match.group(1).startswith("/api/")
    }


class ApiRouteRegistrationTests(unittest.TestCase):
    def test_every_literal_frontend_api_call_has_a_backend_route(self):
        missing = sorted(frontend_routes() - registered_routes())
        self.assertEqual(missing, [], f"Frontend endpoints missing from backend route tables: {missing}")

    def test_quiz_and_challenge_endpoints_are_registered(self):
        routes = registered_routes()
        expected = {
            "/api/challenge",
            "/api/quiz",
            "/api/review",
            "/api/quiz/pick",
            "/api/quiz_result",
            "/api/challenge_result",
        }
        self.assertTrue(expected.issubset(routes), f"Missing quiz endpoints: {sorted(expected - routes)}")


if __name__ == "__main__":
    unittest.main()
