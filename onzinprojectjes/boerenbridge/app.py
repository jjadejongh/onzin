from copy import deepcopy
from html import escape
from pathlib import Path

import streamlit as st

from src.game import (
    DECK_SIZE,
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
    save_draft,
    start_game,
    undo_round,
    unlock_predictions,
    update_settings,
)
from src.storage import StaleStateError, load_game, save_game
from src.visualization import export_scores, score_figure, score_history, score_table, standings

MODE_NAMES = {UP: "Trapje op", UP_DOWN: "Trapje op en af"}

st.set_page_config(
    page_title="Boerenbridge",
    page_icon="♣️",
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={"Get Help": None, "Report a Bug": None, "About": None},
)


def ui_key(game: Game, name: str) -> str:
    return f"{name}-{game.id}-{st.session_state.get('view_epoch', 0)}"


def change_game(game: Game, action, *args, rerun: bool = True) -> Game | None:
    updated = deepcopy(game)
    try:
        action(updated, *args)
        if updated == game:
            return game
        updated.revision += 1
        save_game(updated, expected_revision=game.revision)
    except ValueError as error:
        st.error(str(error))
        return None
    except StaleStateError:
        st.session_state.pop("game")
        st.session_state["view_epoch"] = st.session_state.get("view_epoch", 0) + 1
        st.session_state["notice"] = "Het spel is bijgewerkt in een ander venster. De actuele stand is geladen."
        st.rerun()
    except OSError:
        st.error("Opslaan is mislukt. Controleer of de map data beschrijfbaar is en probeer opnieuw.")
        return None

    st.session_state["game"] = updated
    if rerun:
        st.rerun()
    return updated


def render_players(game: Game) -> None:
    st.subheader("Spelers")
    st.caption(f"{len(game.players)} van maximaal {DECK_SIZE} spelers")
    if game.started:
        st.caption("Start een nieuw spel om spelers toe te voegen of te verwijderen.")
    elif len(game.players) < DECK_SIZE:
        with st.form(ui_key(game, "add-player"), clear_on_submit=True):
            name = st.text_input("Naam van nieuwe speler", placeholder="Bijv. Sam")
            if st.form_submit_button("Speler toevoegen", width="stretch"):
                change_game(game, add_player, name)

    if game.players:
        with st.expander("Speler beheren"):
            names = {player.id: player.name for player in game.players}
            player_id = st.selectbox("Speler", list(names), format_func=names.__getitem__, key=ui_key(game, "player"))
            player = next(player for player in game.players if player.id == player_id)
            with st.form(ui_key(game, f"manage-{player_id}")):
                name = st.text_input("Spelersnaam", value=player.name)
                if st.form_submit_button("Naam opslaan", width="stretch"):
                    change_game(game, rename_player, player_id, name)
                if not game.started and st.form_submit_button("Speler verwijderen", width="stretch"):
                    change_game(game, remove_player, player_id)


def render_sidebar(game: Game) -> Game:
    with st.sidebar:
        render_players(game)
        st.divider()
        st.subheader("Spelinstellingen")
        player_count = len(game.players)
        limit = max_allowed_round(max(2, player_count))
        settings = game.settings
        max_cards = st.selectbox(
            "Maximaal aantal kaarten per speler",
            list(range(1, limit + 1)),
            index=settings.max_cards - 1,
            key=ui_key(game, f"max-cards-{limit}"),
            disabled=game.started,
        )
        if player_count >= 2:
            st.caption(f"Met {player_count} spelers zijn maximaal {limit} kaarten per speler mogelijk.")
        mode = st.radio(
            "Spelmodus", list(MODE_NAMES),
            index=list(MODE_NAMES).index(settings.mode),
            format_func=MODE_NAMES.__getitem__, key=ui_key(game, "mode"), disabled=game.started,
        )
        points = st.slider(
            "Punten per slag", 1, 5, settings.points_per_trick,
            key=ui_key(game, "points"), disabled=game.started,
        )
        bonus = st.number_input(
            "Bonus bij een juiste voorspelling", min_value=0, step=1,
            value=settings.bonus, key=ui_key(game, "bonus"), disabled=game.started,
        )
        forbid_total = st.checkbox(
            "Som van voorspellingen mag niet gelijk zijn aan het aantal kaarten",
            value=settings.forbid_exact_bid_total, key=ui_key(game, "forbid-total"), disabled=game.started,
        )
        if not game.started:
            selected = Settings(max_cards, mode, points, bonus, forbid_total)
            if selected != settings:
                game = change_game(game, update_settings, selected, rerun=False) or game

        st.divider()
        render_game_actions(game)
    return game


def render_game_actions(game: Game) -> None:
    st.subheader("Spelbeheer")
    if game.started:
        with st.expander("Nieuw spel starten"):
            st.caption("De voortgang wordt gewist. De spelers en instellingen blijven beschikbaar.")
            confirmed = st.checkbox("Ik wil de huidige voortgang wissen", key=ui_key(game, "reset-confirm"))
            if st.button("Nieuw spel bevestigen", key=ui_key(game, "reset"), disabled=not confirmed, width="stretch"):
                change_game(game, new_game)
    if game.rounds:
        with st.expander("Laatste ronde ongedaan maken"):
            st.caption("De laatste ronde wordt opnieuw geopend, met de eerder ingevoerde slagen.")
            if game.draft.predictions:
                st.caption("De invoer van de huidige ronde wordt daarbij vervangen.")
            if st.button("Laatste ronde terugdraaien", key=ui_key(game, "undo"), width="stretch"):
                change_game(game, undo_round)
    if not game.started:
        st.caption("Voeg spelers toe en start het spel op de hoofdpagina.")


def render_dashboard(game: Game, ranking) -> None:
    total_rounds = len(game.schedule)
    completed = len(game.rounds)
    leaders = ranking.loc[ranking["rank"] == 1, "name"].tolist() if completed else []
    leader_label = "Winnaar" if game.finished else "Leider"
    if len(leaders) > 1:
        leader_label = "Gedeelde winst" if game.finished else "Gedeelde leiding"
    round_label = "Afgerond" if game.finished else f"{completed + 1} / {total_rounds}" if game.started else "–"
    leader_value = " · ".join(leaders[:2]) if leaders else "–"
    if len(leaders) > 2:
        leader_value += f" +{len(leaders) - 2}"
    metrics = [
        ("Ronde", round_label),
        ("Kaarten per speler", str(game.current_cards or "–")),
        ("Rondes gespeeld", f"{completed} / {total_rounds}"),
        (leader_label, leader_value),
    ]
    cards = "".join(
        f'<div class="game-kpi"><small>{label}</small><strong>{escape(value)}</strong></div>'
        for label, value in metrics
    )
    st.html(f'<div class="game-kpis">{cards}</div>')
    if game.started:
        st.progress(completed / total_rounds)
    if leaders and game.finished:
        st.success(f"{leader_label}: {', '.join(leaders)} · {ranking.iloc[0]['total']} punten")

    if not ranking.empty:
        label = "Definitieve ranglijst" if game.finished else "Ranglijst"
        with st.expander(label, expanded=True):
            players = []
            for row in ranking.itertuples(index=False):
                position = f"{row.rank}." if completed else "–"
                players.append(
                    f'<div class="standing"><span class="standing-rank">{position}</span>'
                    f'<span class="player-dot" style="--player: {row.color}"></span>'
                    f'<span class="standing-name">{escape(row.name)}</span>'
                    f'<span class="standing-points">{row.total} pt</span></div>'
                )
            st.html(f'<div class="standings">{"".join(players)}</div>')


def round_inputs(game: Game, cards: int, defaults: dict[str, int], field: str, prefix: str) -> dict[str, int]:
    values = {}
    # Create one row at a time so keyboard order follows the roster.
    for offset in range(0, len(game.players), 3):
        columns = st.columns(3)
        for column, player in zip(columns, game.players[offset:offset + 3]):
            values[player.id] = column.number_input(
                f"{player.name} · {field}", min_value=0, max_value=cards, step=1,
                value=defaults.get(player.id, 0), key=ui_key(game, f"{prefix}-{player.id}"),
            )
    return values


def render_round(game: Game) -> Game:
    if not game.started:
        st.subheader("Spel starten")
        if len(game.players) < 2:
            st.info("Open de zijbalk linksboven en voeg minstens twee spelers toe.")
        else:
            st.caption(f"{len(game.players)} spelers · {MODE_NAMES[game.settings.mode]} · {len(game.schedule)} rondes")
        if st.button("Start spel", type="primary", key=ui_key(game, "start"), disabled=len(game.players) < 2):
            change_game(game, start_game)
        return game

    cards = game.current_cards
    if cards is None:
        return game
    number = len(game.rounds) + 1
    remaining = len(game.schedule) - number
    card_label = "kaart" if cards == 1 else "kaarten"
    st.subheader(f"Ronde {number} · {cards} {card_label} per speler")
    st.caption(f"Nog te spelen na deze ronde: {remaining}")

    with st.container(border=True):
        stage = "result" if game.predictions_locked else "prediction"
        if game.predictions_locked:
            st.markdown("**2. Behaalde slagen**")
            st.caption("Voorspellingen · " + " · ".join(
                f"{player.name}: {game.draft.predictions[player.id]}" for player in game.players
            ))
            values = round_inputs(game, cards, game.draft.tricks, "behaald", f"round-{number}-{stage}")
        else:
            st.markdown("**1. Voorspellingen**")
            values = round_inputs(game, cards, game.draft.predictions, "voorspeld", f"round-{number}-{stage}")

        saved = change_game(game, save_draft, values, rerun=False)
        total = sum(values.values())
        if game.predictions_locked:
            st.caption(f"Behaalde slagen: {total} van {cards}")
            if total != cards:
                st.info(f"Vul samen precies {cards} behaalde slagen in.")
            if st.button("Ronde opslaan", type="primary", key=ui_key(game, "finish"), disabled=total != cards or saved is None):
                change_game(saved, finish_round)
            if st.button("Voorspellingen aanpassen", key=ui_key(game, "back"), disabled=saved is None):
                change_game(saved, unlock_predictions)
        else:
            st.caption(f"Voorspelde slagen: {total} · Beschikbare slagen: {cards}")
            blocked = game.settings.forbid_exact_bid_total and total == cards
            if blocked:
                st.warning("Pas een voorspelling aan. Het totaal mag niet gelijk zijn aan het aantal beschikbare slagen.")
            if st.button("Voorspellingen bevestigen", type="primary", key=ui_key(game, "lock"), disabled=blocked or saved is None):
                change_game(saved, lock_predictions)
    return saved or game


def render_correction(game: Game) -> None:
    with st.expander("Gespeelde ronde corrigeren"):
        number = st.selectbox(
            "Gespeelde ronde", list(range(1, len(game.rounds) + 1)),
            format_func=lambda n: f"Ronde {n} · {game.schedule[n - 1]} kaart(en)",
            key=ui_key(game, "correction-selection"),
        )
        entry = game.rounds[number - 1]
        cards = game.schedule[number - 1]
        with st.form(ui_key(game, f"correct-{number}")):
            st.markdown("**Voorspelde slagen**")
            predictions = round_inputs(game, cards, entry.predictions, "voorspeld", f"correct-{number}-predicted")
            st.markdown("**Behaalde slagen**")
            tricks = round_inputs(game, cards, entry.tricks, "behaald", f"correct-{number}-taken")
            if st.form_submit_button("Correctie opslaan", type="primary"):
                change_game(game, correct_round, number, RoundEntry(predictions, tricks))


def main() -> None:
    if "game" not in st.session_state:
        try:
            st.session_state["game"] = load_game()
        except (OSError, ValueError):
            st.error("Het opgeslagen spel kon niet worden geladen. Controleer data/game_state.json.")
            st.stop()
    game = st.session_state["game"]
    st.html(Path(__file__).parent / ".streamlit" / "style.css")
    st.html("""
        <div class="bridge-hero">
            <div><h1>Boerenbridge</h1><p>Voorspel je slagen en houd de stand bij.</p></div>
            <div class="hero-cards" aria-hidden="true"><span>♣</span><span>♥</span></div>
        </div>
    """)
    if notice := st.session_state.pop("notice", None):
        st.info(notice)
    game = render_sidebar(game)
    history = score_history(game)
    ranking = standings(game, history)
    render_dashboard(game, ranking)
    game = render_round(game)

    st.subheader("Scoretabel")
    if game.players:
        theme = "theme-dark" if st.context.theme.type == "dark" else "theme-light"
        st.html(f'<div class="{theme}">{score_table(game, history, ranking)}</div>')
        if game.rounds:
            st.caption("Verschil tussen haakjes · 0 precies voorspeld · + overslag · − onderslag")
            render_correction(game)
            st.download_button("Scores downloaden als CSV", export_scores(history), "boerenbridge-scores.csv", "text/csv")
        else:
            st.caption("Na de eerste ronde verschijnen hier de rondescores.")
    else:
        st.caption("De tabel verschijnt zodra je spelers toevoegt.")

    st.subheader("Scoreverloop")
    if game.players:
        st.plotly_chart(
            score_figure(game, history), key=ui_key(game, "score-chart"),
            config={"displayModeBar": False},
        )
        st.caption("Klik op een spelersnaam in de legenda om de lijn te verbergen of terug te tonen.")
    else:
        st.caption("Elke speler begint op nul punten.")


if __name__ == "__main__":
    main()
