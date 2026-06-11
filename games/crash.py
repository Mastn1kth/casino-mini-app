import asyncio
import math
import random
import time
from typing import Any

from games.provably import ProvablyFair


class CrashGame:
    def __init__(self):
        self.round_id = 0
        self.state: str = "waiting"
        self.multiplier: float = 1.00
        self.crash_at: float = 2.0
        self.players: dict[str, dict] = {}
        self.round_start: float = 0
        self.countdown: int = 5
        self.history: list[float] = [1.21, 1.03, 1.46, 3.17, 1.26, 1.74, 1.09, 2.99, 3.93, 1.00]
        self._timer_task: asyncio.Task | None = None
        self._listeners: list[Any] = []

    def add_listener(self, cb):
        self._listeners.append(cb)

    async def _broadcast(self, data: dict):
        for cb in self._listeners:
            try:
                await cb(data)
            except Exception:
                pass

    def place_bet(self, user_id: str, stake: int, auto_cashout: float | None = None) -> bool:
        if self.state != "waiting":
            return False
        if not isinstance(stake, int) or isinstance(stake, bool) or stake <= 0:
            return False
        if auto_cashout is not None and auto_cashout < 1.01:
            return False
        if user_id in self.players:
            return False
        self.players[user_id] = {
            "stake": stake,
            "auto_cashout": auto_cashout or 9999,
            "cashout_at": 0,
            "cashed_out": False,
            "paid": False,
        }
        return True

    def cash_out(self, user_id: str) -> dict | None:
        player = self.players.get(user_id)
        if not player or player["cashed_out"] or player["paid"]:
            return None
        if self.state != "flying":
            return None
        player["cashed_out"] = True
        player["cashout_at"] = self.multiplier
        player["paid"] = True
        payout = int(player["stake"] * self.multiplier)
        return {
            "stake": player["stake"],
            "multiplier": self.multiplier,
            "payout": payout,
            "profit": payout - player["stake"],
        }

    def play(self, stake: int, choice: str = "", seed_data: dict | None = None) -> dict:
        return {"error": "Crash game uses WebSocket, not REST API", "payout": 0, "text": "", "win": False, "multiplier": 1}

    def gen_crash_point(self) -> float:
        r = random.random()
        if r < 0.06:
            return 1.00
        return max(1.01, round(min(0.97 / (1 - r), 80), 2))

    async def run_loop(self):
        while True:
            self.round_id += 1
            self.state = "waiting"
            self.crash_at = self.gen_crash_point()
            self.multiplier = 1.00
            self.countdown = 5
            self.players.clear()

            await self._broadcast({
                "type": "crash_state",
                "state": "waiting",
                "countdown": self.countdown,
                "round_id": self.round_id,
            })

            for i in range(5, 0, -1):
                self.countdown = i
                await self._broadcast({
                    "type": "crash_countdown",
                    "countdown": i,
                    "round_id": self.round_id,
                })
                await asyncio.sleep(1)

            self.state = "flying"
            self.round_start = time.time()
            await self._broadcast({
                "type": "crash_state",
                "state": "flying",
                "round_id": self.round_id,
            })

            while True:
                elapsed = time.time() - self.round_start
                self.multiplier = round(math.exp(elapsed * 0.14), 2)

                for uid, p in list(self.players.items()):
                    if not p["cashed_out"] and self.multiplier >= p["auto_cashout"]:
                        p["cashed_out"] = True
                        p["cashout_at"] = self.multiplier

                await self._broadcast({
                    "type": "crash_tick",
                    "multiplier": self.multiplier,
                    "players": len(self.players),
                    "cashed": sum(1 for p in self.players.values() if p["cashed_out"]),
                })

                if self.multiplier >= self.crash_at:
                    break

                await asyncio.sleep(0.05)

            self.state = "crashed"
            self.history.insert(0, self.crash_at)
            self.history = self.history[:14]

            results = {}
            for uid, p in list(self.players.items()):
                if p["cashed_out"]:
                    mult = p["cashout_at"]
                    payout = int(p["stake"] * mult)
                    results[uid] = {
                        "result": "cashout",
                        "multiplier": mult,
                        "payout": payout,
                        "profit": payout - p["stake"],
                        "needs_payment": not p["paid"],
                    }
                else:
                    results[uid] = {
                        "result": "lost",
                        "multiplier": self.crash_at,
                        "payout": 0,
                        "profit": -p["stake"],
                    }

            await self._broadcast({
                "type": "crash_result",
                "crash_at": self.crash_at,
                "multiplier": self.multiplier,
                "results": results,
                "history": self.history,
                "round_id": self.round_id,
            })

            await asyncio.sleep(3)


crash_game = CrashGame()
