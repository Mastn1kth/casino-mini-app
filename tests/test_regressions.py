import tempfile
import unittest
from pathlib import Path

import database
from config import settings
from games.crash import CrashGame
from games.mines import MinesGame


class DatabaseTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_db_path = settings.db_path
        self.old_data_dir = settings.data_dir
        settings.data_dir = self.temp_dir.name
        settings.db_path = str(Path(self.temp_dir.name) / "test.db")
        database.close_db()
        database.init_db()
        database.create_user("player")

    def tearDown(self):
        database.close_db()
        settings.db_path = self.old_db_path
        settings.data_dir = self.old_data_dir
        self.temp_dir.cleanup()

    def test_debit_balance_rejects_non_positive_amount(self):
        with self.assertRaises(ValueError):
            database.debit_balance("player", -100)

        self.assertEqual(database.get_user("player")["balance"], settings.start_balance)

    def test_debit_balance_does_not_overdraw(self):
        self.assertIsNone(database.debit_balance("player", settings.start_balance + 1))
        self.assertEqual(database.get_user("player")["balance"], settings.start_balance)

    def test_debit_and_credit_return_new_balance(self):
        self.assertEqual(database.debit_balance("player", 100), settings.start_balance - 100)
        self.assertEqual(database.credit_balance("player", 250), settings.start_balance + 150)


class MinesRegressionTest(unittest.TestCase):
    def test_safe_reveal_returns_payout_instead_of_crashing(self):
        game = MinesGame()
        game.start("player", 100, 3)
        safe_cell = next(
            cell for cell in range(25) if cell not in game._sessions["player"]["positions"]
        )

        result = game.reveal("player", safe_cell)

        self.assertEqual(result["status"], "safe")
        self.assertGreaterEqual(result["current_payout"], 100)

    def test_seeded_board_is_deterministic(self):
        seed = {"server_seed": "server", "client_seed": "client", "nonce": 7}
        first = MinesGame()
        second = MinesGame()

        first.start("one", 100, 5, seed)
        second.start("two", 100, 5, seed)

        self.assertEqual(
            first._sessions["one"]["positions"],
            second._sessions["two"]["positions"],
        )

    def test_high_mine_counts_have_real_multiplier(self):
        game = MinesGame()
        game.start("player", 100, 10)
        safe_cell = next(
            cell for cell in range(25) if cell not in game._sessions["player"]["positions"]
        )

        result = game.reveal("player", safe_cell)

        self.assertGreater(result["current_payout"], 100)

    def test_active_game_cannot_be_overwritten(self):
        game = MinesGame()
        self.assertNotIn("error", game.start("player", 100, 3))

        result = game.start("player", 200, 5)

        self.assertIn("error", result)


class CrashRegressionTest(unittest.TestCase):
    def test_rejects_invalid_stakes_and_auto_cashout(self):
        game = CrashGame()

        self.assertFalse(game.place_bet("negative", -10, 2.0))
        self.assertFalse(game.place_bet("zero", 0, 2.0))
        self.assertFalse(game.place_bet("bad-auto", 100, 0.5))
        self.assertTrue(game.place_bet("valid", 100, 2.0))

    def test_cashout_can_only_be_claimed_once(self):
        game = CrashGame()
        game.place_bet("player", 100, 2.0)
        game.state = "flying"
        game.multiplier = 1.5

        first = game.cash_out("player")
        second = game.cash_out("player")

        self.assertEqual(first["payout"], 150)
        self.assertIsNone(second)


if __name__ == "__main__":
    unittest.main()
