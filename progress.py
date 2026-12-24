"""Private, per-user overlay state."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def _path() -> Path:
    root = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    return root / "path-of-bao/state.json"


def load_state() -> dict:
    try:
        state = json.loads(_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, RecursionError):
        return {}
    return state if isinstance(state, dict) else {}


def save_state(state: dict) -> None:
    path = _path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        staged = Path(stream.name)
        try:
            json.dump(state, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
