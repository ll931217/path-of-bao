"""Discover PoE settings folders and install local planner builds and loot filters."""

import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from guide import native_guide


def detect_game_dir() -> Path | None:
    home = Path.home()
    games = Path(os.getenv("XDG_DATA_HOME") or home / ".local/share") / "lutris/games"
    candidates: list[Path] = []
    for config in games.glob("path-of-exile*.yml"):
        try:
            lines = config.read_text().splitlines()
        except (OSError, UnicodeError):
            continue
        for line in lines:
            if line.startswith("  prefix:"):
                prefix = Path(line.partition(":")[2].strip().strip("'\"")).expanduser()
                if prefix.is_absolute():
                    candidates.extend(
                        (prefix / "drive_c/users").glob("*/Documents/My Games")
                    )
    candidates.append(home / "Documents/My Games")
    for title, config_name in (
        ("Path of Exile 2", "poe2_production_Config.ini"),
        ("Path of Exile", "production_Config.ini"),
    ):
        found = [
            base / title
            for base in candidates
            if (base / title / config_name).is_file()
        ]
        if found:
            return max(found, key=lambda path: (path / config_name).stat().st_mtime)
    return None


def install(source: Path, game: Path) -> Path:
    ext = source.suffix.lower()
    if ext not in {".filter", ".build"} or not source.is_file():
        raise ValueError("Select a .build or .filter file.")
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', source.name):
        raise ValueError("Rename the file to use a Windows-compatible name.")
    if not game.is_dir():
        raise ValueError("Select the game folder under Documents/My Games.")
    poe2 = (
        game.name == "Path of Exile 2"
        or (game / "poe2_production_Config.ini").is_file()
    )
    if (
        not poe2
        and game.name != "Path of Exile"
        and not (game / "production_Config.ini").is_file()
    ):
        raise ValueError("Expected a Path of Exile settings folder.")
    limit = (8 if ext == ".build" else 32) * 1024 * 1024
    with source.open("rb") as stream:
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError(f"File is empty or exceeds {limit // 1024**2} MiB.")
    if ext == ".build":
        if not poe2:
            raise ValueError("BuildPlanner requires Path of Exile 2.")
        native_guide(data.decode("utf-8-sig"), {})
        game = game / "BuildPlanner"
        if game.is_symlink():
            raise ValueError("BuildPlanner must be a real directory.")
        game.mkdir(exist_ok=True)
    else:
        text = data.decode(
            "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        )
        if "\0" in text or not re.search(r"(?m)^[ \t]*(?:Show|Hide|Minimal)\b", text):
            raise ValueError(
                "Expected an item filter with Show, Hide or Minimal rules."
            )

    destination = game / source.name
    if any(
        existing.name.casefold() == source.name.casefold()
        for existing in game.iterdir()
    ):
        raise FileExistsError(
            f"{destination.name} already exists. Rename the new file first."
        )
    # Linking a complete file publishes it atomically and refuses concurrent replacements.
    with NamedTemporaryFile(dir=game, prefix=".bao-") as staged:
        staged.write(data)
        staged.flush()
        os.fsync(staged.fileno())
        os.link(staged.name, destination)
    return destination
