import random

from games.provably import ProvablyFair


class DiceGame:
    def play(self, stake: int, choice: str, seed_data: dict | None = None) -> dict:
        if seed_data:
            roll = ProvablyFair.dice_result(
                seed_data["server_seed"],
                seed_data["client_seed"],
                seed_data["nonce"],
            )
        else:
            roll = random.randint(1, 6)

        wanted = choice.strip().lower()
        valid = {"1", "2", "3", "4", "5", "6", "больше 3", "меньше 4"}
        if wanted not in valid:
            wanted = "больше 3"

        if wanted == "больше 3":
            win = roll > 3
            multiplier = 2
        elif wanted == "меньше 4":
            win = roll < 4
            multiplier = 2
        else:
            win = roll == int(wanted)
            multiplier = 6

        payout = stake * multiplier if win else 0
        return {
            "outcome": str(roll),
            "payout": payout,
            "win": win,
            "multiplier": multiplier,
            "text": f"Кубик: выпало {roll}, выбор {wanted}, {'выигрыш' if win else 'проигрыш'}",
        }
