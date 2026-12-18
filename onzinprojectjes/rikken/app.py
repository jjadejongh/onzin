from copy import deepcopy
from dataclasses import replace
from html import escape
from pathlib import Path

import streamlit as st

from src.game import (
    Game, advance, configure, correct_round, end_game, finish_round, go_back,
    new_game, reopen_round, rename_player, score_history, set_draft, standings,
    start_game, with_bid,
)
from src.scoring import (
    FORCED, PIEKEN, SUITS, TARGETS, TRICKS, TROELA, TROELA_FOUR, RoundEntry, Settings, score_round,
)
from src.storage import StaleStateError, load_game, save_game
from src.visualization import (
    export_scores, format_difference, player_label, score_class, score_figure, score_table, score_text,
)

st.set_page_config(page_title="Rikken", page_icon="♥️", layout="wide", initial_sidebar_state="auto")


def ui_key(name: str) -> str:
    return f"{name}-{st.session_state.game.id}-{st.session_state.get('epoch', 0)}"


def change(game: Game, action, *args, rerun: bool = True) -> Game:
    """Keep edits out of session state until the corresponding write succeeds."""
    updated = deepcopy(game)
    try:
        action(updated, *args)
        if updated != game:
            save_game(updated)
            st.session_state.game = updated
    except StaleStateError:
        del st.session_state.game
        st.session_state.epoch = st.session_state.get("epoch", 0) + 1
        st.session_state.notice = "Een ander venster heeft het spel aangepast. De nieuwste stand is geladen."
        st.rerun()
    except ValueError as error:
        st.error(str(error))
        st.stop()
    except OSError:
        st.error("Opslaan is mislukt. Controleer of je in de map data kunt schrijven.")
        st.stop()
    if rerun:
        st.session_state.epoch = st.session_state.get("epoch", 0) + 1
        st.rerun()
    return updated


def settings_inputs(settings: Settings) -> Settings:
    def amount(label, value, minimum=0):
        return st.number_input(label, min_value=minimum, value=value, step=1, key=ui_key(label))

    return Settings(
        base_points=amount("Basispunten", settings.base_points),
        points_per_trick=amount("Punten per over- of onderslag", settings.points_per_trick),
        pieken_points=amount("Pieken per tegenstander", settings.pieken_points),
        misere_points=amount("Misère per tegenstander", settings.misere_points),
        goal=amount("Doelscore", settings.goal, 1),
        exempt_partner=st.checkbox(
            "Maatje krijgt geen minpunten bij verlies", value=settings.exempt_partner,
            help="Standaard betaalt het maatje mee. Vink dit aan om de rikker of troelaspeler beide tegenstanders elk het volledige bedrag te laten betalen.",
            key=ui_key("exempt-partner"),
        ),
        exempt_opponents=st.checkbox(
            "Tegenstanders krijgen geen minpunten bij verlies", value=settings.exempt_opponents,
            key=ui_key("exempt-opponents"),
        ),
    )


@st.dialog("Bevestigen")
def confirm_action(game: Game, title: str, message: str, action) -> None:
    st.write(message)
    if st.button(title, type="primary", key="confirm-action", width="stretch"):
        change(game, action)
    if st.button("Annuleren", width="stretch"):
        st.rerun()


def render_sidebar(game: Game) -> Game:
    if game.status == "setup":
        st.subheader("Zitvolgorde")
        st.caption("Vul de namen in de volgorde aan tafel in.")
        names = [
            st.text_input(f"Stoel {seat}", value=p.name, key=ui_key(p.id))
            for seat, p in enumerate(game.players, 1)
        ]
        dealer = st.selectbox(
            "Eerste deler", range(4), index=game.first_dealer, key=ui_key("first-dealer"),
            format_func=lambda seat: names[seat] or f"Stoel {seat + 1}",
        )
        with st.expander("Spelinstellingen", expanded=True):
            settings = settings_inputs(game.settings)
        if names != list(game.names.values()) or dealer != game.first_dealer or settings != game.settings:
            game = change(game, configure, names, dealer, settings, rerun=False)
        return game

    st.subheader("Aan tafel")
    for seat, player in enumerate(game.players, 1):
        st.html(f'<div class="seat">{seat} {player_label(player.name, player.color)}</div>')
    with st.expander("Naam wijzigen"):
        player_id = st.selectbox("Speler", list(game.names), format_func=game.names.get, key=ui_key("rename"))
        with st.form(ui_key(f"rename-{player_id}")):
            name = st.text_input("Spelersnaam", value=game.names[player_id])
            if st.form_submit_button("Naam opslaan", width="stretch"):
                change(game, rename_player, player_id, name)
    with st.expander("Spelinstellingen"):
        rules = game.settings
        st.text(f"Eerste deler · {game.players[game.first_dealer].name}")
        st.text(f"Doelscore · {rules.goal}\nBasis · {rules.base_points}\nPer over- of onderslag · {rules.points_per_trick}")
        st.text(f"Pieken · {rules.pieken_points} per speler\nMisère · {rules.misere_points} per speler")
        st.caption("Bij verlies betaalt de rikker of troelaspeler 2× de inzet. Het maatje betaalt niets."
                   if rules.exempt_partner else "Bij verlies betalen beide spelers van het duo elk 1× de inzet.")
        st.caption("Verliezende tegenstanders krijgen 0 punten." if rules.exempt_opponents
                   else "Verliezende tegenstanders krijgen minpunten.")
    st.divider()
    st.subheader("Spelbeheer")
    if game.rounds and st.button("Laatste ronde heropenen", width="stretch"):
        confirm_action(game, "Ronde heropenen", "De laatste ronde gaat terug naar Resultaat. "
                       "Deze invoer vervangt de huidige conceptronde.", reopen_round)
    if not game.finished and st.button("Spel beëindigen", width="stretch"):
        confirm_action(game, "Spel beëindigen", "Alleen opgeslagen rondes tellen mee. "
                       "De huidige conceptronde vervalt.", end_game)
    if st.button("Nieuw spel starten", width="stretch"):
        confirm_action(game, "Nieuw spel starten", "Alle rondes en de conceptinvoer worden gewist. "
                       "Je kunt de huidige spelers en instellingen opnieuw gebruiken.", new_game)
    return game


def render_dashboard(game: Game, ranking) -> None:
    number = game.round_number
    if game.finished and game.rounds:
        number -= 1
    order = game.bidding_order(number)
    names = game.names
    entry = game.rounds[-1] if game.finished and game.rounds else game.draft
    metrics = [
        ("Rondes gespeeld" if game.finished else "Ronde", len(game.rounds) if game.finished else number),
        ("Laatste deler" if game.finished else "Deler", names[order[-1]]),
        ("Rondetype", entry.bid) if entry.troela else ("Eerste bieder", names[order[0]]),
        ("Doelscore", f"{game.settings.goal} pt"),
    ]
    cards = "".join(
        f'<div class="game-kpi"><small>{label}</small><strong>{escape(str(value))}</strong></div>'
        for label, value in metrics
    )
    st.html(f'<div class="game-kpis">{cards}</div>')
    if game.finished:
        winners = ranking.loc[ranking["rank"] == 1, "name"].tolist()
        label = "Winnaar" if len(winners) == 1 else "Gedeelde winst"
        st.html(f'<div class="winner">{label} · <strong>{escape(", ".join(winners))}</strong>'
                f' · {ranking.iloc[0]["total"]} punten</div>')
        if game.rounds and not entry.troela:
            order_text = " → ".join(escape(names[player_id]) for player_id in order)
            st.html(f"<small>Biedvolgorde laatste ronde · {order_text}</small>")
    if game.status != "setup":
        st.markdown("**Definitieve ranglijst**" if game.finished else "**Ranglijst**")
        rows = "".join(
            f'<div class="standing"><span class="rank">{row.rank}.</span>'
            f'<span>{player_label(row.name, row.color)}</span><strong>{row.total} pt</strong></div>'
            for row in ranking.itertuples(index=False)
        )
        st.html(f'<div class="standings">{rows}</div>')


def render_order(game: Game, number: int) -> None:
    if game.draft.troela:
        st.markdown("**Troela zonder biedronde**")
        if game.draft.bid == TROELA_FOUR:
            st.write("De speler met vier azen kiest een koning. Wie die koning heeft, is het maatje.")
        else:
            st.write("Wie de vierde aas heeft, is het maatje en noemt meteen de kleur van die aas.")
        st.caption(f"Het maatje kiest de troef. Samen moeten jullie minstens {game.draft.target} slagen halen.")
        return
    players = {p.id: p for p in game.players}
    rows = []
    for index, player_id in enumerate(game.bidding_order(number)):
        player = players[player_id]
        label = {0: "Biedt als eerste", 3: "Deler"}.get(index, "")
        rows.append(
            f'<li><span class="rank">{index + 1}.</span><span>{player_label(player.name, player.color)}</span>'
            f'<small>{label}</small></li>'
        )
    st.markdown("**Biedvolgorde**")
    st.html(f'<ol class="order">{"".join(rows)}</ol>')


def choice(label, options, value, key, *, format_func=str, disabled=False):
    options = list(options)
    return st.selectbox(
        label, options, index=options.index(value) if value in options else None,
        format_func=format_func, key=ui_key(key), disabled=disabled, placeholder="Maak een keuze",
    )


def round_type(entry: RoundEntry, prefix: str) -> RoundEntry:
    options = ["Bieden", *TROELA]
    current = entry.bid if entry.troela else "Bieden"
    selected = st.radio(
        "Rondetype", options, index=options.index(current), horizontal=True, key=ui_key(f"{prefix}-type"),
    )
    if selected == current:
        return entry
    return RoundEntry(bid=selected if selected in TROELA else None, tricks=entry.tricks)


def troela_inputs(game: Game, entry: RoundEntry, prefix: str) -> RoundEntry:
    four = entry.bid == TROELA_FOUR
    names = game.names
    holder = choice(
        "Wie heeft de vier azen?" if four else "Wie heeft drie azen?",
        names, entry.bidder, f"{prefix}-holder", format_func=names.get,
    )
    card = "koning" if four else "aas"
    suit = choice(
        "Gekozen koning" if four else "Vierde aas", SUITS, entry.partner_suit, f"{prefix}-{card}",
        format_func=lambda value: f"{SUITS[value]} {card}",
    )
    partner = choice(
        "Wie heeft de gekozen koning?" if four else "Wie heeft de vierde aas?",
        [pid for pid in names if pid != holder], entry.partner, f"{prefix}-owner-{holder}",
        format_func=names.get, disabled=holder is None,
    )
    return replace(
        entry, bidder=holder, partner=partner, ace=None if four else suit, king=suit if four else None,
        trump=entry.trump if entry.trump != suit else None,
    )


def players_ready(entry: RoundEntry) -> bool:
    if entry.troela:
        return bool(entry.bidder and entry.partner and entry.partner_suit)
    return bool(entry.bid and entry.bidder)


def bid_inputs(game: Game, number: int, entry: RoundEntry, prefix: str) -> RoundEntry:
    if entry.troela:
        return troela_inputs(game, entry, prefix)
    order = game.bidding_order(number)
    bid = choice("Winnend bod", TARGETS, entry.bid, f"{prefix}-bid")
    forced = bid == FORCED
    bidder = choice(
        "Winnende bieder", order, order[-1] if forced else entry.bidder,
        f"{prefix}-bidder-{forced}", format_func=game.names.get, disabled=forced,
    )
    if forced:
        st.caption("Na drie keer passen speelt de deler verplicht voor zeven slagen.")
    return with_bid(entry, bid, bidder, order[-1])


def play_inputs(game: Game, entry: RoundEntry, prefix: str) -> RoundEntry:
    if entry.troela:
        suits = [suit for suit in SUITS if suit != entry.partner_suit]
        trump = choice(
            f"Troef gekozen door {game.names[entry.partner]}", suits, entry.trump,
            f"{prefix}-troela-trump-{entry.partner_suit}", format_func=SUITS.get,
        )
        return replace(entry, trump=trump)
    if entry.solo:
        st.caption("Speel alleen en zonder troef. Haal precies één slag." if entry.bid == PIEKEN
                   else "Speel alleen en zonder troef. Haal geen enkele slag.")
        return entry
    st.caption(f"De rikker en het maatje moeten samen minstens {entry.target} slagen halen.")
    trump = choice(
        "Troef", SUITS, entry.trump, f"{prefix}-trump-{entry.better}",
        format_func=SUITS.get, disabled=entry.better,
    )
    suits = [suit for suit in SUITS if suit != trump]
    ace = choice(
        "Gevraagde aas", suits, entry.ace, f"{prefix}-ace-{trump}",
        format_func=lambda suit: f"{SUITS[suit]} aas", disabled=trump is None,
    )
    return replace(entry, trump=trump, ace=ace)


def result_inputs(game: Game, entry: RoundEntry, prefix: str) -> RoundEntry:
    if not entry.solo and not entry.troela:
        partners = [p.id for p in game.players if p.id != entry.bidder]
        partner = choice(
            "Maatje", partners, entry.partner, f"{prefix}-partner-{entry.bidder}", format_func=game.names.get,
        )
        entry = replace(entry, partner=partner)
    label = "Slagen van de bieder" if entry.solo else "Slagen van de rikker en het maatje samen"
    if entry.troela:
        label = "Slagen van de troelaspeler en het maatje samen"
    tricks = st.number_input(
        label, min_value=0, max_value=TRICKS, value=entry.tricks, step=1,
        placeholder="0 t/m 13", key=ui_key(f"{prefix}-tricks"),
    )
    return replace(entry, tricks=tricks)


def preview(game: Game, number: int, entry: RoundEntry) -> bool:
    if entry.tricks is None or (not entry.solo and not entry.partner):
        return False
    result = score_round(entry, game.settings, game.bidding_order(number))
    subject = "Troela" if entry.troela else "Bod"
    summary = f"{subject} gehaald" if result.won else f"{subject} verloren"
    if not entry.solo:
        other = TRICKS - entry.tricks
        summary += f" · {format_difference(result.difference)} · Tegenstanders {other} {'slag' if other == 1 else 'slagen'}"
    st.markdown(f"**{summary}**")
    rows = []
    for player in game.players:
        points = result.points[player.id]
        rows.append(
            f'<div class="standing {score_class(points)}"><span>{player_label(player.name, player.color)}'
            f'<small>{result.roles[player.id]}</small></span><strong>{score_text(points)}</strong></div>'
        )
    st.html(f'<div class="preview">{"".join(rows)}</div>')
    return True


def render_round(game: Game) -> Game:
    number = game.round_number
    entry = game.draft
    prefix = f"round-{number}"
    with st.container(border=True):
        if game.status == "active" and game.step == "bid":
            selected = round_type(entry, prefix)
            if selected != entry:
                change(game, set_draft, selected)
        left, right = st.columns([1, 1.65], gap="large")
        with left:
            render_order(game, number)
        with right:
            if game.status == "setup":
                st.subheader("Klaar om te spelen?")
                st.write("Controleer de zitvolgorde, de eerste deler en de spelregels in de zijbalk.")
                if st.button("Spel starten", type="primary", width="stretch"):
                    change(game, start_game)
                return game

            steps = {"bid": "Maatje" if entry.troela else "Bieden", "play": "Spelen", "result": "Resultaat"}
            labels = "".join(
                f'<span class="{"current" if step == game.step else ""}">{index}. {label}</span>'
                for index, (step, label) in enumerate(steps.items(), 1)
            )
            st.html(f'<div class="steps">{labels}</div>')
            if game.step != "bid":
                st.html(f'<div class="contract"><strong>{escape(game.names[entry.bidder])}</strong> · {entry.bid}</div>')
                if entry.troela:
                    card = "koning" if entry.king else "aas"
                    st.text(f"Maatje · {game.names[entry.partner]} met {SUITS[entry.partner_suit]} {card}")
            if game.step == "bid":
                entry = bid_inputs(game, number, entry, prefix)
                ready = players_ready(entry)
                button = "Maatje bevestigen" if entry.troela else "Bod bevestigen"
            elif game.step == "play":
                entry = play_inputs(game, entry, prefix)
                ready = entry.solo or bool(entry.trump and entry.partner_suit)
                button = "Spel gespeeld"
            else:
                if entry.troela:
                    st.text(f"Troef · {SUITS[entry.trump]} gekozen door {game.names[entry.partner]}")
                elif not entry.solo:
                    st.caption(f"Troef · {SUITS[entry.trump]}   |   Gevraagd · {SUITS[entry.ace]} aas")
                entry = result_inputs(game, entry, prefix)
                ready = preview(game, number, entry)
                button = "Ronde opslaan"
            if entry != game.draft:
                game = change(game, set_draft, entry, rerun=False)
            if st.button(button, type="primary", disabled=not ready, width="stretch"):
                change(game, finish_round if game.step == "result" else advance)
            if game.step != "bid" and st.button("Terug", width="stretch"):
                change(game, go_back)
    return game


def render_correction(game: Game) -> None:
    with st.expander("Gespeelde ronde corrigeren"):
        number = choice(
            "Gespeelde ronde", range(1, game.round_number), None, "correction",
            format_func=lambda n: f"Ronde {n} · {game.rounds[n - 1].bid}",
        )
        if number is None:
            return
        prefix = f"correct-{number}"
        st.text(f"Deler · {game.names[game.bidding_order(number)[-1]]}")
        entry = round_type(game.rounds[number - 1], prefix)
        entry = bid_inputs(game, number, entry, prefix)
        if not players_ready(entry):
            return
        entry = play_inputs(game, entry, prefix)
        entry = result_inputs(game, entry, prefix)
        ready = entry.solo or bool(entry.trump and entry.partner_suit)
        if ready:
            ready = preview(game, number, entry)
        if st.button("Correctie opslaan", type="primary", disabled=not ready):
            change(game, correct_round, number, entry)


def main() -> None:
    if "game" not in st.session_state:
        try:
            st.session_state.game = load_game()
        except (OSError, ValueError):
            st.error("Het spel kon niet worden geladen. Controleer data/game_state.json.")
            st.stop()
    st.html(Path(__file__).parent / ".streamlit" / "style.css")
    st.html("""
        <div class="rikken-hero">
            <div><h1>Rikken</h1><p>Vier spelers · Dertien slagen</p></div>
            <div class="hero-cards" aria-hidden="true"><span>♣</span><span>♥</span></div>
        </div>
    """)
    if notice := st.session_state.pop("notice", None):
        st.info(notice)
    with st.sidebar:
        game = render_sidebar(st.session_state.game)
    history = score_history(game)
    ranking = standings(game, history)
    render_dashboard(game, ranking)
    if not game.finished:
        game = render_round(game)
    if game.status == "setup":
        return
    st.subheader("Scoretabel")
    theme = "theme-dark" if st.context.theme.type == "dark" else "theme-light"
    st.html(f'<div class="{theme}">{score_table(game, history, ranking)}</div>')
    if game.rounds:
        render_correction(game)
        st.download_button("Scores downloaden als CSV", export_scores(history), "rikken-scores.csv", "text/csv")
    st.subheader("Scoreverloop")
    st.plotly_chart(
        score_figure(game, history), key=f"chart-{game.id}", config={"displayModeBar": False},
    )


if __name__ == "__main__":
    main()
