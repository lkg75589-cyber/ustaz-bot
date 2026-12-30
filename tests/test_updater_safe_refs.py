import ast
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


class FakeResponse:
    def __init__(self, status_code=200, payload=None, content=b""):
        self.status_code = status_code
        self._payload = payload or {}
        self.content = content

    def json(self):
        return self._payload


class FakeRequests:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if not self.responses:
            raise AssertionError("Unexpected network request")
        return self.responses.pop(0)


def load_updater_helpers(requests_stub):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"_gh_hdr", "_gh_resolve_revision", "_gh_get"}
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    namespace = {
        "re": re,
        "requests": requests_stub,
        "GH_REPO": "owner/repo",
        "GH_BRANCH": "main",
        "GH_TOKEN": "",
        "GH_FILES": (
            ("bot.py", "/srv/bot.py"),
            ("tools/question_trace.py", "/srv/tools/question_trace.py"),
        ),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class UpdaterSafeRefTests(unittest.TestCase):
    def test_branch_is_resolved_to_an_immutable_commit_sha(self):
        sha = "a" * 40
        requests_stub = FakeRequests([FakeResponse(payload={"sha": sha})])
        helpers = load_updater_helpers(requests_stub)
        self.assertEqual(helpers["_gh_resolve_revision"](), sha)
        self.assertEqual(len(requests_stub.calls), 1)
        self.assertTrue(requests_stub.calls[0][0].endswith("/commits/main"))

    def test_full_commit_sha_is_used_without_network_resolution(self):
        sha = "b" * 40
        requests_stub = FakeRequests([])
        helpers = load_updater_helpers(requests_stub)
        helpers["GH_BRANCH"] = sha
        self.assertEqual(helpers["_gh_resolve_revision"](), sha)
        self.assertEqual(requests_stub.calls, [])

    def test_non_sha_revision_is_rejected_when_fetching_a_file(self):
        requests_stub = FakeRequests([])
        helpers = load_updater_helpers(requests_stub)
        with self.assertRaisesRegex(RuntimeError, "commit SHA"):
            helpers["_gh_get"]("bot.py", "main")
        self.assertEqual(requests_stub.calls, [])

    def test_path_outside_explicit_allowlist_is_rejected(self):
        requests_stub = FakeRequests([])
        helpers = load_updater_helpers(requests_stub)
        with self.assertRaisesRegex(RuntimeError, "القائمة البيضاء"):
            helpers["_gh_get"]("some-other.py", "a" * 40)
        self.assertEqual(requests_stub.calls, [])

    def test_missing_exact_path_fails_without_downloading_a_different_file(self):
        requests_stub = FakeRequests([FakeResponse(status_code=404)])
        helpers = load_updater_helpers(requests_stub)
        with self.assertRaisesRegex(RuntimeError, "HTTP 404"):
            helpers["_gh_get"]("tools/question_trace.py", "c" * 40)
        self.assertEqual(len(requests_stub.calls), 1)
        self.assertTrue(requests_stub.calls[0][0].endswith(
            "/" + ("c" * 40) + "/tools/question_trace.py"
        ))

    def test_updater_resolves_revision_once_and_passes_it_to_every_download(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("update_revision = _gh_resolve_revision()", source)
        self.assertIn("_gh_get(name, update_revision)", source)
        self.assertNotIn("def _gh_find(", source)

    def test_runtime_helper_files_are_in_the_update_allowlist(self):
        source = SOURCE.read_text(encoding="utf-8")
        for path in (
            "tools/question_trace.py",
            "tools/export_dashboard_metrics.py",
            "tools/publish_dashboard_metrics.py",
            "tools/pdf_books_to_json.py",
        ):
            with self.subTest(path=path):
                self.assertIn('"' + path + '"', source)


if __name__ == "__main__":
    unittest.main()
