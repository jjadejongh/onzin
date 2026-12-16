from dataclasses import dataclass, field, replace
from uuid import uuid4

from .players import Player, create_player, validated_name

DECK_SIZE = 52
UP = "up"
UP_DOWN = "up_down"


@dataclass(frozen=True)
class Settings:
    max_cards: int = 5
    mode: str = UP_DOWN
    points_per_trick: int = 1
    bonus: int = 10
    forbid_exact_bid_total: bool = False


@dataclass
class RoundEntry:
    predictions: dict[str, int] = field(default_factory=dict)
    tricks: dict[str, int] = field(default_factory=dict)


@dataclass
class Game:
    id: str = field(default_factory=lambda: uuid4().hex)
    revision: int = 0
    players: list[Player] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    started: bool = False
    rounds: list[RoundEntry] = field(default_factory=list)
    draft: RoundEntry = field(default_factory=RoundEntry)
    predictions_locked: bool = False

    @property
    def schedule(self) -> list[int]:
        return round_schedule(self.settings.max_cards, self.settings.mode)

    @property
    def current_cards(self) -> int | None:
        if self.started and len(self.rounds) < len(self.schedule):
            return self.schedule[len(self.rounds)]
        return None

    @property
    def finished(self) -> bool:
        return self.started and self.current_cards is None

    def bidding_order(self, round_number: int) -> list[Player]:
        """Rotate the roster using the one-based round number."""
        first = (round_number - 1) % len(self.players)
        return self.players[first:] + self.players[:first]


def max_allowed_round(player_count: int) -> int:
    if not 2 <= player_count <= DECK_SIZE:
        raise ValueError("Een spel heeft 2 tot en met 52 spelers nodig.")
    return DECK_SIZE // player_count


def round_schedule(max_cards: int, mode: str) -> list[int]:
    if max_cards < 1:
        raise ValueError("Het maximum moet minstens één kaart zijn.")
    up = list(range(1, max_cards + 1))
    if mode == UP:
        return up
    if mode == UP_DOWN:
        return up + up[-2::-1]
    raise ValueError("Kies een geldige spelmodus.")


def require_setup(game: Game) -> None:
    if game.started:
        raise ValueError("Start een nieuw spel om spelers of spelregels te wijzigen.")


def add_player(game: Game, name: str) -> None:
    require_setup(game)
    if len(game.players) >= DECK_SIZE:
        raise ValueError("Er kunnen maximaal 52 spelers meedoen.")
    game.players.append(create_player(game.players, name))
    limit = max_allowed_round(max(2, len(game.players)))
    game.settings = replace(game.settings, max_cards=min(game.settings.max_cards, limit))


def remove_player(game: Game, player_id: str) -> None:
    require_setup(game)
    game.players = [player for player in game.players if player.id != player_id]


def rename_player(game: Game, player_id: str, name: str) -> None:
    name = validated_name(game.players, name, exclude=player_id)
    game.players = [
        replace(player, name=name) if player.id == player_id else player
        for player in game.players
    ]


def update_settings(game: Game, settings: Settings) -> None:
    require_setup(game)
    if not 1 <= settings.max_cards <= max_allowed_round(max(2, len(game.players))):
        raise ValueError("Het aantal kaarten past niet bij het aantal spelers.")
    if not 1 <= settings.points_per_trick <= 5 or settings.bonus < 0:
        raise ValueError("Kies 1 tot 5 punten per slag en een bonus van 0 of meer.")
    round_schedule(settings.max_cards, settings.mode)
    game.settings = settings


def start_game(game: Game) -> None:
    require_setup(game)
    max_allowed_round(len(game.players))
    update_settings(game, game.settings)
    game.started = True


def new_game(game: Game) -> None:
    game.id = uuid4().hex
    game.started = False
    game.rounds.clear()
    game.draft = RoundEntry()
    game.predictions_locked = False


def require_current_round(game: Game) -> int:
    cards = game.current_cards
    if cards is None:
        raise ValueError("Er is geen actieve ronde.")
    return cards


def validate_values(game: Game, values: dict[str, int], cards: int) -> None:
    if values.keys() != {player.id for player in game.players}:
        raise ValueError("Vul voor iedere speler het aantal slagen in.")
    if any(type(value) is not int or not 0 <= value <= cards for value in values.values()):
        raise ValueError(f"Vul een geheel aantal slagen van 0 tot en met {cards} in.")


def validate_predictions(game: Game, predictions: dict[str, int], cards: int) -> None:
    validate_values(game, predictions, cards)
    if game.settings.forbid_exact_bid_total and sum(predictions.values()) == cards:
        raise ValueError("De som van de voorspellingen mag niet gelijk zijn aan het aantal kaarten.")


def validate_entry(game: Game, entry: RoundEntry, cards: int) -> None:
    validate_predictions(game, entry.predictions, cards)
    validate_values(game, entry.tricks, cards)
    if sum(entry.tricks.values()) != cards:
        raise ValueError(f"De behaalde slagen moeten samen precies {cards} zijn.")


def save_draft(game: Game, values: dict[str, int]) -> None:
    validate_values(game, values, require_current_round(game))
    if game.predictions_locked:
        game.draft.tricks = values.copy()
    else:
        game.draft.predictions = values.copy()


def lock_predictions(game: Game) -> None:
    validate_predictions(game, game.draft.predictions, require_current_round(game))
    game.predictions_locked = True


def unlock_predictions(game: Game) -> None:
    require_current_round(game)
    game.predictions_locked = False


def finish_round(game: Game) -> None:
    cards = require_current_round(game)
    if not game.predictions_locked:
        raise ValueError("Bevestig eerst de voorspellingen.")
    validate_entry(game, game.draft, cards)
    game.rounds.append(game.draft)
    game.draft = RoundEntry()
    game.predictions_locked = False


def correct_round(game: Game, round_number: int, entry: RoundEntry) -> None:
    if not 1 <= round_number <= len(game.rounds):
        raise ValueError("Kies een gespeelde ronde.")
    validate_entry(game, entry, game.schedule[round_number - 1])
    game.rounds[round_number - 1] = entry


def undo_round(game: Game) -> None:
    if not game.rounds:
        raise ValueError("Er is nog geen ronde om ongedaan te maken.")
    game.draft = game.rounds.pop()
    game.predictions_locked = True
