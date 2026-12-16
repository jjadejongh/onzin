import pytest

from src.game import add_player, finish_round, lock_predictions, save_draft, start_game
from src.storage import StaleStateError, load_game, save_game
from src.visualization import score_history


def test_resume_a_game_with_scores_and_unfinished_round(tmp_path):
    path = tmp_path / "data" / "game_state.json"
    game = load_game(path)
    assert not game.started
    add_player(game, "Zoë")
    add_player(game, "Sam")
    first, second = [player.id for player in game.players]
    start_game(game)
    save_draft(game, {first: 0, second: 1})
    lock_predictions(game)
    save_draft(game, {first: 1, second: 0})
    finish_round(game)
    save_draft(game, {first: 2, second: 0})
    lock_predictions(game)
    save_draft(game, {first: 1, second: 0})
    save_game(game, path)

    loaded = load_game(path)
    assert loaded == game
    assert loaded.current_cards == 2
    assert loaded.predictions_locked
    assert [player.id for player in loaded.bidding_order(len(loaded.rounds) + 1)] == [second, first]
    assert score_history(loaded)["total"].tolist() == [-1, -1]
    assert "Zoë" in path.read_text(encoding="utf-8")
    assert list(path.parent.iterdir()) == [path]


def test_stale_session_cannot_overwrite_saved_state(tmp_path):
    path = tmp_path / "game_state.json"
    first_view = load_game(path)
    second_view = load_game(path)
    add_player(first_view, "Lisa")
    first_view.revision = 1
    save_game(first_view, path, expected_revision=0)
    add_player(second_view, "Sam")
    second_view.revision = 1
    with pytest.raises(StaleStateError):
        save_game(second_view, path, expected_revision=0)
    assert load_game(path) == first_view
