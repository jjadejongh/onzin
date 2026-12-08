from colorsys import hls_to_rgb
from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    color: str


def player_color(index: int) -> str:
    hue = (0.46 + index * 0.61803398875) % 1
    lightness = (0.40, 0.52, 0.46)[index % 3]
    rgb = hls_to_rgb(hue, lightness, 0.68)
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)


def validated_name(players: list[Player], name: str, exclude: str = "") -> str:
    name = name.strip()
    if not name:
        raise ValueError("Vul een spelersnaam in.")
    if any(player.id != exclude and player.name.casefold() == name.casefold() for player in players):
        raise ValueError("Deze spelersnaam is al in gebruik.")
    return name


def create_player(players: list[Player], name: str) -> Player:
    name = validated_name(players, name)
    used = {player.color for player in players}
    color = next(player_color(index) for index in range(len(players) + 1) if player_color(index) not in used)
    return Player(uuid4().hex, name, color)
