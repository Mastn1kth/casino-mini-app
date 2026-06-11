import random

from games.provably import ProvablyFair


class CoinGame:
    def play(self, stake: int, choice: str, seed_data: dict | None = None) -> dict:
        if seed_data:
            side = ProvablyFair.coin_result(
                seed_data["server_seed"],
                seed_data["client_seed"],
                seed_data["nonce"],
            )
        else:
            side = random.choice(["орел", "решка"])

        wanted = choice.strip().lower() if choice.strip().lower() in {"орел", "решка"} else "орел"
        win = side == wanted
        payout = stake * 2 if win else 0
        return {
            "outcome": side,
            "payout": payout,
            "win": win,
            "multiplier": 2,
            "text": f"Монета: {side}, ставка на {wanted}, {'выигрыш' if win else 'проигрыш'}",
        }
