import ast
import hashlib
import hmac
import json
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qsl, urlencode


SOURCE = Path(__file__).resolve().parents[1] / "bot (11).py"
BOT_TOKEN = "unit-test-token"
INITDATA_MAX_AGE = 24 * 60 * 60
INITDATA_FUTURE_SKEW = 60


def load_validator():
    """Load only the pure Telegram init-data validator without starting the bot."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "validate_init_data"
    )
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {
        "BOT_TOKEN": BOT_TOKEN,
        "INITDATA_MAX_AGE": INITDATA_MAX_AGE,
        "INITDATA_FUTURE_SKEW": INITDATA_FUTURE_SKEW,
        "parse_qsl": parse_qsl,
        "hmac": hmac,
        "hashlib": hashlib,
        "json": json,
        "time": time,
    }
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["validate_init_data"]


def signed_init_data(auth_date, user=None):
    values = {
        "auth_date": str(auth_date),
        "query_id": "AAEAAExample",
        "user": json.dumps(user or {"id": 123456, "first_name": "Test"}, separators=(",", ":")),
    }
    check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(values)


class TelegramInitDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validate = staticmethod(load_validator())

    def test_accepts_valid_signed_user(self):
        now = int(time.time())
        data = signed_init_data(now, {"id": 123456, "first_name": "Ali"})
        self.assertEqual(self.validate(data)["id"], 123456)

    def test_rejects_tampered_user(self):
        now = int(time.time())
        data = signed_init_data(now).replace("%22id%22%3A123456", "%22id%22%3A999999")
        self.assertIsNone(self.validate(data))

    def test_rejects_expired_auth_date(self):
        old = int(time.time()) - INITDATA_MAX_AGE - 1
        self.assertIsNone(self.validate(signed_init_data(old)))

    def test_rejects_timestamp_too_far_in_future(self):
        future = int(time.time()) + INITDATA_FUTURE_SKEW + 1
        self.assertIsNone(self.validate(signed_init_data(future)))

    def test_rejects_missing_or_empty_data(self):
        self.assertIsNone(self.validate(""))
        self.assertIsNone(self.validate("auth_date=123"))

    def test_rejects_data_without_user_id(self):
        now = int(time.time())
        self.assertIsNone(self.validate(signed_init_data(now, {"first_name": "No ID"})))


if __name__ == "__main__":
    unittest.main()
