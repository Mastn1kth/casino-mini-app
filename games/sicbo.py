import random
from games.provably import ProvablyFair


class SicBoGame:
    def play(self, stake: int, choice: str = "", seed_data: dict | None = None) -> dict:
        if seed_data:
            dices = [
                ProvablyFair.dice_result(seed_data["server_seed"], seed_data["client_seed"], seed_data["nonce"] * 3 + i)
                for i in range(3)
            ]
        else:
            dices = [random.randint(1, 6) for _ in range(3)]

        total = sum(dices)
        triple = len(set(dices)) == 1
        pair = len(set(dices)) == 2
        _min = min(dices)
        _max = max(dices)

        payout = 0
        win = False
        label = ""

        if choice == "big":
            win = 11 <= total <= 17
            multiplier = 1
            label = "Большой" if win else "Не большой"
        elif choice == "small":
            win = 4 <= total <= 10
            multiplier = 1
            label = "Малый" if win else "Не малый"
        elif choice == "triple_any":
            win = triple
            multiplier = 30
            label = "Любой трипс" if win else "Не трипс"
        elif choice == "double":
            win = pair and not triple
            multiplier = 4
            label = "Дубль" if win else "Не дубль"
        elif choice == "sum_4":
            win = total == 4
            multiplier = 60
            label = "Сумма 4"
        elif choice == "sum_17":
            win = total == 17
            multiplier = 60
            label = "Сумма 17"
        elif choice == "sum_10_11":
            win = total in (10, 11)
            multiplier = 6
            label = f"Сумма {total}"
        else:
            win = 11 <= total <= 17
            multiplier = 1
            label = "Больше"

        payout = int(stake * multiplier) if win else 0

        faces = "".join(chr(9855 + d) for d in dices)
        text = f"Кости: {faces} = {total} — {'выигрыш x' + str(multiplier) if win else 'проигрыш'}"

        return {
            "dices": dices,
            "total": total,
            "multiplier": multiplier,
            "payout": payout,
            "win": win,
            "label": label,
            "text": text,
        }
