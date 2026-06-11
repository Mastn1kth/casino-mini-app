import random

from games.provably import ProvablyFair

GRID_SIZE = 25  # 5x5
HOUSE_RETURN = 0.97


def payout_multiplier(mines: int, revealed_count: int) -> float:
    safe_cells = GRID_SIZE - mines
    survival_probability = 1.0
    for index in range(revealed_count):
        survival_probability *= (safe_cells - index) / (GRID_SIZE - index)
    if survival_probability <= 0:
        return 0
    return round(max(1.01, HOUSE_RETURN / survival_probability), 2)


class MinesGame:
    def __init__(self):
        self._sessions: dict[str, dict] = {}

    def start(
        self,
        user_id: str,
        stake: int,
        mines: int = 3,
        seed_data: dict | None = None,
    ) -> dict:
        if mines < 1 or mines > 24:
            return {"error": "Мины от 1 до 24"}
        current = self._sessions.get(user_id)
        if current and not current["game_over"]:
            return {"error": "Сначала завершите активную игру"}
        if seed_data:
            positions = ProvablyFair.mines_positions(
                seed_data["server_seed"],
                seed_data["client_seed"],
                seed_data["nonce"],
                mines,
            )
        else:
            positions = random.sample(range(GRID_SIZE), mines)
        self._sessions[user_id] = {
            "stake": stake,
            "mines": mines,
            "positions": positions,
            "revealed": [],
            "game_over": False,
        }
        return {
            "status": "started",
            "grid_size": 5,
            "mines": mines,
            "stake": stake,
        }

    def reveal(self, user_id: str, cell: int) -> dict:
        session = self._sessions.get(user_id)
        if not session or session["game_over"]:
            return {"error": "Игра не активна"}
        if cell in session["revealed"]:
            return {"error": "Клетка уже открыта"}
        if cell < 0 or cell >= GRID_SIZE:
            return {"error": "Неверная клетка"}

        if cell in session["positions"]:
            session["game_over"] = True
            return {
                "status": "boom",
                "cell": cell,
                "is_mine": True,
                "profit": -session["stake"],
                "payout": 0,
                "mines_positions": session["positions"],
            }

        session["revealed"].append(cell)
        revealed_count = len(session["revealed"])
        mult = payout_multiplier(session["mines"], revealed_count)
        current_payout = int(session["stake"] * mult)

        return {
            "status": "safe",
            "cell": cell,
            "is_mine": False,
            "revealed": session["revealed"],
            "mines_positions": None,
            "current_payout": current_payout,
            "profit": current_payout - session["stake"],
        }

    def cashout(self, user_id: str) -> dict | None:
        session = self._sessions.get(user_id)
        if not session or session["game_over"] or not session["revealed"]:
            return None
        revealed_count = len(session["revealed"])
        mult = payout_multiplier(session["mines"], revealed_count)
        payout = int(session["stake"] * mult)
        session["game_over"] = True
        return {
            "payout": payout,
            "profit": payout - session["stake"],
            "multiplier": mult,
        }
