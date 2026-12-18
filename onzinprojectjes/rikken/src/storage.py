import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from .game import Game
from .players import Player
from .scoring import RoundEntry, Settings

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "game_state.json"
_write_lock = Lock()


class StaleStateError(Exception):
    """A different session already saved a newer revision."""


def load_game(path: Path | None = None) -> Game:
    path = path or DATA_PATH
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Game()
    raw["players"] = [Player(**player) for player in raw["players"]]
    raw["settings"] = Settings(**raw["settings"])
    raw["rounds"] = [RoundEntry(**entry) for entry in raw["rounds"]]
    raw["draft"] = RoundEntry(**raw["draft"])
    return Game(**raw)


def save_game(game: Game, path: Path | None = None) -> None:
    """Serialize writes across Streamlit sessions and replace the file atomically."""
    path = path or DATA_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with _write_lock:
        if load_game(path).revision != game.revision:
            raise StaleStateError
        payload = asdict(game)
        payload["revision"] += 1
        temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False)
        temporary_path = Path(temp.name)
        try:
            with temp:
                json.dump(payload, temp, indent=2, ensure_ascii=False)
            temporary_path.replace(path)
            game.revision = payload["revision"]
        finally:
            temporary_path.unlink(missing_ok=True)
