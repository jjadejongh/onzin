from dataclasses import replace

import pytest

from src.game import (
    UP,
    UP_DOWN,
    Game,
    RoundEntry,
    Settings,
    add_player,
    correct_round,
    finish_round,
    lock_predictions,
    max_allowed_round,
    new_game,
    remove_player,
    rename_player,
    round_schedule,
    save_draft,
    start_game,
    undo_round,
)
from src.visualization import export_scores, score_figure, score_history, score_table, standings


@pytest.fixture
def game():
    game = Game(settings=Settings(max_cards=2, mode=UP, points_per_trick=2))
    add_player(game, "Lisa")
    add_player(game, "Sam")
    start_game(game)
    return game


def values(game, first, second):
    return {game.players[0].id: first, game.players[1].id: second}


def play_round(game, predicted, taken):
    save_draft(game, values(game, *predicted))
    lock_predictions(game)
    save_draft(game, values(game, *taken))
    finish_round(game)


@pytest.mark.parametrize(("players", "maximum"), [(2, 26), (3, 17), (13, 4), (26, 2), (52, 1)])
def test_card_limit(players, maximum):
    assert max_allowed_round(players) == maximum


@pytest.mark.parametrize("players", [0, 1, 53])
def test_invalid_player_count(players):
    with pytest.raises(ValueError):
        max_allowed_round(players)


@pytest.mark.parametrize(("mode", "expected"), [
    (UP, [1, 2, 3, 4, 5]),
    (UP_DOWN, [1, 2, 3, 4, 5, 4, 3, 2, 1]),
])
def test_round_schedule(mode, expected):
    assert round_schedule(5, mode) == expected
    assert expected.count(5) == 1
    assert round_schedule(1, mode) == [1]


@pytest.mark.parametrize(("mode", "card_counts"), [
    (UP, [1, 2, 3, 4, 5, 6]),
    (UP_DOWN, [1, 2, 3, 4, 3, 2, 1]),
])
def test_bidding_order_rotates_and_undo_restores_it(mode, card_counts):
    game = Game(settings=Settings(max_cards=max(card_counts), mode=mode))
    for name in "ABCD":
        add_player(game, name)
    start_game(game)
    expected_orders = ["ABCD", "BCDA", "CDAB", "DABC", "ABCD", "BCDA", "CDAB"]

    for cards, expected in zip(card_counts, expected_orders):
        assert game.current_cards == cards
        order = game.bidding_order(len(game.rounds) + 1)
        assert "".join(player.name for player in order) == expected
        bids = {player.id: 0 for player in order}
        tricks = bids | {order[0].id: cards}
        save_draft(game, bids)
        lock_predictions(game)
        save_draft(game, tricks)
        finish_round(game)

    assert game.finished
    assert "".join(player.name for player in game.players) == "ABCD"
    undo_round(game)
    restored = game.bidding_order(len(game.rounds) + 1)
    assert "".join(player.name for player in restored) == expected_orders[len(card_counts) - 1]
    assert game.draft.tricks[restored[0].id] == card_counts[-1]


def test_roster_and_card_limit_adjustment():
    game = Game(settings=Settings(max_cards=26))
    for index in range(52):
        add_player(game, f"Speler {index}")
    assert len({player.color for player in game.players}) == 52
    assert game.settings.max_cards == 1
    with pytest.raises(ValueError):
        add_player(game, "Speler 53")
    remove_player(game, game.players[-1].id)
    with pytest.raises(ValueError):
        add_player(game, " speler 0 ")
    with pytest.raises(ValueError):
        add_player(game, " ")


def test_new_game_bidding_order_uses_changed_roster(game):
    play_round(game, (1, 0), (1, 0))
    new_game(game)
    remove_player(game, game.players[0].id)
    add_player(game, "Kim")
    start_game(game)

    assert [player.name for player in game.bidding_order(1)] == ["Sam", "Kim"]
    assert [player.name for player in game.bidding_order(2)] == ["Kim", "Sam"]


def test_single_round():
    game = Game(settings=Settings(max_cards=1))
    add_player(game, "Lisa")
    add_player(game, "Sam")
    start_game(game)
    play_round(game, (1, 0), (1, 0))
    assert game.finished
    assert game.current_cards is None
    assert len(game.rounds) == 1


def test_optional_prediction_rule(game):
    game.settings = replace(game.settings, forbid_exact_bid_total=True)
    save_draft(game, values(game, 1, 0))
    with pytest.raises(ValueError):
        lock_predictions(game)
    assert not game.predictions_locked
    save_draft(game, values(game, 0, 0))
    lock_predictions(game)
    assert game.predictions_locked


@pytest.mark.parametrize("invalid", [(2, 0), (-1, 1), (0.5, 0)])
def test_out_of_range_tricks(game, invalid):
    save_draft(game, values(game, 1, 0))
    lock_predictions(game)
    with pytest.raises(ValueError):
        save_draft(game, values(game, *invalid))


def test_invalid_tricks_total_keeps_round_unplayed(game):
    save_draft(game, values(game, 1, 0))
    lock_predictions(game)
    save_draft(game, values(game, 1, 1))
    with pytest.raises(ValueError):
        finish_round(game)
    assert not game.rounds
    assert game.current_cards == 1


def test_cumulative_scores_correction_undo_and_chart(game):
    play_round(game, (0, 1), (1, 0))
    negative_history = score_history(game)
    negative_ranking = standings(game, negative_history)
    assert negative_ranking["total"].tolist() == [-2, -2]
    table = score_table(game, negative_history, negative_ranking)
    assert "<strong>-2</strong> <small>(+1)</small>" in table
    assert "<strong>-2</strong> <small>(-1)</small>" in table

    play_round(game, (1, 1), (1, 1))
    history = score_history(game)
    assert history["difference"].tolist() == [1, -1, 0, 0]
    assert history["total"].tolist() == [-2, -2, 10, 10]
    figure = score_figure(game, history)
    assert [trace.uid for trace in figure.data] == [player.id for player in game.players]
    assert tuple(figure.data[0].y) == (0, -2, 10)

    corrected = RoundEntry(values(game, 1, 0), values(game, 1, 0))
    correct_round(game, 1, corrected)
    history = score_history(game)
    assert history["total"].tolist() == [12, 10, 24, 22]
    assert standings(game, history)["name"].tolist() == ["Lisa", "Sam"]
    trace = score_figure(game, history).data[0]
    assert tuple(trace.x) == (0, 1, 2)
    assert tuple(trace.y) == (0, 12, 24)
    assert "2;2;Lisa;1;1;0;12;24" in export_scores(history).decode("utf-8-sig")

    undo_round(game)
    assert game.current_cards == 2
    assert game.predictions_locked
    assert game.draft.tricks == values(game, 1, 1)
    assert score_history(game)["total"].tolist() == [12, 10]


def test_invalid_correction_preserves_results(game):
    play_round(game, (1, 0), (1, 0))
    with pytest.raises(ValueError):
        correct_round(game, 1, RoundEntry(values(game, 0, 0), values(game, 1, 1)))
    assert game.rounds[0].predictions == values(game, 1, 0)


def test_tied_leaders(game):
    play_round(game, (0, 1), (1, 0))
    play_round(game, (1, 1), (1, 1))
    ranking = standings(game, score_history(game))
    assert ranking["rank"].tolist() == [1, 1]
    assert ranking["total"].tolist() == [10, 10]


def test_rename_keeps_scores_and_new_game_retains_players(game):
    play_round(game, (1, 0), (1, 0))
    player = game.players[0]
    with pytest.raises(ValueError):
        remove_player(game, player.id)
    with pytest.raises(ValueError):
        add_player(game, "Kim")
    rename_player(game, player.id, "Lies")
    assert game.players[0].color == player.color
    score = score_history(game).iloc[0]
    assert (score["name"], score["total"]) == ("Lies", 12)
    new_game(game)
    assert not game.started and not game.rounds
    assert [player.name for player in game.players] == ["Lies", "Sam"]
