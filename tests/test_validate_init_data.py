"""Focused tests for the Telegram initData validator without starting the bot."""
import ast
import hashlib
import hmac
import json
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qsl, urlencode
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bot (11).py"
BOT_TOKEN = "unit-test-token"
MAX_AGE = 24 * 60 * 60
FUTURE_SKEW = 60


def load_validator():
    """Compile only the validator function; importing the bot starts polling."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "validate_init_data"
    )
    module = ast.Module(body=[function], type_ignores=[])
    namespace = {
        "BOT_TOKEN": BOT_TOKEN,
        "INITDATA_MAX_AGE": MAX_AGE,
        "INITDATA_FUTURE_SKEW": FUTURE_SKEW,
        "parse_qsl": parse_qsl,
        "hmac": hmac,
        "hashlib": hashlib,
        "time": time,
        "json": json,
    }
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["validate_init_data"]


def signed_init_data(auth_date, user=None):
    fields = {
        "auth_date": str(auth_date),
        "user": json.dumps(user if user is not None else {"id": 12345}, separators=(",", ":")),
    }
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": signature})


class ValidateInitDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validate = staticmethod(load_validator())

    def test_accepts_valid_current_signature(self):
        now = 1_800_000_000
        with patch("time.time", return_value=now):
            self.assertEqual(self.validate(signed_init_data(now)), {"id": 12345})

    def test_rejects_expired_signature(self):
        now = 1_800_000_000
        with patch("time.time", return_value=now):
            old = signed_init_data(now - MAX_AGE - 1)
            self.assertIsNone(self.validate(old))

    def test_rejects_timestamp_more_than_allowed_skew_in_future(self):
        now = 1_800_000_000
        with patch("time.time", return_value=now):
            future = signed_init_data(now + FUTURE_SKEW + 1)
            self.assertIsNone(self.validate(future))

    def test_accepts_timestamp_within_clock_skew(self):
        now = 1_800_000_000
        with patch("time.time", return_value=now):
            slightly_future = signed_init_data(now + FUTURE_SKEW)
            self.assertEqual(self.validate(slightly_future), {"id": 12345})

    def test_rejects_invalid_signature(self):
        now = 1_800_000_000
        data = signed_init_data(now).replace("12345", "54321")
        with patch("time.time", return_value=now):
            self.assertIsNone(self.validate(data))

    def test_rejects_user_without_id(self):
        now = 1_800_000_000
        with patch("time.time", return_value=now):
            self.assertIsNone(self.validate(signed_init_data(now, {"first_name": "Student"})))

    def test_rejects_invalid_user_json(self):
        now = 1_800_000_000
        fields = {"auth_date": str(now), "user": "{invalid"}
        check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        signature = hmac.new(secret_key, check.encode(), hashlib.sha256).hexdigest()
        with patch("time.time", return_value=now):
            self.assertIsNone(self.validate(urlencode({**fields, "hash": signature})))

    def test_rejects_oversized_input(self):
        self.assertIsNone(self.validate("x" * 4097))


if __name__ == "__main__":
    unittest.main()
