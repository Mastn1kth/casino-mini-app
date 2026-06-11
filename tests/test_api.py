import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)

from fastapi.testclient import TestClient

import database
from app import app
from config import settings


class ImmediateBlackjack:
    def start(self, user_id: str, stake: int) -> dict:
        return {
            "status": "win",
            "text": "Blackjack",
            "payout": 250,
            "profit": 150,
            "player_hand": "A♠ K♠",
            "dealer_hand": "9♠ 7♠",
            "player_value": 21,
            "dealer_value": 16,
        }


class PlayingBlackjack:
    def start(self, user_id: str, stake: int) -> dict:
        return {
            "status": "playing",
            "player_hand": "10♠ 8♠",
            "dealer_hand": "9♠ 🂠",
            "player_value": 18,
            "dealer_value": 9,
            "stake": stake,
        }

    def stand(self, user_id: str) -> dict:
        return {
            "status": "win",
            "text": "18 vs 17. Выигрыш",
            "payout": 200,
            "profit": 100,
            "player_hand": "10♠ 8♠",
            "dealer_hand": "9♠ 8♥",
            "player_value": 18,
            "dealer_value": 17,
        }


class ApiRegressionTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.old_db_path = settings.db_path
        self.old_data_dir = settings.data_dir
        self.old_demo_mode = settings.demo_mode
        settings.data_dir = self.temp_dir.name
        settings.db_path = str(Path(self.temp_dir.name) / "api.db")
        settings.demo_mode = True
        database.close_db()
        database.init_db()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        database.close_db()
        settings.db_path = self.old_db_path
        settings.data_dir = self.old_data_dir
        settings.demo_mode = self.old_demo_mode
        self.temp_dir.cleanup()

    def auth(self) -> tuple[str, dict]:
        response = self.client.post("/api/auth/guest", json={})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        return data["token"], data["user"]

    @staticmethod
    def headers(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def test_guest_auth_ignores_client_selected_user_id(self):
        response = self.client.post(
            "/api/auth/guest",
            json={"userId": "victim-account"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.json()["user"]["user_id"], "victim-account")

    def test_active_seed_is_not_revealed(self):
        token, _ = self.auth()
        headers = self.headers(token)
        rotate = self.client.post("/api/seed/rotate", json={}, headers=headers)
        self.assertEqual(rotate.status_code, 200)

        response = self.client.get("/api/seed/verify", headers=headers)

        self.assertEqual(response.status_code, 404)

    def test_rotating_seed_reveals_only_previous_seed(self):
        token, _ = self.auth()
        headers = self.headers(token)
        first = self.client.post("/api/seed/rotate", json={}, headers=headers).json()
        second = self.client.post("/api/seed/rotate", json={}, headers=headers).json()

        response = self.client.get("/api/seed/verify", headers=headers)

        self.assertEqual(response.status_code, 200)
        revealed = response.json()
        self.assertEqual(revealed["hash"], first["server_seed_hash"])
        self.assertNotEqual(revealed["hash"], second["server_seed_hash"])

    def test_immediate_blackjack_result_reserves_stake_before_payout(self):
        token, user = self.auth()
        with patch.dict("app.all_games", {"blackjack": ImmediateBlackjack()}):
            response = self.client.post(
                "/api/game/blackjack/start",
                json={"stake": 100},
                headers=self.headers(token),
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["balance"], user["balance"] - 100 + 250)

    def test_blackjack_history_records_profit_not_total_payout(self):
        token, _ = self.auth()
        headers = self.headers(token)
        with patch.dict("app.all_games", {"blackjack": PlayingBlackjack()}):
            start = self.client.post(
                "/api/game/blackjack/start",
                json={"stake": 100},
                headers=headers,
            )
            self.assertEqual(start.status_code, 200)
            stand = self.client.post(
                "/api/game/blackjack/stand",
                json={},
                headers=headers,
            )

        self.assertEqual(stand.status_code, 200)
        events = self.client.get("/api/user", headers=headers).json()["events"]
        self.assertEqual(events[0]["amount"], 100)


if __name__ == "__main__":
    unittest.main()
