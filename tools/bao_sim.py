"""One-shot local PoB2 simulation for Path of Bao. See SIMULATIONS.md."""

from __future__ import annotations

import argparse
import base64
import os
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib
from importlib import import_module
from pathlib import Path
from typing import Any, BinaryIO

REVISION = "be993d448ebd7ede17da2131022a19278eb7139e"
MAX_BUILD = 8 << 20
MAX_ITEM = 64 << 10
Result = dict[str, Any]


def read_text(path: Path | None, limit: int) -> str:
    def bounded(stream: BinaryIO) -> bytes:
        data = stream.read(limit + 1)
        if not data or len(data) > limit or b"\0" in data:
            raise ValueError(f"Expected nonempty text of at most {limit} bytes.")
        return data

    if path is None:
        data = bounded(sys.stdin.buffer)
    else:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("Choose a regular file.")
            data = bounded(stream)
    return data.decode("utf-8-sig").strip()


def build_xml(source: str) -> str:
    if not source.startswith("<"):
        code = "".join(source.split())
        try:
            data = base64.b64decode(code + "=" * (-len(code) % 4), b"-_", validate=True)
            reader = zlib.decompressobj()
            xml = reader.decompress(data, MAX_BUILD + 1)
            if not reader.eof or reader.unused_data or len(xml) > MAX_BUILD:
                raise ValueError
            source = xml.decode("utf-8-sig").strip()
        except (ValueError, zlib.error) as exc:
            raise ValueError(
                "Choose a PoB2 XML or export code (8 MiB maximum)."
            ) from exc
    if "<!DOCTYPE" in source or "\0" in source:
        raise ValueError("Unsupported XML declaration or encoding.")
    root = ET.fromstring(source)
    if root.tag != "PathOfBuilding2" or root.find("Build") is None:
        raise ValueError("Choose your character's Path of Building 2 export.")
    return source


def backend(scratch: Path) -> Any:
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    engines = data / "path-of-bao/engines"
    directory = os.getenv("BAO_ASSISTANT_DIR", str(engines / "assistant"))
    if (engines / "pob").is_dir():
        os.environ.setdefault("POB2_INSTALL_DIR", str(engines / "pob"))
    if not Path(directory).is_absolute() or not Path(directory).is_dir():
        raise ValueError(
            "Set BAO_ASSISTANT_DIR to a trusted absolute Path of Assistant checkout. See SIMULATIONS.md."
        )
    root = Path(directory).resolve(strict=True)
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        text=True,
        capture_output=True,
        timeout=5,
        check=False,
    ).stdout.strip()
    if (
        revision != REVISION
        or not (root / "backend/app/pob_engine/__init__.py").is_file()
    ):
        raise ValueError(
            f"Use Path of Assistant revision {REVISION}. See SIMULATIONS.md."
        )
    sys.path.insert(0, str(root / "backend"))
    sys.dont_write_bytecode = True
    bridge: Any = import_module("app.pob_engine")
    install = bridge.find_pob2_install()
    if install is None:
        raise ValueError("Set POB2_INSTALL_DIR to your Path of Building 2 directory.")

    # A source checkout's dev autosave tries to serialize a half-unloaded tree.
    # Give the worker an installed layout without switching or writing that checkout.
    work = scratch / "pob"
    work.mkdir()
    for name in (
        "Launch.lua",
        "GameVersions.lua",
        "Classes",
        "Data",
        "Modules",
        "Assets",
        "TreeData",
        "lua",
        "runtime",
    ):
        path = install / name
        if path.exists():
            (work / name).symlink_to(path)
    if not (work / "runtime").exists() and (install.parent / "runtime").is_dir():
        (work / "runtime").symlink_to(install.parent / "runtime")
    (work / "installed.cfg").touch()
    bridge.find_pob2_install = lambda: work
    gems: Any = import_module("app.pob_gems")
    gems.CACHE_PATH = scratch / "gems.json"
    return bridge.pob_engine


def item_report(result: Result, slot: str | None) -> list[str]:
    lines: list[str] = []
    keys = (
        result["dps_stat"],
        "TotalEHP",
        "Life",
        "EnergyShield",
        "Spirit",
        "Armour",
        "Evasion",
        "FireResistTotal",
        "ColdResistTotal",
        "LightningResistTotal",
        "ChaosResistTotal",
    )
    for entry in result["slots"]:
        if slot and entry["slot"].casefold() != slot.casefold():
            continue
        lines.append(
            f"{entry['slot']} • {entry.get('equipped') or 'Empty'} → {result['item']}"
        )
        for key in keys:
            before, after = result["base"].get(key), entry["stats"].get(key)
            if (
                before is not None
                and after is not None
                and (before != after or key == keys[0])
            ):
                lines.append(
                    f"  {key}  {before:,.1f} → {after:,.1f} ({after - before:+,.1f})"
                )
        barrage = result.get("without_barrage") or {}
        off = barrage.get("after", {}).get(entry["slot"])
        if off is not None and barrage.get("before") is not None:
            lines.append(
                f"  DPS without Barrage  {barrage['before']:,.1f} → {off:,.1f}"
            )
    if not lines:
        raise ValueError(
            "No matching active equipment slot. Check the weapon set or item type."
        )
    lines.extend(
        f"PoB2 could not model • {mod}" for mod in result.get("unsupported", [])
    )
    return lines


def support_report(result: Result) -> list[str]:
    lines = []
    for skill in result["skills"]:
        lines.append(f"{skill['skill']} • {skill['now']['dps']:,} DPS")
        for swap in skill["swaps"]:
            lines.append(
                f"  {swap['take_out']} → {swap['put_in']}  {swap['gain_percent']:+g}% DPS"
            )
        for gem in skill.get("if_a_support_socket_is_free", []):
            lines.append(
                f"  If a socket is free • {gem['name']}  {gem['dps_percent']:+g}% DPS"
            )
        if not skill["swaps"] and not skill.get("if_a_support_socket_is_free"):
            lines.append("  No steady damage upgrade found.")
    if not lines:
        raise ValueError(
            "No measurable linked damage skill. Select a damage skill with --skill."
        )
    if result.get("not_measured"):
        lines.append("Unmeasured • " + ", ".join(result["not_measured"]))
    lines.append(
        "Swaps apply in order. Free-socket options are alternatives. Check costs and conditions."
    )
    return lines


def rune_report(result: Result) -> list[str]:
    lines = []
    for item in result["slots"]:
        lines.append(f"{item['slot']} • {item['item']}")
        changes = []
        for key in ("for_damage", "for_survival"):
            for rune in item[key][:3]:
                if rune in changes:
                    continue
                changes.append(rune)
                note = " (conditional)" if rune.get("conditional") else ""
                lines.append(
                    f"  {rune['take_out']} → {rune['put_in']}  "
                    f"{rune['dps_percent']:+g}% DPS  {rune['ehp_percent']:+g}% EHP{note}"
                )
        if not changes:
            lines.append("  No improvement found for these sockets.")
    if not lines:
        raise ValueError("No active rune sockets in this set.")
    lines.append("Each rune swap is an independent comparison.")
    return lines


def simulate(
    engine: Any, options: argparse.Namespace, xml: str, item: str
) -> list[str]:
    if not engine.available():
        raise ValueError(
            "PoB2 or LuaJIT unavailable. Check POB2_INSTALL_DIR and libluajit-5.1."
        )
    kind = options.mode
    if kind == "item":
        result = engine.compare_item(xml, item)
    elif kind == "support":
        result = import_module("app.support_advice").support_advice(
            xml, engine, options.skill
        )
    elif kind == "rune":
        result = import_module("app.rune_advice").rune_advice(xml, engine, options.slot)
    else:
        result = import_module("app.passive_respec").passive_respec(
            xml,
            engine,
            points=options.points,
            goal=options.goal,
            mode="next" if kind == "passive" else "respec",
        )
    if not result or not result.get("ok"):
        raise ValueError(
            (result or {}).get("message")
            or engine.last_error
            or "PoB2 could not calculate this change."
        )
    if kind == "item":
        return item_report(result, options.slot)
    if kind == "support":
        return support_report(result)
    if kind == "rune":
        return rune_report(result)
    if engine.last_error:
        raise ValueError(engine.last_error)
    lines = [result["summary"]]
    for key in ("remove", "add"):
        for node in result[key]:
            pool = node["weapon_set"]
            label = f"weapon set {pool}" if pool else "shared"
            lines.append(f"  {key} {node['name']}  #{node['id']} ({label})")
    return [
        *lines,
        "The search can leave your guide. Review the route before allocating.",
    ]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode in ("item", "rune", "support", "passive", "respec"):
        cmd = modes.add_parser(mode)
        cmd.add_argument("build", type=Path, help="PoB2 character XML or code file")
        if mode == "item":
            cmd.add_argument(
                "--item-file",
                type=Path,
                help="English Ctrl+C item text (default stdin)",
            )
        if mode in ("item", "rune"):
            cmd.add_argument("--slot", help="PoB2 slot such as 'Weapon 1'")
        if mode == "support":
            cmd.add_argument("--skill")
        if mode in ("passive", "respec"):
            cmd.add_argument("--goal", choices=("dps", "ehp", "no_loss"), default="dps")
            cmd.add_argument("--points", type=int, choices=range(1, 16), default=5)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        xml = build_xml(read_text(args.build, MAX_BUILD))
        item = read_text(args.item_file, MAX_ITEM) if args.mode == "item" else ""
        if args.mode == "item" and not item.startswith(("Item Class:", "Rarity:")):
            raise ValueError("Copy a single item in the English client.")
        with tempfile.TemporaryDirectory(prefix="bao-sim-", dir="/tmp") as scratch:
            os.environ["TMPDIR"] = scratch
            engine = backend(Path(scratch))
            try:
                report = simulate(engine, args, xml, item)
            finally:
                engine.shutdown()
        print(
            f"PoB2 • {args.mode} • saved export and its configuration",
            *report,
            sep="\n",
        )
        return 0
    except (
        OSError,
        ValueError,
        ET.ParseError,
        subprocess.SubprocessError,
        ImportError,
    ) as exc:
        print(f"Simulation unavailable • {exc}", file=sys.stderr)
    except (
        AttributeError,
        TypeError,
        KeyError,
        IndexError,
        RuntimeError,
        ArithmeticError,
    ) as exc:
        print(
            f"Unexpected PoB2 response ({type(exc).__name__}). Verify the versions in SIMULATIONS.md.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
