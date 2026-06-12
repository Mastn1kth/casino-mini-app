import random
import math


class LandingGame:
    def play(self, stake: int, choice: str = "", seed_data: dict | None = None) -> dict:
        landing_quality = float(choice) if choice and choice.replace(".", "").isdigit() else random.uniform(0, 1)

        quality_map = [
            (0.95, 10.0, "Идеальная посадка! 🏆"),
            (0.85, 5.0, "Отличная посадка! 🎯"),
            (0.70, 3.0, "Хорошая посадка! 👍"),
            (0.50, 2.0, "Неплохая посадка"),
            (0.30, 1.5, "Жёсткая посадка"),
            (0.10, 1.1, "Еле приземлился"),
        ]

        multiplier = 1.0
        label = "Крушение 💥"
        win = False

        for threshold, mult, desc in quality_map:
            if landing_quality >= threshold:
                multiplier = mult
                label = desc
                win = True
                break

        if landing_quality < 0.1:
            multiplier = 0
            label = "Крушение 💥 Самолёт разбился!"
            win = False

        payout = int(stake * multiplier) if win else 0
        text = f"Посадка: {label} x{multiplier:.1f}, {'+' + str(payout - stake) if win else 'потеря ' + str(stake)}"

        return {
            "outcome": landing_quality,
            "multiplier": multiplier,
            "payout": payout,
            "win": win,
            "quality": label,
            "text": text,
        }
