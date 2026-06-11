import random

SYMBOLS = ["🍒", "🍋", "🍊", "🍇", "💎", "⭐", "🔔", "7️⃣"]

PAYTABLE = {
    "7️⃣":  {5: 500, 4: 100, 3: 20},
    "💎":  {5: 200, 4: 50, 3: 10},
    "⭐":  {5: 100, 4: 25, 3: 5},
    "🔔":  {5: 50, 4: 15, 3: 3},
    "🍇":  {5: 30, 4: 10, 3: 2},
    "🍊":  {5: 20, 4: 7, 3: 1.5},
    "🍋":  {5: 15, 4: 5, 3: 1.2},
    "🍒":  {5: 10, 4: 3, 3: 1},
}


class SlotsGame:
    def play(self, stake: int, choice: str = "", seed_data: dict | None = None) -> dict:
        if seed_data:
            from games.provably import ProvablyFair
            indices = ProvablyFair.slots_result(
                seed_data["server_seed"],
                seed_data["client_seed"],
                seed_data["nonce"],
            )
        else:
            indices = [random.randint(0, 7) for _ in range(5)]

        reels = [SYMBOLS[i] for i in indices]

        counts = {}
        for s in reels:
            counts[s] = counts.get(s, 0) + 1

        total_mult = 0
        win_lines = []
        for sym, count in counts.items():
            if count >= 3 and sym in PAYTABLE:
                mult = PAYTABLE[sym].get(count, 0)
                if mult > 0:
                    total_mult += mult
                    win_lines.append(f"{sym} x{count} = {mult}x")

        payout = int(stake * total_mult)
        win = payout > 0

        return {
            "reels": reels,
            "payout": payout,
            "win": win,
            "multiplier": total_mult,
            "win_lines": win_lines,
            "text": f"Слоты: {' '.join(reels)} — {'выигрыш ' + str(payout) if win else 'проигрыш'}",
        }
