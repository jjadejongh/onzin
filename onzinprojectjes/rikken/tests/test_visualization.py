import csv
from dataclasses import replace
from io import StringIO

from src.game import correct_round, rename_player, score_history, standings
from src.scoring import MISERE, PIEKEN, RoundEntry
from src.visualization import export_scores, score_figure, score_table


def test_initial_scores_and_goal_line(game):
    history = score_history(game)
    assert standings(game, history)["total"].tolist() == [0] * 4
    figure = score_figure(game, history)
    assert all(tuple(trace.y) == (0,) for trace in figure.data)
    assert figure.layout.shapes[0].y0 == game.settings.goal


def test_consistent_outputs_after_correction_and_rename(game, regular):
    a, b, c, d = game.names
    game.settings = replace(game.settings, exempt_partner=True)
    game.rounds = [regular, RoundEntry(PIEKEN, c, tricks=1), RoundEntry(MISERE, d, tricks=3)]
    colors = [p.color for p in game.players]
    correct_round(game, 1, replace(regular, tricks=8))
    rename_player(game, a, "Zoë & Jo")
    history = score_history(game)
    ranking = standings(game, history)
    assert history["points"].tolist() == [-26, 0, 13, 13, -15, -15, 45, -15, 25, 25, 25, -75]
    assert ranking["player_id"].tolist() == [c, b, a, d]
    assert ranking["total"].tolist() == [83, 10, -16, -77]
    table = score_table(game, history, ranking)
    assert 'class="leader-cell">83</td>' in table
    assert table.index("Zoë &amp; Jo") < table.index("Bram") < table.index("Cato") < table.index("Daan")
    assert "<strong>-26</strong>" in table and "1 onderslag" in table
    figure = score_figure(game, history)
    assert [trace.uid for trace in figure.data] == [a, b, c, d]
    assert [trace.line.color for trace in figure.data] == colors
    assert tuple(figure.data[0].y) == (0, -26, -41, -16)
    assert tuple(figure.data[2].customdata[2]) == (PIEKEN, 45)
    exported = export_scores(history)
    assert exported.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(StringIO(exported.decode("utf-8-sig")), delimiter=";"))
    assert len(rows) == 12
    assert rows[0] == {
        "Ronde": "1", "Speler": "Zoë & Jo", "Rol": "Rikker", "Deler": "Daan",
        "Winnende bieder": "Zoë & Jo", "Winnend bod": "9", "Troef": "Klaveren",
        "Gevraagde aas": "Ruiten aas", "Maatje": "Bram", "Geboden slagen": "9",
        "Behaalde slagen": "8", "Over- of onderslagen": "-1", "Resultaat": "Verloren",
        "Rondescore": "-26", "Totaalscore": "-26",
    }
    assert rows[6]["Rol"] == "Pieker" and rows[6]["Over- of onderslagen"] == ""
    assert rows[-1]["Rol"] == "Misèrebieder" and rows[-1]["Totaalscore"] == "-77"
