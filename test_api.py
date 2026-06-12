import pytest
from fastapi.testclient import TestClient
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import app
from database import init_db

init_db()
client = TestClient(app)


class TestAPI:
    def test_health(self):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["ok"]

    def test_games_list(self):
        r = client.get("/api/games/list")
        assert r.status_code == 200
        games = r.json()["games"]
        names = [g["id"] for g in games]
        assert "crash" in names
        assert "landing" in names
        assert "sicbo" in names

    def test_guest_auth(self):
        r = client.post("/api/auth/guest", json={"userId": "pytest_user"})
        assert r.status_code == 200
        data = r.json()
        assert "token" in data
        assert data["user"]["balance"] == 1000

    def test_deposit(self):
        r = client.post("/api/auth/guest", json={"userId": "dep_test"})
        token = r.json()["token"]
        r2 = client.post("/api/deposit", json={"amount": 5000}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        assert r2.json()["balance"] == 6000

    def test_roulette_play(self):
        r = client.post("/api/auth/guest", json={"userId": "roul_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/roulette/play", json={"stake": 100, "choice": "red"}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        data = r2.json()
        assert "result" in data
        assert "balance" in data

    def test_landing_play(self):
        r = client.post("/api/auth/guest", json={"userId": "land_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/landing/play", json={"stake": 100, "choice": "0.5"}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200

    def test_sicbo_play(self):
        r = client.post("/api/auth/guest", json={"userId": "sicbo_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/sicbo/play", json={"stake": 50, "choice": "big"}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        assert len(r2.json()["result"]["dices"]) == 3

    def test_slots_play(self):
        r = client.post("/api/auth/guest", json={"userId": "slot_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/slots/play", json={"stake": 50, "choice": ""}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        assert len(r2.json()["result"]["reels"]) == 5

    def test_mines_flow(self):
        r = client.post("/api/auth/guest", json={"userId": "mine_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/mines/start", json={"stake": 100, "mines": 3}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        r3 = client.post("/api/game/mines/reveal", json={"cell": 0}, headers={"Authorization": f"Bearer {token}"})
        assert r3.status_code == 200

    def test_blackjack_flow(self):
        r = client.post("/api/auth/guest", json={"userId": "bj_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/blackjack/start", json={"stake": 100}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200

    def test_user_state(self):
        r = client.post("/api/auth/guest", json={"userId": "state_test"})
        token = r.json()["token"]
        r2 = client.get("/api/user", headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        assert "user" in r2.json()

    def test_leaderboard(self):
        r = client.get("/api/leaderboard")
        assert r.status_code == 200

    def test_seed_rotate(self):
        r = client.post("/api/auth/guest", json={"userId": "seed_test"})
        token = r.json()["token"]
        r2 = client.post("/api/seed/rotate", json={}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        assert "server_seed_hash" in r2.json()

    def test_unauthorized(self):
        r = client.get("/api/user")
        assert r.status_code == 401

    def test_blackjack_double(self):
        r = client.post("/api/auth/guest", json={"userId": "bj_double_test"})
        token = r.json()["token"]
        r2 = client.post("/api/game/blackjack/start", json={"stake": 100}, headers={"Authorization": f"Bearer {token}"})
        assert r2.status_code == 200
        state = r2.json()["result"]["status"]
        if state == "playing":
            r3 = client.post("/api/game/blackjack/double", json={}, headers={"Authorization": f"Bearer {token}"})
            assert r3.status_code == 200
