from dataclasses import replace

import pytest

from src import storage
from src.game import advance, finish_round, new_game, set_draft
from src.scoring import RoundEntry
from src.storage import StaleStateError, load_game, save_game


@pytest.mark.parametrize("step", ["bid", "play", "result"])
def test_resume_mid_round(game, regular, step):
    set_draft(game, regular)
    advance(game)
    advance(game)
    finish_round(game)
    set_draft(game, RoundEntry("9", regular.bidder))
    if step != "bid":
        advance(game)
        set_draft(game, replace(regular, partner=None, tricks=None))
    if step == "result":
        advance(game)
        set_draft(game, replace(regular, tricks=4))
    save_game(game)
    loaded = load_game()
    assert loaded == game
    assert loaded.step == step and loaded.round_number == 2
    assert loaded.bidding_order(2)[-1] == regular.bidder
    assert loaded.revision == 1
    assert list(storage.DATA_PATH.parent.iterdir()) == [storage.DATA_PATH]


def test_stale_session_cannot_overwrite_a_new_game(game):
    save_game(game)
    stale = load_game()
    new_game(game)
    save_game(game)
    with pytest.raises(StaleStateError):
        save_game(stale)
    assert load_game() == game
    assert game.revision == 2


def test_failed_write_preserves_previous_revision(game, regular, monkeypatch):
    save_game(game)
    previous = load_game()
    set_draft(game, regular)

    def fail_write(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(storage.json, "dump", fail_write)
    with pytest.raises(OSError):
        save_game(game)
    assert load_game() == previous
    assert game.revision == previous.revision
    assert list(storage.DATA_PATH.parent.iterdir()) == [storage.DATA_PATH]
