import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from .game import Game, RoundEntry, Settings
from .players import Player

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "game_state.json"
_write_lock = Lock()


class StaleStateError(Exception):
    """The game has changed since the caller loaded it."""


def load_game(path: Path = DATA_PATH) -> Game:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Game()
    raw["players"] = [Player(**player) for player in raw["players"]]
    raw["settings"] = Settings(**raw["settings"])
    raw["rounds"] = [RoundEntry(**entry) for entry in raw["rounds"]]
    raw["draft"] = RoundEntry(**raw["draft"])
    return Game(**raw)


def save_game(game: Game, path: Path = DATA_PATH, *, expected_revision: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _write_lock:
        if expected_revision is not None and load_game(path).revision != expected_revision:
            raise StaleStateError
        with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as temp:
            temp_path = Path(temp.name)
            try:
                temp.write((json.dumps(asdict(game), indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
                temp.close()
                temp_path.replace(path)
            finally:
                temp.close()
                temp_path.unlink(missing_ok=True)
