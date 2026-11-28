"""Tests for YouTube channel recommendations and safe Arabic teacher discovery."""
import ast
import html
import re
import time
from pathlib import Path
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot (11).py"


def load_teacher_suggest(api_key="test-key", response=None):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "yt_teacher_suggest"
    )
    request = Mock()
    response_data = response or {
        "items": [
            {
                "id": {"channelId": "UC" + "A" * 22},
                "snippet": {
                    "title": "مدرس الرياضيات",
                    "description": "شرح منهج السادس الإعدادي",
                    "thumbnails": {"high": {"url": "https://img.example/teacher.jpg"}},
                },
            },
            {
                "id": {"channelId": "not-a-channel"},
                "snippet": {"title": "نتيجة غير صالحة"},
            },
        ]
    }
    http_response = Mock()
    http_response.json.return_value = response_data
    request.get.return_value = http_response
    namespace = {
        "YT_KEY": api_key,
        "YT_TEACHER_TTL": 21600,
        "_YT_TEACHER_SUG": {},
        "_CID": re.compile(r"^UC[\w-]{22}$"),
        "ar_norm": lambda value: str(value).lower(),
        "subj_name": lambda subject: {"math": "الرياضيات"}.get(subject, "السادس"),
        "time": time,
        "requests": request,
        "html": html,
        "log": Mock(),
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["yt_teacher_suggest"], namespace, request


class YouTubeTeacherSuggestionTests(unittest.TestCase):
    def test_requires_api_key_and_makes_no_request_without_one(self):
        suggest, _, request = load_teacher_suggest(api_key="")
        self.assertEqual(suggest([], "رياضيات", "math"), [])
        request.get.assert_not_called()

    def test_searches_channel_results_for_iraqi_arabic_teachers(self):
        suggest, _, request = load_teacher_suggest()
        results = suggest([], "رياضيات", "math")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "مدرس الرياضيات")
        self.assertEqual(results[0]["source"], "youtube")
        params = request.get.call_args.kwargs["params"]
        self.assertEqual(params["type"], "channel")
        self.assertEqual(params["regionCode"], "IQ")
        self.assertEqual(params["relevanceLanguage"], "ar")
        self.assertIn("رياضيات", params["q"])
        self.assertIn("الرياضيات", params["q"])

    def test_deduplicates_channels_already_in_the_curated_teacher_list(self):
        cid = "UC" + "A" * 22
        suggest, _, _ = load_teacher_suggest()
        results = suggest([{"channel_id": cid}], "", "")
        self.assertEqual(results, [])

    def test_caches_results_for_repeated_queries(self):
        suggest, _, request = load_teacher_suggest()
        first = suggest([], "رياضيات", "math")
        second = suggest([], "رياضيات", "math")
        self.assertEqual(first, second)
        request.get.assert_called_once()

    def test_returns_empty_list_when_youtube_api_fails(self):
        suggest, namespace, request = load_teacher_suggest()
        request.get.side_effect = RuntimeError("network unavailable")
        self.assertEqual(suggest([], "رياضيات", "math"), [])
        namespace["log"].warning.assert_called_once()


if __name__ == "__main__":
    unittest.main()
