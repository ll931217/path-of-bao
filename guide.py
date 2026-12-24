"""Translate a Path of Building export or native PoE2 planner into guide stages."""

import json
import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


class InvalidBuild(ValueError):
    """The input lacks the structure needed to display a build."""


@dataclass
class Stage:
    title: str
    rows: list[tuple[str, str]]


@dataclass
class Guide:
    title: str
    sections: dict[str, list[Stage]]


def _add(guide: Guide, section: str, title: str, rows: list[tuple[str, str]]) -> None:
    if not rows:
        return
    stages = guide.sections.setdefault(section, [])
    if len(stages) >= 256 or len(rows) > 2048:
        raise InvalidBuild("Too many stages or entries in this build.")
    stages.append(Stage(title.strip() or f"Set {len(stages) + 1}", rows))


def _gem_name(key: str) -> str:
    base = key.split("/")[-1].removeprefix("SkillGem").removeprefix("SupportGem")
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base)


def _skills(skills: ET.Element) -> list[tuple[str, str]]:
    rows = []
    for group in skills.findall("Skill"):
        if group.get("enabled") == "false" or group.get("removed") == "true":
            continue
        gems = []
        for gem in group.findall("Gem"):
            if gem.get("enabled") == "false":
                continue
            name = gem.get("nameSpec") or _gem_name(
                gem.get("gemId") or gem.get("skillId", "")
            )
            if not name:
                continue
            if gem.get("level"):
                name += f" {gem.get('level')}"
            if gem.get("quality", "0") != "0":
                name += f" (+{gem.get('quality')}%)"
            if gem.get("note"):
                name += f" — {gem.get('note')}"
            gems.append(name)
        if gems:
            label = group.get("label") or gems.pop(0)
            rows.append(
                (label, "\n".join(filter(None, [group.get("slot"), " · ".join(gems)])))
            )
    return rows


def _passives(guide: Guide, root: ET.Element, names: dict[str, str]) -> None:
    previous: dict[str, str] = {}
    for i, spec in enumerate(root.findall("Tree/Spec"), 1):
        version = spec.get("treeVersion", "1_0")
        labels = (
            names if root.tag == "PathOfBuilding2" and version in {"1_0", "1.0"} else {}
        )
        current = dict.fromkeys(re.findall(r"\d+", spec.get("nodes", "")), "")
        for child in spec:
            if re.fullmatch(r"WeaponSet\d+", child.tag):
                for node in re.findall(r"\d+", child.get("nodes", "")):
                    current[node] = "Weapon set " + child.tag[9:]
        rows = []
        for node, weapon in current.items():
            status = (
                "Allocate"
                if node not in previous
                else "Keep"
                if previous[node] == weapon
                else "Reassign"
            )
            detail = " · ".join(filter(None, [status, weapon, f"#{node}"]))
            rows.append((labels.get(node) or "Passive", detail))
        for node in previous:
            if node not in current:
                rows.append((labels.get(node) or "Passive", f"Refund · #{node}"))
        rows.sort(key=lambda row: row[1].startswith("Keep"))
        _add(guide, "Passives", spec.get("title") or f"Tree {i}", rows)
        previous = current


def _pob(text: str, names: dict[str, str]) -> Guide:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise InvalidBuild("XML declarations for DTDs and entities aren't allowed.")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise InvalidBuild("Malformed Path of Building XML.") from error
    build = root.find("Build")
    if root.tag not in {"PathOfBuilding", "PathOfBuilding2"} or build is None:
        raise InvalidBuild("Expected a Path of Building export.")
    title = build.get("ascendClassName")
    if title in (None, "", "None"):
        title = build.get("className") or "Path of Building"
    if level := build.get("level"):
        title += f" · Level {level}"
    guide = Guide(title, {})
    for skills in root.findall("Skills"):
        for group in skills.findall("SkillSet") or [skills]:
            _add(guide, "Skills", group.get("title", ""), _skills(group))
    gear_budget = 8 * 1024 * 1024
    for items in root.findall("Items"):
        gear = {
            item.get("id"): (item.text or "").strip() for item in items.findall("Item")
        }
        for group in items.findall("ItemSet") or [items]:
            rows = []
            for slot in group.findall("Slot"):
                item = gear.get(slot.get("itemId"), "")
                gear_budget -= len(item)
                if gear_budget < 0:
                    raise InvalidBuild("Too much repeated item data.")
                detail = "\n".join(filter(None, [item, slot.get("note")]))
                if detail:
                    rows.append((slot.get("name") or "Gear", detail))
            _add(guide, "Gear", group.get("title", ""), rows)
    _passives(guide, root, names)
    notes = re.sub(r"\^(?:x[0-9a-fA-F]{6}|\d)", "", root.findtext("Notes") or "")
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", notes) if part.strip()]
    _add(
        guide,
        "Notes",
        "Build notes",
        [(f"Note {i}", p) for i, p in enumerate(paragraphs, 1)],
    )
    return guide


def _entries(data: dict, key: str, field: str = "id") -> list[dict]:
    entries = data.get(key, [])
    if not isinstance(entries, list):
        raise InvalidBuild(f"Invalid {key} list.")
    if len(entries) > 2048:
        raise InvalidBuild(f"Too many {key} entries.")
    normalized = []
    for record in entries:
        if isinstance(record, str) and field == "id":
            record = {"id": record}
        if (
            not isinstance(record, dict)
            or not isinstance(record.get(field), str)
            or not record[field].strip()
        ):
            raise InvalidBuild(f"Missing {field} in {key}.")
        if not isinstance(record.get("additional_text", ""), str):
            raise InvalidBuild(f"Invalid note in {key}.")
        normalized.append(record)
    return normalized


def _levels(entry: dict) -> str:
    levels = entry.get("level_interval")
    if levels is None:
        return ""
    if (
        not isinstance(levels, list)
        or len(levels) != 2
        or not all(type(n) is int for n in levels)
    ):
        raise InvalidBuild("Invalid level range.")
    return f" · Lv {levels[0]}–{levels[1]}"


def native_guide(text: str, names: dict[str, str]) -> Guide:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise InvalidBuild("Invalid .build JSON.") from error
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("name"), str)
        or not data["name"].strip()
    ):
        raise InvalidBuild("Missing .build name.")
    guide = Guide(data["name"].strip(), {})
    skills = []
    for skill in _entries(data, "skills"):
        supports = [
            " — ".join(
                filter(
                    None, [_gem_name(s["id"]) + _levels(s), s.get("additional_text")]
                )
            )
            for s in _entries(skill, "support_skills")
        ]
        detail = "\n".join(
            filter(None, [" · ".join(supports), skill.get("additional_text")])
        )
        skills.append((_gem_name(skill["id"]) + _levels(skill), detail))
    _add(guide, "Skills", "Skill gems", skills)
    gear = []
    for item in _entries(data, "inventory_slots", "inventory_id"):
        lines = [item.get("unique_name", ""), item.get("additional_text", "")]
        if not all(isinstance(line, str) for line in lines):
            raise InvalidBuild("Invalid gear description.")
        gear.append(
            (item["inventory_id"] + _levels(item), "\n".join(filter(None, lines)))
        )
    _add(guide, "Gear", "Equipment", gear)
    passives = []
    for node in _entries(data, "passives"):
        key = node["id"]
        if not isinstance(node.get("weapon_set", 0), (str, int)):
            raise InvalidBuild("Invalid weapon set.")
        weapon = f"Weapon set {node['weapon_set']} · " if node.get("weapon_set") else ""
        detail = "\n".join(
            filter(None, [weapon + key + _levels(node), node.get("additional_text")])
        )
        passives.append((names.get(key) or "Passive", detail))
    _add(guide, "Passives", "Passive tree", passives)
    if not guide.sections:
        raise InvalidBuild("No skills, gear or passives in this .build.")
    note = data.get("description", "")
    if not isinstance(note, str):
        raise InvalidBuild("Invalid .build description.")
    if note.strip():
        _add(guide, "Notes", "Build notes", [("Description", note.strip())])
    for value in [
        guide.title,
        note,
        *(v for row in skills + gear + passives for v in row),
    ]:
        if "\x00" in value:
            raise InvalidBuild("Invalid character in .build.")
        value.encode()
    return guide


def load_guide(text: str, names: dict[str, str]) -> Guide:
    if len(text.encode()) > 8 * 1024 * 1024:
        raise InvalidBuild("Build exceeds 8 MiB.")
    text = text.removeprefix("\ufeff").strip()
    if text.startswith("{"):
        return native_guide(text, names)
    if not text.startswith("<"):
        try:
            result = subprocess.run(
                [Path(__file__).with_name("bao-decode")],
                input=text.encode(),
                check=False,
                capture_output=True,
                timeout=8,
            )
        except subprocess.TimeoutExpired as error:
            raise InvalidBuild("PoB decoding timed out.") from error
        if result.returncode:
            raise InvalidBuild(
                "Paste a Path of Building export code or XML, not a link."
            )
        text = result.stdout.decode("utf-8-sig")
    guide = _pob(text, names)
    if not guide.sections:
        raise InvalidBuild("No skills, gear, passives or notes in this export.")
    return guide
