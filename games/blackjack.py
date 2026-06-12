import random
from typing import Any


class BlackjackGame:
    def __init__(self):
        self._sessions: dict[str, dict[str, Any]] = {}

    def _new_deck(self):
        suits = ["♠", "♥", "♦", "♣"]
        ranks = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
        return [f"{r}{s}" for s in suits for r in ranks] * 4

    def _card_value(self, card: str) -> int:
        rank = card[:-1]
        if rank in {"J", "Q", "K"}:
            return 10
        if rank == "A":
            return 11
        return int(rank)

    def _hand_value(self, hand: list[str]) -> tuple[int, bool]:
        total = sum(self._card_value(c) for c in hand)
        aces = sum(1 for c in hand if c[:-1] == "A")
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        return total, total == 21 and len(hand) == 2

    def _display_hand(self, hand: list[str]) -> str:
        return " ".join(hand)

    def start(self, user_id: str, stake: int) -> dict:
        current = self._sessions.get(user_id)
        if current and not current["game_over"]:
            return {"error": "Сначала завершите активную игру"}
        deck = self._new_deck()
        random.shuffle(deck)
        player_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]
        self._sessions[user_id] = {
            "stake": stake,
            "deck": deck,
            "player": player_hand,
            "dealer": dealer_hand,
            "game_over": False,
        }
        pv, p_bj = self._hand_value(player_hand)
        dv, d_bj = self._hand_value(dealer_hand)

        if p_bj and d_bj:
            return self._end(user_id, "push", "У обоих Blackjack! Ничья", 1)
        if p_bj:
            return self._end(user_id, "win", "Blackjack! Выигрыш x1.5", 2.5)
        if d_bj:
            return self._end(user_id, "lose", "У дилера Blackjack! Проигрыш", 0)

        return {
            "status": "playing",
            "player_hand": self._display_hand(player_hand),
            "player_value": pv,
            "dealer_hand": self._display_hand([dealer_hand[0], "🂠"]),
            "dealer_value": self._card_value(dealer_hand[0]),
            "stake": stake,
        }

    def hit(self, user_id: str) -> dict:
        session = self._sessions.get(user_id)
        if not session or session["game_over"]:
            return {"error": "Игра не активна"}

        card = session["deck"].pop()
        session["player"].append(card)
        pv, _ = self._hand_value(session["player"])

        if pv > 21:
            return self._end(user_id, "lose", f"Перебор! {self._display_hand(session['player'])} = {pv}", 0)

        return {
            "status": "playing",
            "card": card,
            "player_hand": self._display_hand(session["player"]),
            "player_value": pv,
        }

    def double(self, user_id: str) -> dict:
        session = self._sessions.get(user_id)
        if not session or session["game_over"]:
            return {"error": "Игра не активна"}
        if len(session["player"]) != 2:
            return {"error": "Удвоение только на первых двух картах"}

        orig = session["stake"]
        session["stake"] *= 2
        card = session["deck"].pop()
        session["player"].append(card)
        pv, _ = self._hand_value(session["player"])

        if pv > 21:
            r = self._end(user_id, "lose", f"Перебор! {self._display_hand(session['player'])} = {pv}", 0)
            r["extra_stake"] = orig
            return r

        dv, _ = self._hand_value(session["dealer"])
        while dv < 17:
            card = session["deck"].pop()
            session["dealer"].append(card)
            dv, _ = self._hand_value(session["dealer"])

        if dv > 21:
            r = self._end(user_id, "win", f"Дилер перебрал! Выигрыш x{2}", 2)
        elif pv > dv:
            r = self._end(user_id, "win", f"{pv} vs {dv}. Выигрыш x{2}", 2)
        elif pv == dv:
            r = self._end(user_id, "push", f"{pv} vs {dv}. Ничья", 1)
        else:
            r = self._end(user_id, "lose", f"{pv} vs {dv}. Проигрыш", 0)
        r["extra_stake"] = orig
        return r

    def stand(self, user_id: str) -> dict:
        session = self._sessions.get(user_id)
        if not session or session["game_over"]:
            return {"error": "Игра не активна"}

        pv, _ = self._hand_value(session["player"])

        dv, _ = self._hand_value(session["dealer"])
        while dv < 17:
            card = session["deck"].pop()
            session["dealer"].append(card)
            dv, _ = self._hand_value(session["dealer"])

        if dv > 21:
            return self._end(user_id, "win", f"Дилер перебрал! {self._display_hand(session['dealer'])} = {dv}", 2)

        if pv > dv:
            return self._end(user_id, "win", f"{pv} vs {dv}. Выигрыш!", 2)
        elif pv == dv:
            return self._end(user_id, "push", f"{pv} vs {dv}. Ничья", 1)
        else:
            return self._end(user_id, "lose", f"{pv} vs {dv}. Проигрыш", 0)

    def _end(self, user_id: str, result: str, text: str, multiplier: float, extra_stake: int = 0) -> dict:
        session = self._sessions.get(user_id)
        if session:
            session["game_over"] = True
            dv, _ = self._hand_value(session["dealer"])
            pv, _ = self._hand_value(session["player"])
            return {
                "status": result,
                "text": text,
                "multiplier": multiplier,
                "payout": int(session["stake"] * multiplier),
                "profit": int(session["stake"] * (multiplier - 1)),
                "player_hand": self._display_hand(session["player"]),
                "player_value": pv,
                "dealer_hand": self._display_hand(session["dealer"]),
                "dealer_value": dv,
            }
        return {"error": "Сессия не найдена"}
