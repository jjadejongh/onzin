from dataclasses import dataclass, replace
from uuid import uuid4


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    color: str


def default_players() -> list[Player]:
    colors = ("#149978", "#D27635", "#4988D6", "#A268C2")
    return [Player(uuid4().hex, f"Speler {seat}", color) for seat, color in enumerate(colors, 1)]


def named_players(players: list[Player], names: list[str]) -> list[Player]:
    names = [name.strip() for name in names]
    if len(players) != 4 or len(names) != 4 or len({p.id for p in players}) != 4:
        raise ValueError("Voor Rikken heb je precies vier spelers nodig.")
    if not all(names):
        raise ValueError("Geef iedere speler een naam.")
    if len({name.casefold() for name in names}) != 4:
        raise ValueError("Geef iedere speler een andere naam.")
    return [replace(player, name=name) for player, name in zip(players, names)]
