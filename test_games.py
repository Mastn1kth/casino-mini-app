import pytest
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from games.roulette import RouletteGame
from games.dice import DiceGame
from games.coin import CoinGame
from games.slots import SlotsGame
from games.crash import crash_game
from games.mines import MinesGame
from games.blackjack import BlackjackGame
from games.landing import LandingGame
from games.sicbo import SicBoGame
from games.provably import ProvablyFair


class TestProvablyFair:
    def test_crash_multiplier_range(self):
        for i in range(20):
            m = ProvablyFair.crash_multiplier(f"server{i}", f"client{i}", i)
            assert isinstance(m, float)
            assert m >= 1.0

    def test_dice_range(self):
        for i in range(50):
            d = ProvablyFair.dice_result(f"s{i}", f"c{i}", i)
            assert 1 <= d <= 6

    def test_roulette_range(self):
        for i in range(50):
            r = ProvablyFair.roulette_result(f"s{i}", f"c{i}", i)
            assert 0 <= r <= 36

    def test_coin_result(self):
        for i in range(20):
            c = ProvablyFair.coin_result(f"s{i}", f"c{i}", i)
            assert c in ("орел", "решка")

    def test_mines_positions_unique(self):
        for i in range(20):
            pos = ProvablyFair.mines_positions(f"s{i}", f"c{i}", i, 3)
            assert len(pos) == 3
            assert len(set(pos)) == 3
            for p in pos:
                assert 0 <= p < 25

    def test_slots_reels(self):
        for i in range(20):
            r = ProvablyFair.slots_result(f"s{i}", f"c{i}", i)
            assert len(r) == 5
            for v in r:
                assert 0 <= v < 8


class TestRoulette:
    def test_play_red(self):
        g = RouletteGame()
        r = g.play(100, "red")
        assert r["payout"] in (0, 200)
        assert r["win"] == (r["payout"] == 200)

    def test_play_black(self):
        g = RouletteGame()
        r = g.play(100, "black")
        assert r["payout"] in (0, 200)

    def test_play_zero(self):
        g = RouletteGame()
        r = g.play(100, "zero")
        assert r["payout"] in (0, 1400)

    def test_play_invalid_fallsback_red(self):
        g = RouletteGame()
        r = g.play(100, "invalid")
        assert "payout" in r


class TestDice:
    def test_play_over3(self):
        g = DiceGame()
        r = g.play(100, "больше 3")
        outcome = int(r["outcome"])
        assert 1 <= outcome <= 6
        assert (r["win"] and r["payout"] == 200) or (not r["win"] and r["payout"] == 0)

    def test_play_specific(self):
        g = DiceGame()
        r = g.play(100, "6")
        if r["win"]:
            assert r["payout"] == 600


class TestCoin:
    def test_play_orel(self):
        g = CoinGame()
        r = g.play(100, "орел")
        assert r["outcome"] in ("орел", "решка")
        assert r["payout"] in (0, 200)


class TestSlots:
    def test_play(self):
        g = SlotsGame()
        r = g.play(100)
        assert len(r["reels"]) == 5
        assert r["payout"] >= 0


class TestMines:
    def test_start(self):
        g = MinesGame()
        s = g.start("test", 100, 3)
        assert s["status"] == "started"

    def test_reveal_safe(self):
        g = MinesGame()
        g.start("test2", 100, 3)
        s = g._sessions["test2"]
        safe = [i for i in range(25) if i not in s["positions"]][0]
        r = g.reveal("test2", safe)
        assert r["status"] == "safe"

    def test_reveal_mine(self):
        g = MinesGame()
        g.start("test3", 100, 3)
        s = g._sessions["test3"]
        mine = s["positions"][0]
        r = g.reveal("test3", mine)
        assert r["status"] == "boom"

    def test_cashout(self):
        g = MinesGame()
        g.start("test4", 100, 3)
        s = g._sessions["test4"]
        safe = [i for i in range(25) if i not in s["positions"]][0]
        g.reveal("test4", safe)
        c = g.cashout("test4")
        assert c is not None
        assert c["payout"] > 0


class TestBlackjack:
    def test_start(self):
        g = BlackjackGame()
        r = g.start("test_bj", 100)
        assert r["status"] in ("playing", "win", "lose", "push")

    def test_hit(self):
        g = BlackjackGame()
        g.start("test_hit", 100)
        r = g.hit("test_hit")
        assert "status" in r

    def test_stand(self):
        g = BlackjackGame()
        g.start("test_stand", 100)
        r = g.stand("test_stand")
        assert r["status"] in ("win", "lose", "push")

    def test_double(self):
        g = BlackjackGame()
        g.start("test_double", 100)
        r = g.double("test_double")
        assert r["status"] in ("win", "lose", "push")

    def test_double_error_on_3cards(self):
        g = BlackjackGame()
        g.start("test_double2", 100)
        g.hit("test_double2")
        r = g.double("test_double2")
        assert "error" in r


class TestLanding:
    def test_perfect(self):
        g = LandingGame()
        r = g.play(100, "0.98")
        assert r["win"]
        assert r["multiplier"] >= 10

    def test_good(self):
        g = LandingGame()
        r = g.play(100, "0.7")
        assert r["win"]
        assert r["multiplier"] >= 3

    def test_crash(self):
        g = LandingGame()
        r = g.play(100, "0.02")
        assert not r["win"]
        assert r["payout"] == 0


class TestSicBo:
    def test_big(self):
        g = SicBoGame()
        s = g.play(100, "big")
        assert "dices" in s
        assert len(s["dices"]) == 3

    def test_small(self):
        g = SicBoGame()
        r = g.play(100, "small")
        assert "total" in r
        assert 3 <= r["total"] <= 18

    def test_triple(self):
        g = SicBoGame()
        r = g.play(100, "triple_any")
        if r["win"]:
            assert r["multiplier"] == 30
