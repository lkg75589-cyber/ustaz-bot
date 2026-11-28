"""Focused tests for YouTube channel discovery used by teacher suggestions."""
import ast
import html
import re
import time
import unittest
from pathlib import Path
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot (11).py"


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def load_channel_search(payload):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "yt_channel_search"
    )
    get = Mock(return_value=FakeResponse(payload))
    namespace = {
        "YT_KEY": "test-key",
        "YT_SUG_TTL": 21600,
        "_YT_SUG": {},
        "_CID": re.compile(r"^UC[\\w-]{22}$"),
        "requests": type("Requests", (), {"get": staticmethod(get)}),
        "time": time,
        "html": html,
        "log": Mock(),
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["yt_channel_search"], namespace, get


class YouTubeChannelDiscoveryTests(unittest.TestCase):
    def test_returns_valid_channels_with_safe_display_metadata(self):
        cid = "UC" + "a" * 22
        search, ns, get = load_channel_search({
            "items": [
                {"id": {"kind": "youtube#channel", "channelId": cid},
                 "snippet": {"title": "مدرس الرياضيات", "description": "شرح المنهج", "thumbnails": {"medium": {"url": "https://img.example/channel.jpg"}}}},
                {"id": {"channelId": "invalid"}, "snippet": {"title": "قناة غير صالحة"}},
            ]
        })
        result = search("مدرس رياضيات")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["cid"], cid)
        self.assertEqual(result[0]["title"], "مدرس الرياضيات")
        self.assertEqual(result[0]["thumb"], "https://img.example/channel.jpg")
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["type"], "channel")
        self.assertEqual(params["regionCode"], "IQ")
        self.assertEqual(params["key"], "test-key")

    def test_uses_cache_for_repeated_queries(self):
        cid = "UC" + "b" * 22
        search, _, get = load_channel_search({
            "items": [{"id": {"channelId": cid}, "snippet": {"title": "قناة", "thumbnails": {}}}]
        })
        self.assertEqual(search("مدرس فيزياء"), search("مدرس فيزياء"))
        get.assert_called_once()

    def test_skips_api_when_query_is_too_short_or_key_is_missing(self):
        search, ns, get = load_channel_search({"items": []})
        self.assertEqual(search("ا"), [])
        get.assert_not_called()
        ns["YT_KEY"] = ""
        self.assertEqual(search("مدرس"), [])
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
