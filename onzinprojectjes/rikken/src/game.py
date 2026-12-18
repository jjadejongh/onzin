from dataclasses import dataclass, field, replace
from uuid import uuid4

import pandas as pd

from .players import Player, default_players, named_players
from .scoring import (
    FORCED, SUITS, RoundEntry, Settings, score_round, validate_bid, validate_play,
)


@dataclass
class Game:
    id: str = field(default_factory=lambda: uuid4().hex)
    revision: int = 0
    players: list[Player] = field(default_factory=default_players)
    first_dealer: int = 3
    settings: Settings = field(default_factory=Settings)
    status: str = "setup"
    rounds: list[RoundEntry] = field(default_factory=list)
    step: str = "bid"
    draft: RoundEntry = field(default_factory=RoundEntry)

    @property
    def round_number(self) -> int:
        return len(self.rounds) + 1

    @property
    def finished(self) -> bool:
        return self.status in ("target", "manual")

    @property
    def names(self) -> dict[str, str]:
        return {player.id: player.name for player in self.players}

    def bidding_order(self, number: int) -> list[str]:
        # The seat after the dealer starts. The dealer is always last.
        first = (self.first_dealer + number) % 4
        return [p.id for p in self.players[first:] + self.players[:first]]


def configure(game: Game, names: list[str], first_dealer: int, settings: Settings) -> None:
    if game.status != "setup":
        raise ValueError("De zitvolgorde en spelregels staan vast zodra het spel begint.")
    if first_dealer not in range(4):
        raise ValueError("Kies de eerste deler.")
    stakes = (settings.base_points, settings.points_per_trick, settings.pieken_points, settings.misere_points)
    if any(type(n) is not int or n < 0 for n in stakes) or type(settings.goal) is not int or settings.goal < 1:
        raise ValueError("Gebruik hele, niet-negatieve punten en een doelscore van minstens 1.")
    game.players = named_players(game.players, names)
    game.first_dealer = first_dealer
    game.settings = settings


def rename_player(game: Game, player_id: str, name: str) -> None:
    names = [name if p.id == player_id else p.name for p in game.players]
    game.players = named_players(game.players, names)


def start_game(game: Game) -> None:
    configure(game, list(game.names.values()), game.first_dealer, game.settings)
    game.status = "active"


def new_game(game: Game) -> None:
    game.id = uuid4().hex
    game.status = "setup"
    game.rounds.clear()
    game.step = "bid"
    game.draft = RoundEntry()


def require_active(game: Game) -> None:
    if game.status != "active":
        raise ValueError("Er is geen actieve ronde.")


def end_game(game: Game) -> None:
    require_active(game)
    game.status = "manual"
    game.draft = RoundEntry()
    game.step = "bid"


def with_bid(entry: RoundEntry, bid: str | None, bidder: str | None, dealer: str) -> RoundEntry:
    """Apply automatic choices and clear fields that no longer fit the bid."""
    if bid == FORCED:
        bidder = dealer
    updated = replace(entry, bid=bid, bidder=bidder)
    if updated.solo:
        return replace(updated, trump=None, ace=None, partner=None)
    if updated.better:
        updated = replace(updated, trump="hearts", ace=None if entry.ace == "hearts" else entry.ace)
    if updated.partner == bidder:
        updated = replace(updated, partner=None)
    return updated


def set_draft(game: Game, entry: RoundEntry) -> None:
    require_active(game)
    game.draft = entry


def advance(game: Game) -> None:
    require_active(game)
    order = game.bidding_order(game.round_number)
    if game.step == "bid":
        validate_bid(game.draft, order)
        game.step = "play"
    elif game.step == "play":
        validate_play(game.draft, order)
        game.step = "result"
    else:
        raise ValueError("Sla de ronde op om verder te spelen.")


def go_back(game: Game) -> None:
    require_active(game)
    if game.step == "bid":
        raise ValueError("Dit is de eerste stap.")
    game.step = "bid" if game.step == "play" else "play"


def finish_round(game: Game) -> None:
    require_active(game)
    if game.step != "result":
        raise ValueError("Doorloop eerst het bieden en spelen.")
    score_round(game.draft, game.settings, game.bidding_order(game.round_number))
    game.rounds.append(game.draft)
    game.step = "bid"
    game.draft = RoundEntry()
    update_status(game)


def correct_round(game: Game, number: int, entry: RoundEntry) -> None:
    if not 1 <= number <= len(game.rounds):
        raise ValueError("Kies een gespeelde ronde.")
    score_round(entry, game.settings, game.bidding_order(number))
    game.rounds[number - 1] = entry
    update_status(game)


def reopen_round(game: Game) -> None:
    if not game.rounds:
        raise ValueError("Er zijn nog geen gespeelde rondes.")
    game.draft = game.rounds.pop()
    game.step = "result"
    game.status = "active"


def score_history(game: Game) -> pd.DataFrame:
    """Derive one row per seat and round from the saved inputs."""
    columns = [
        "number", "player_id", "name", "role", "dealer", "bidder", "bid", "trump", "ace",
        "king", "partner", "target", "tricks", "difference", "outcome", "points",
    ]
    records = []
    names = game.names
    for number, entry in enumerate(game.rounds, 1):
        order = game.bidding_order(number)
        result = score_round(entry, game.settings, order)
        details = (
            names[order[-1]], names[entry.bidder], entry.bid, SUITS.get(entry.trump, ""),
            f"{SUITS[entry.ace]} aas" if entry.ace else "",
            f"{SUITS[entry.king]} koning" if entry.king else "", names.get(entry.partner, ""),
            entry.target, entry.tricks, result.difference, "Gewonnen" if result.won else "Verloren",
        )
        for player in game.players:
            records.append((
                number, player.id, player.name, result.roles[player.id], *details, result.points[player.id],
            ))
    history = pd.DataFrame.from_records(records, columns=columns)
    history["difference"] = history["difference"].astype("Int64")
    history["points"] = history["points"].astype("int64")
    history["total"] = history.groupby("player_id", sort=False)["points"].cumsum()
    return history


def standings(game: Game, history: pd.DataFrame) -> pd.DataFrame:
    totals = history.groupby("player_id", sort=False)["total"].last()
    ranking = pd.DataFrame([
        {"player_id": p.id, "name": p.name, "color": p.color, "total": int(totals.get(p.id, 0))}
        for p in game.players
    ])
    ranking["rank"] = ranking["total"].rank(method="min", ascending=False).astype(int)
    return ranking.sort_values("rank", kind="stable")


def update_status(game: Game) -> None:
    if game.status != "manual":
        leader = standings(game, score_history(game)).iloc[0]
        game.status = "target" if leader["total"] >= game.settings.goal else "active"
