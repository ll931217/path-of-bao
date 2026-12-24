"""Local tree names and a saved position per guide, section and stage."""

import hashlib
import json
import os
from pathlib import Path
from urllib.request import urlopen

from guide import Stage, load_guide
from progress import save_state

TREE = (
    Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    / "path-of-bao/poe2-1.0.json"
)
REV = "b949cfcb0de85effa68285cc86835b081a545258"
DIGEST = "82e948820506c1334fe60ff70646efa47469d547ce5086428bcad1ade91d2e6f"


def fetch_tree() -> None:
    url = f"https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/{REV}/src/TreeData/1_0/tree.json"
    with urlopen(url, timeout=20) as response:
        data = response.read(4_000_000)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected PoB tree data")
    nodes = json.loads(data)["nodes"]
    names = {}
    for number, node in nodes.items():
        if node.get("name"):
            names[number] = node["name"]
            if node.get("stringId"):
                names[node["stringId"]] = node["name"]
    TREE.parent.mkdir(parents=True, exist_ok=True)
    TREE.write_text(json.dumps(names))


def tree_names() -> dict[str, str]:
    try:
        names = json.loads(TREE.read_text())
        if isinstance(names, dict) and all(isinstance(n, str) for n in names.values()):
            return names
    except (ValueError, OSError):
        pass
    return {}


class Session:
    def __init__(self, source: str, state: dict):
        source = source.strip()
        self.guide = load_guide(source, tree_names())
        self.sections = list(self.guide.sections)
        self.state = state
        digest = hashlib.sha256(source.encode()).hexdigest()
        if not isinstance(state.get("guides"), dict):
            state["guides"] = {}
        records = state["guides"]
        if not isinstance(records.get(digest), dict):
            records[digest] = {}
        self.record = records[digest]
        state["source"] = source
        self.section = self.record.get("section", self.sections[0])
        if self.section not in self.sections:
            self.section = self.sections[0]
        positions = self.record.get("positions")
        if not isinstance(positions, dict) or not all(
            isinstance(p, int) for p in positions.values()
        ):
            self.record["positions"] = {}
        self.positions = self.record["positions"]
        checked = self.record.get("checked", [])
        self.checked = (
            {i for i in checked if isinstance(i, str)}
            if isinstance(checked, list)
            else set()
        )
        self.select(self.section)

    def select(self, section: str, index: int | None = None) -> None:
        self.section = self.record["section"] = section
        stages = self.guide.sections[section]
        if index is None:
            index = self.positions.get(section, 0)
        self.index = self.positions[section] = index % len(stages)
        self.stage: Stage = stages[self.index]
        self.key = f"{section}/{self.index}"
        self.focus(self.positions.get(self.key, 0))

    def focus(self, row: int) -> None:
        self.row = self.positions[self.key] = row % len(self.stage.rows)

    def done(self, row: int) -> bool:
        return f"{self.key}/{row}" in self.checked

    def toggle(self, row: int) -> None:
        self.checked.symmetric_difference_update([f"{self.key}/{row}"])
        self.record["checked"] = sorted(self.checked)

    def navigate(self, key: str) -> None:
        delta = 1 if key in ("Right", "Down", "Next") else -1
        if key == "Return":
            self.toggle(self.row)
        elif key in ("Up", "Down"):
            self.focus(self.row + delta)
        elif key in ("Left", "Right"):
            i = self.sections.index(self.section)
            self.select(self.sections[(i + delta) % len(self.sections)])
        elif key in ("Prior", "Next"):
            self.select(self.section, self.index + delta)

    def save(self) -> None:
        save_state(self.state)
