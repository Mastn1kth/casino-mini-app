from games.crash import CrashGame
from games.roulette import RouletteGame
from games.dice import DiceGame
from games.coin import CoinGame
from games.mines import MinesGame
from games.slots import SlotsGame
from games.blackjack import BlackjackGame
from games.landing import LandingGame
from games.sicbo import SicBoGame
from games.provably import ProvablyFair

all_games = {
    "crash": CrashGame(),
    "roulette": RouletteGame(),
    "dice": DiceGame(),
    "coin": CoinGame(),
    "mines": MinesGame(),
    "slots": SlotsGame(),
    "blackjack": BlackjackGame(),
    "landing": LandingGame(),
    "sicbo": SicBoGame(),
}
