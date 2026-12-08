from html import escape

import pandas as pd
import plotly.graph_objects as go

from .game import Game
from .scoring import score_tricks

HISTORY_COLUMNS = [
    "round_number", "cards", "player_id", "name", "predicted", "taken", "difference", "points"
]


def score_history(game: Game) -> pd.DataFrame:
    records = []
    for number, (cards, entry) in enumerate(zip(game.schedule, game.rounds), start=1):
        for player in game.players:
            predicted = entry.predictions[player.id]
            taken = entry.tricks[player.id]
            points = score_tricks(predicted, taken, game.settings.points_per_trick, game.settings.bonus)
            records.append((number, cards, player.id, player.name, predicted, taken, taken - predicted, points))
    history = pd.DataFrame.from_records(records, columns=HISTORY_COLUMNS)
    history["points"] = history["points"].astype("int64")
    history["total"] = history.groupby("player_id", sort=False)["points"].cumsum()
    return history


def standings(game: Game, history: pd.DataFrame) -> pd.DataFrame:
    totals = history.groupby("player_id", sort=False)["points"].sum()
    ranking = pd.DataFrame(
        [(player.id, player.name, player.color, int(totals.get(player.id, 0))) for player in game.players],
        columns=["player_id", "name", "color", "total"],
    )
    ranking["rank"] = ranking["total"].rank(method="min", ascending=False).astype(int)
    return ranking.sort_values("rank", kind="stable")


def export_scores(history: pd.DataFrame) -> bytes:
    columns = {
        "round_number": "Ronde",
        "cards": "Kaarten",
        "name": "Speler",
        "predicted": "Voorspeld",
        "taken": "Behaald",
        "difference": "Verschil",
        "points": "Rondescore",
        "total": "Totaalscore",
    }
    return history[list(columns)].rename(columns=columns).to_csv(
        index=False, sep=";", lineterminator="\n"
    ).encode("utf-8-sig")


def score_table(game: Game, history: pd.DataFrame, ranking: pd.DataFrame) -> str:
    totals = ranking.set_index("player_id")["total"].to_dict()
    leaders = set(ranking.loc[ranking["rank"] == 1, "player_id"]) if game.rounds else set()
    headers = ['<th scope="col">Ronde</th>', '<th scope="col">Kaarten</th>']
    scores = ['<th scope="row">Totaalscore</th>', '<td aria-hidden="true">–</td>']
    for player in game.players:
        name = escape(player.name)
        headers.append(f'<th scope="col"><span class="player-dot" style="--player: {player.color}"></span>{name}</th>')
        highlight = ' class="leader-cell"' if player.id in leaders else ""
        scores.append(f"<td{highlight}>{totals[player.id]}</td>")

    rows = []
    for number, items in history.groupby("round_number", sort=False):
        cells = [f'<th scope="row">{number}</th>', f'<td>{items["cards"].iloc[0]}</td>']
        for item in items.itertuples(index=False):
            status = "exact" if item.difference == 0 else "over" if item.difference > 0 else "under"
            difference = f"{item.difference:+}" if item.difference else "0"
            details = f"Voorspeld: {item.predicted} · Behaald: {item.taken}"
            cells.append(
                f'<td class="status-{status}" title="{details}" tabindex="0">'
                f'<strong>{item.points}</strong> <small>({difference})</small></td>'
            )
        rows.append(f"<tr>{''.join(cells)}</tr>")

    return (
        '<div class="score-scroll" role="region" aria-label="Scoretabel" tabindex="0">'
        '<table class="score-table" aria-label="Scores per ronde">'
        f'<thead><tr>{"".join(headers)}</tr><tr class="score-total">{"".join(scores)}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def score_figure(game: Game, history: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    for player in game.players:
        rows = history.loc[history["player_id"] == player.id]
        figure.add_scatter(
            name=escape(player.name),
            uid=player.id,
            x=[0, *rows["round_number"]],
            y=[0, *rows["total"]],
            customdata=[(0, 0), *zip(rows["points"], rows["cards"])],
            mode="lines+markers",
            marker={"size": 7, "color": player.color},
            line={"width": 2.5, "color": player.color},
            hovertemplate=(
                "Ronde %{x}<br>Kaarten: %{customdata[1]}"
                "<br>Rondescore: %{customdata[0]}<br>Totaalscore: %{y}<extra>%{fullData.name}</extra>"
            ),
        )
    figure.update_layout(
        height=400,
        margin={"l": 8, "r": 16, "t": 12, "b": 8},
        legend={"orientation": "h", "y": -0.22, "title": {"text": "Spelers"}},
        xaxis={"title": "Ronde", "tickmode": "linear", "dtick": 1 if len(game.rounds) < 14 else 2},
        yaxis={"title": "Cumulatieve score", "rangemode": "tozero", "tickformat": ",d"},
        uirevision=game.id,
    )
    return figure
