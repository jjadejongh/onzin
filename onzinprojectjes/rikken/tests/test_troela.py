import csv
from dataclasses import replace
from io import StringIO
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.game import (
    advance, correct_round, finish_round, reopen_round, score_history, set_draft, standings,
)
from src.scoring import TROELA_FOUR, TROELA_THREE, RoundEntry, score_round
from src.storage import load_game, save_game
from src.visualization import export_scores, score_figure, score_table


@pytest.mark.parametrize("changes", [
    {"partner": None}, {"ace": None}, {"king": "clubs"},
    {"bid": TROELA_FOUR, "king": "hearts"}, {"bid": TROELA_FOUR, "ace": None},
])
def test_troela_needs_a_partner_and_the_correct_card_before_play(game, regular, changes):
    entry = replace(regular, bid=TROELA_THREE)
    set_draft(game, replace(entry, **changes))
    with pytest.raises(ValueError):
        advance(game)
    assert game.step == "bid"


def test_troela_holder_cannot_be_own_partner(game, regular):
    set_draft(game, replace(regular, bid=TROELA_THREE, partner=regular.bidder))
    with pytest.raises(ValueError):
        advance(game)


@pytest.mark.parametrize("bid", [TROELA_THREE, TROELA_FOUR])
def test_troela_trump_and_scoring(game, bid):
    a, b, c, d = game.names
    card = {"ace": "diamonds"} if bid == TROELA_THREE else {"king": "diamonds"}
    entry = RoundEntry(bid, c, partner=a, **card)
    set_draft(game, entry)
    advance(game)
    for invalid in (None, "diamonds"):
        set_draft(game, replace(entry, trump=invalid))
        with pytest.raises(ValueError):
            advance(game)
    entry = replace(entry, trump="clubs", tricks=9)
    set_draft(game, entry)
    advance(game)
    finish_round(game)
    assert game.bidding_order(2) == [b, c, d, a]
    assert score_history(game)["points"].tolist() == [10, -10, 10, -10]
    loss = replace(entry, tricks=8)
    score = score_round(loss, game.settings, game.bidding_order(1))
    assert not score.won and score.difference == -1
    assert score.points == {a: -13, b: 13, c: -13, d: 13}
    settings = replace(game.settings, exempt_partner=True)
    score = score_round(loss, settings, game.bidding_order(1))
    assert score.points == {a: 0, b: 13, c: -26, d: 13}


def test_troela_correction_history_and_reopening(game, regular):
    game.rounds = [regular]
    entry = replace(regular, bid=TROELA_THREE)
    correct_round(game, 1, entry)
    assert score_history(game)["ace"].iloc[0] == "Ruiten aas"
    corrected = replace(entry, bid=TROELA_FOUR, ace=None, king="spades", tricks=7)
    correct_round(game, 1, corrected)
    history = score_history(game)
    assert history["points"].tolist() == [-16, -16, 16, 16]
    assert "Schoppen koning" in score_table(game, history, standings(game, history))
    assert score_figure(game, history).data[0].customdata[1][0] == TROELA_FOUR
    rows = list(csv.DictReader(StringIO(export_scores(history).decode("utf-8-sig")), delimiter=";"))
    assert rows[0]["Rol"] == "Troelaspeler"
    assert rows[0]["Doel in slagen"] == "9"
    assert rows[0]["Gekozen koning"] == "Schoppen koning"
    assert rows[0]["Gevraagde of vierde aas"] == ""
    assert rows[0]["Maatje"] == "Bram" and rows[0]["Troef"] == "Klaveren"
    reopen_round(game)
    assert game.step == "result" and game.draft == corrected


@pytest.mark.parametrize(("bid", "card"), [(TROELA_THREE, "Vierde aas"), (TROELA_FOUR, "Gekozen koning")])
def test_troela_interface_skips_bidding_and_resumes_with_partner(game, bid, card):
    save_game(game)
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=20).run()
    app.radio[0].set_value(bid).run()
    assert not app.exception
    assert "Winnend bod" not in [box.label for box in app.selectbox]
    holder, suit, partner = app.main.selectbox
    assert suit.label == card
    holder.select(game.players[0].id).run()
    assert "Ada" not in app.main.selectbox[2].options
    app.main.selectbox[1].select("spades").run()
    app.main.selectbox[2].select(game.players[1].id).run()
    assert app.main.button[0].label == "Maatje bevestigen"
    app.main.button[0].click().run()
    app = AppTest.from_file(str(app_path), default_timeout=20).run()
    trump = app.main.selectbox[0]
    assert trump.label == "Troef gekozen door Bram"
    assert trump.options == ["Klaveren", "Ruiten", "Harten"]
    trump.select("hearts").run()
    app.main.button[0].click().run()
    assert not app.main.selectbox
    app.main.number_input[0].set_value(9).run()
    app.main.button[0].click().run()
    assert not app.exception
    stored = load_game()
    assert stored.rounds[0].bid == bid
    assert stored.rounds[0].partner == game.players[1].id
    assert stored.rounds[0].partner_suit == "spades"
    assert stored.rounds[0].trump == "hearts"
    assert app.radio[0].value == "Bieden"
