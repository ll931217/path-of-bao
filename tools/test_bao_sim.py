"""Reader and display tests, plus an opt-in real-engine check."""

import base64
import os
import subprocess
import sys
import tempfile
import unittest
import zlib
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

sim = import_module(f"{__package__}.bao_sim" if __package__ else "bao_sim")

BUILD = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding2>
<Build level="70" className="Witch" ascendClassName="None" targetVersion="0_1" mainSocketGroup="1"/>
<Items activeItemSet="1"><Item id="1">Rarity: RARE
Clear Crest
Iron Crown
Sockets: S S
Rune: None
Rune: None
Implicits: 0
+7 to maximum Life</Item><ItemSet id="1"><Slot name="Helmet" itemId="1"/></ItemSet></Items>
<Skills activeSkillSet="1"><SkillSet id="1"><Skill enabled="true" mainActiveSkill="1">
<Gem nameSpec="Spark" level="15" quality="0" enabled="true" count="1"/>
<Gem enabled="true" nameSpec="Fork" level="1" quality="0"/></Skill></SkillSet></Skills>
<Tree activeSpec="1">
<Spec ascendClassId="0" classId="2" classInternalId="2" nodes="6772,16460,29517,38143,43746,50459,56651,60505,65009" treeVersion="1_0">
<Sockets/><Overrides><AttributeOverride dexNodes="" intNodes="" strNodes="6772,16460,29517,38143,43746,60505,65009"/></Overrides>
</Spec></Tree><Config/></PathOfBuilding2>"""
ITEM = """Item Class: Helmets
Rarity: Rare
Plague Brow
Iron Crown
--------
+20 to maximum Life
+18% to Cold Resistance"""


class SimTests(unittest.TestCase):
    def test_pob_and_bounded_decoding(self) -> None:
        compressed = zlib.compress(BUILD.encode())
        code = base64.urlsafe_b64encode(compressed).decode().rstrip("=")
        self.assertEqual(sim.build_xml(code[:10] + "\n" + code[10:]), BUILD)
        self.assertEqual(sim.build_xml(BUILD), BUILD)
        for bad in (code[:-6], "<PathOfBuilding/>", "<!DOCTYPE root><root/>", "{}"):
            with self.subTest(bad=bad[:16]), self.assertRaises(ValueError):
                sim.build_xml(bad)
        with patch.object(sim, "MAX_BUILD", 80), self.assertRaises(ValueError):
            sim.build_xml(code)

    def test_local_regular_files_only(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, "input")
            path.write_text("long text")
            with self.assertRaises(ValueError):
                sim.read_text(path, 4)
            link = Path(root, "link")
            link.symlink_to(path)
            with self.assertRaises(OSError):
                sim.read_text(link, 1024)

    def test_missing_opt_in(self) -> None:
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(os.environ, {"BAO_ASSISTANT_DIR": ""}),
            self.assertRaisesRegex(ValueError, "BAO_ASSISTANT_DIR"),
        ):
            sim.backend(Path(root))

    def test_item_slot_and_unmodelled_mod(self) -> None:
        sample = {
            "base": {"MinionDPS": 123.0},
            "item": "Ruby Ring",
            "dps_stat": "MinionDPS",
            "unsupported": ["Unusual mod"],
            "slots": [
                {"slot": "Ring 1", "stats": {"MinionDPS": 0}},
                {"slot": "Ring 2", "stats": {"MinionDPS": 234}},
            ],
        }
        report = "\n".join(sim.item_report(sample, "ring 1"))
        self.assertIn("Unusual mod", report)
        self.assertIn("-123.0", report)
        self.assertNotIn("Ring 2", report)
        with self.assertRaises(ValueError):
            sim.item_report(sample, "Helmet")

    @unittest.skipUnless(
        os.getenv("BAO_TEST_SIM") == "1", "requires PoB2 and Path of Assistant"
    )
    def test_real_calculations(self) -> None:
        checks = {
            "item": "+13.0",
            "rune": "Rune",
            "support": "Spark",
            "passive": "add ",
            "respec": "remove ",
        }
        with tempfile.TemporaryDirectory() as root:
            build = Path(root, "my build.xml")
            build.write_text(BUILD)
            for mode, expected in checks.items():
                with self.subTest(mode=mode):
                    proc = subprocess.run(
                        [sys.executable, str(sim.__file__), mode, str(build)],
                        text=True,
                        input=ITEM,
                        capture_output=True,
                        timeout=120,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertIn(expected, proc.stdout)
                    self.assertEqual(build.read_text(), BUILD)


if __name__ == "__main__":
    unittest.main()
