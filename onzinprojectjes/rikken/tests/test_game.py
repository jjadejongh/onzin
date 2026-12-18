from dataclasses import replace

import pytest

from src.game import (
    Game, advance, configure, correct_round, end_game, finish_round, go_back, new_game,
    reopen_round, score_history, set_draft, standings, start_game, with_bid,
)
from src.players import default_players
from src.scoring import FORCED, MISERE, PIEKEN, RoundEntry, Settings


def play(game, entry):
    set_draft(game, entry)
    advance(game)
    advance(game)
    finish_round(game)


@pytest.mark.parametrize("count", [0, 1, 2, 3, 5])
def test_requires_exactly_four_seats(count):
    game = Game(players=(default_players() + default_players())[:count])
    with pytest.raises(ValueError):
        start_game(game)
    assert game.status == "setup"


@pytest.mark.parametrize("name", [" ", " ADA "])
def test_unique_names_and_locked_setup(game, name):
    with pytest.raises(ValueError):
        configure(game, list(game.names.values()), 0, Settings(goal=5))
    new_game(game)
    with pytest.raises(ValueError):
        configure(game, ["Ada", name, "Cato", "Daan"], 0, Settings())


def test_rotation_and_forced_bidder(game):
    a, b, c, d = game.names
    orders = [[a, b, c, d], [b, c, d, a], [c, d, a, b], [d, a, b, c], [a, b, c, d]]
    for order in orders:
        assert game.bidding_order(game.round_number) == order
        bid = with_bid(RoundEntry(), FORCED, order[0], order[-1])
        assert bid.bidder == order[-1]
        play(game, replace(bid, trump="clubs", ace="spades", partner=order[0], tricks=7))
    assert list(game.names) == [a, b, c, d]
    new_game(game)
    configure(game, list(game.names.values()), 1, Settings())
    assert game.bidding_order(1) == [c, d, a, b]


def test_bid_changes_apply_automatic_choices(game, regular):
    dealer = game.bidding_order(1)[-1]
    bid = with_bid(replace(regular, ace="hearts"), "Rikken beter", regular.bidder, dealer)
    assert bid.trump == "hearts" and bid.ace is None
    for solo in (PIEKEN, MISERE):
        bid = with_bid(regular, solo, regular.bidder, dealer)
        assert (bid.trump, bid.ace, bid.partner) == (None, None, None)


def test_workflow_and_back_navigation(game, regular):
    with pytest.raises(ValueError):
        advance(game)
    with pytest.raises(ValueError):
        finish_round(game)
    set_draft(game, RoundEntry("9", regular.bidder))
    advance(game)
    assert game.step == "play"
    with pytest.raises(ValueError):
        advance(game)
    set_draft(game, replace(regular, partner=None, tricks=None))
    advance(game)
    assert game.step == "result"
    set_draft(game, regular)
    go_back(game)
    go_back(game)
    assert game.step == "bid" and game.draft == regular
    play(game, regular)
    assert game.step == "bid" and game.draft == RoundEntry() and game.round_number == 2


@pytest.mark.parametrize("changes", [
    {"bid": "8 beter"}, {"bid": None}, {"bidder": "unknown"}, {"bid": FORCED},
    {"trump": None}, {"trump": "diamonds"}, {"ace": None}, {"bid": "9 beter"},
    {"partner": None}, {"partner": "unknown"}, {"tricks": None}, {"tricks": -1},
    {"tricks": 14}, {"tricks": 2.5}, {"bid": PIEKEN}, {"bid": MISERE, "trump": None, "ace": None},
])
def test_invalid_result_and_correction_are_rejected(game, regular, changes):
    invalid = replace(regular, **changes)
    game.step = "result"
    set_draft(game, invalid)
    with pytest.raises(ValueError):
        finish_round(game)
    assert not game.rounds
    set_draft(game, regular)
    finish_round(game)
    with pytest.raises(ValueError):
        correct_round(game, 1, invalid)
    assert game.rounds == [regular]


def test_bidder_cannot_be_partner(game, regular):
    with pytest.raises(ValueError):
        play(game, replace(regular, partner=regular.bidder))
    assert not game.rounds


@pytest.mark.parametrize("goal", [10, 9])
def test_shared_win_corrections_and_reopening(game, regular, goal):
    new_game(game)
    configure(game, list(game.names.values()), 3, Settings(goal=goal))
    start_game(game)
    play(game, regular)
    assert game.status == "target"
    ranking = standings(game, score_history(game))
    assert ranking["rank"].tolist() == [1, 1, 3, 3]
    assert ranking["total"].tolist() == [10, 10, -10, -10]
    with pytest.raises(ValueError):
        play(game, regular)
    reopen_round(game)
    assert game.step == "result" and game.draft == regular
    assert not game.finished and not game.rounds
    finish_round(game)
    assert game.finished


def test_correction_recalculates_target_without_changing_rotation(game, regular):
    new_game(game)
    configure(game, list(game.names.values()), 3, Settings(goal=20))
    start_game(game)
    play(game, replace(regular, tricks=8))
    play(game, regular)
    order = game.bidding_order(game.round_number)
    assert not game.finished
    correct_round(game, 1, regular)
    assert game.status == "target"
    correct_round(game, 1, replace(regular, tricks=8))
    assert game.status == "active"
    assert game.bidding_order(game.round_number) == order
    assert standings(game, score_history(game))["total"].tolist() == [3, 3, -3, -3]


def test_manual_end_excludes_draft_and_reset_keeps_settings(game, regular):
    play(game, regular)
    set_draft(game, RoundEntry(PIEKEN, regular.bidder, tricks=1))
    advance(game)
    advance(game)
    end_game(game)
    assert game.finished and game.draft == RoundEntry()
    assert len(score_history(game)) == 4
    correct_round(game, 1, replace(regular, tricks=8))
    assert game.status == "manual"
    previous = game.id, game.players.copy(), game.settings, game.first_dealer
    new_game(game)
    assert game.id != previous[0] and game.status == "setup"
    assert (game.players, game.settings, game.first_dealer) == previous[1:]
    assert not game.rounds
