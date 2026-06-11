import hashlib
import hmac
import json
import time
import unittest
from urllib.parse import urlencode

from auth import verify_telegram_init
from config import settings


def signed_init_data(bot_token: str, auth_date: int) -> str:
    params = {
        "auth_date": str(auth_date),
        "query_id": "test-query",
        "user": json.dumps({"id": 123, "first_name": "Test"}, separators=(",", ":")),
    }
    data_check = "\n".join(f"{key}={value}" for key, value in sorted(params.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    params["hash"] = hmac.new(
        secret, data_check.encode(), hashlib.sha256
    ).hexdigest()
    return urlencode(params)


class TelegramAuthTest(unittest.TestCase):
    def setUp(self):
        self.old_bot_token = settings.bot_token
        settings.bot_token = "123456:test-token"

    def tearDown(self):
        settings.bot_token = self.old_bot_token

    def test_accepts_recent_signed_data(self):
        data = signed_init_data(settings.bot_token, int(time.time()))
        self.assertEqual(verify_telegram_init(data)["id"], 123)

    def test_rejects_expired_signed_data(self):
        data = signed_init_data(settings.bot_token, int(time.time()) - 3600)
        self.assertIsNone(verify_telegram_init(data))

    def test_rejects_modified_data(self):
        data = signed_init_data(settings.bot_token, int(time.time()))
        self.assertIsNone(verify_telegram_init(data.replace("Test", "Attacker")))


if __name__ == "__main__":
    unittest.main()
