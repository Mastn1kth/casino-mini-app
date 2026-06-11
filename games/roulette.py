import random

from games.provably import ProvablyFair

RED_NUMBERS = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
LABELS = {"red": "красное", "black": "черное", "zero": "зеро"}


class RouletteGame:
    def play(self, stake: int, choice: str, seed_data: dict | None = None) -> dict:
        if seed_data:
            number = ProvablyFair.roulette_result(
                seed_data["server_seed"],
                seed_data["client_seed"],
                seed_data["nonce"],
            )
        else:
            number = random.randint(0, 36)

        color = "zero" if number == 0 else "red" if number in RED_NUMBERS else "black"
        wanted = choice.strip().lower() if choice.strip().lower() in {"red", "black", "zero"} else "red"
        win = color == wanted
        multiplier = 14 if wanted == "zero" else 2
        payout = stake * multiplier if win else 0

        return {
            "outcome": str(number),
            "color": color,
            "payout": payout,
            "win": win,
            "multiplier": multiplier,
            "text": f"Рулетка: {number} {LABELS[color]}, ставка на {LABELS[wanted]}, {'выигрыш' if win else 'проигрыш'}",
        }
