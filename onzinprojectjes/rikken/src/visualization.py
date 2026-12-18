from html import escape

import pandas as pd
import plotly.graph_objects as go

from .game import Game
from .scoring import TROELA


def export_scores(history: pd.DataFrame) -> bytes:
    columns = {
        "number": "Ronde", "name": "Speler", "role": "Rol", "dealer": "Deler",
        "bidder": "Winnende bieder", "bid": "Winnend bod", "trump": "Troef",
        "ace": "Gevraagde aas", "partner": "Maatje", "target": "Geboden slagen",
        "tricks": "Behaalde slagen", "difference": "Over- of onderslagen",
        "outcome": "Resultaat", "points": "Rondescore", "total": "Totaalscore",
    }
    if history["bid"].isin(TROELA).any():
        columns.update({
            "bidder": "Bieder of troelaspeler", "bid": "Spel", "ace": "Gevraagde of vierde aas",
            "king": "Gekozen koning", "target": "Doel in slagen",
        })
    return history[list(columns)].rename(columns=columns).to_csv(
        index=False, sep=";", lineterminator="\n",
    ).encode("utf-8-sig")


def format_difference(difference: int) -> str:
    if difference == 0:
        return "precies gehaald"
    kind = "over" if difference > 0 else "onder"
    suffix = "slag" if abs(difference) == 1 else "slagen"
    return f"{abs(difference)} {kind}{suffix}"


def score_text(points: int) -> str:
    return f"+{points}" if points > 0 else str(points)


def score_class(points: int) -> str:
    if points == 0:
        return "neutral"
    return "positive" if points > 0 else "negative"


def player_label(name: str, color: str) -> str:
    return f'<span class="player-dot" style="--player:{color}"></span>{escape(name)}'


def score_table(game: Game, history: pd.DataFrame, ranking: pd.DataFrame) -> str:
    totals = ranking.set_index("player_id")["total"].to_dict()
    highest = max(totals.values())
    headers = ['<th scope="col">Ronde</th>']
    scores = ['<th scope="row">Totaal</th>']
    for player in game.players:
        headers.append(f'<th scope="col">{player_label(player.name, player.color)}</th>')
        total = totals[player.id]
        style = "leader-cell" if game.rounds and total == highest else score_class(total)
        scores.append(f'<td class="{style}">{total}</td>')
    headers.extend(f'<th scope="col">{title}</th>' for title in (
        "Spel en speler", "Resultaat", "Deler", "Troef", "Partnerkaart", "Maatje",
    ))
    scores.append('<td colspan="6"></td>')

    rows = []
    for number, group in history.groupby("number", sort=False):
        entry = group.iloc[0]
        cells = [f'<th scope="row">{number}</th>']
        for row in group.itertuples(index=False):
            cells.append(
                f'<td class="{score_class(row.points)}" title="{row.role}">'
                f'<strong>{score_text(row.points)}</strong></td>'
            )
        tricks = entry["tricks"]
        details = f"{tricks} {'slag' if tricks == 1 else 'slagen'}"
        if pd.notna(entry["difference"]):
            details += f' · {format_difference(entry["difference"])}'
        cells.append(f'<td>{escape(entry["bid"])}<small>{escape(entry["bidder"])}</small></td>')
        cells.append(f'<td>{entry["outcome"]}<small>{details}</small></td>')
        for value in (entry["dealer"], entry["trump"], entry["ace"] or entry["king"], entry["partner"]):
            cells.append(f'<td>{escape(value) or "–"}</td>')
        rows.append(f"<tr>{''.join(cells)}</tr>")
    return (
        '<div class="score-scroll" role="region" aria-label="Scoretabel" tabindex="0">'
        '<table class="score-table" aria-label="Scores en biedingen per ronde">'
        f'<thead><tr>{"".join(headers)}</tr><tr class="score-total">{"".join(scores)}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def score_figure(game: Game, history: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    for player in game.players:
        rows = history.loc[history["player_id"] == player.id]
        figure.add_scatter(
            name=escape(player.name), uid=player.id,
            x=[0, *rows["number"]], y=[0, *rows["total"]],
            customdata=[("Start", 0), *zip(rows["bid"], rows["points"])],
            mode="lines+markers",
            marker={"size": 7, "color": player.color},
            line={"width": 2.5, "color": player.color},
            hovertemplate=(
                "Ronde %{x} · %{customdata[0]}<br>Rondescore: %{customdata[1]}"
                "<br>Totaalscore: %{y}<extra>%{fullData.name}</extra>"
            ),
        )
    figure.add_hline(
        y=game.settings.goal, line_dash="dot", line_color="#B99545",
        annotation_text=f"Doel {game.settings.goal}", annotation_position="top left",
    )
    figure.update_layout(
        height=360, margin={"l": 8, "r": 16, "t": 28, "b": 8},
        legend={"orientation": "h", "y": -0.23},
        xaxis={"title": "Ronde", "tick0": 0, "dtick": max(1, (len(game.rounds) + 10) // 11)},
        yaxis={"title": "Totaalscore", "rangemode": "tozero"},
        uirevision=game.id,
    )
    return figure
