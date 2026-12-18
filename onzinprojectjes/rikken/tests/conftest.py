import pytest

from src import storage
from src.game import Game, configure, start_game
from src.scoring import RoundEntry, Settings


@pytest.fixture(autouse=True)
def isolate_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_PATH", tmp_path / "data" / "game_state.json")


@pytest.fixture
def game():
    game = Game()
    configure(game, ["Ada", "Bram", "Cato", "Daan"], 3, Settings())
    start_game(game)
    return game


@pytest.fixture
def regular(game):
    first, second, *_ = game.players
    return RoundEntry("9", first.id, "clubs", "diamonds", second.id, 9)
