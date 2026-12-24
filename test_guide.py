import base64
import unittest
import zlib

from guide import load_guide

POB = """<PathOfBuilding2>
<Build className="Druid" ascendClassName="Shaman" level="88"/>
<Skills><SkillSet title="Campaign">
<Skill label="Main"><Gem nameSpec="Maul" level="5"/><Gem nameSpec="Rage" quality="10"/></Skill>
<Skill enabled="false"><Gem nameSpec="Disabled"/></Skill>
<Skill removed="true"><Gem nameSpec="Removed"/></Skill>
</SkillSet><SkillSet title="Maps"><Skill><Gem gemId="Metadata/Items/Gems/SkillGemFireStorm"/>
<Gem enabled="false" nameSpec="Disabled"/></Skill></SkillSet></Skills>
<Items><Item id="4">Oak staff</Item><Item id="5">Unused</Item>
<ItemSet title="Final"><Slot name="Weapon" itemId="4" note="Upgrade"/></ItemSet></Items>
<Tree><Spec title="Campaign" nodes="10,20,30"><WeaponSet1 nodes="10"/></Spec>
<Spec title="Maps" nodes="10,30,40"><WeaponSet2 nodes="10"/></Spec></Tree>
<Notes>^1First

^xFF00A0Second &amp; 中文</Notes></PathOfBuilding2>"""


class GuideTest(unittest.TestCase):
    def test_export_code_through_blood(self) -> None:
        code = base64.urlsafe_b64encode(zlib.compress(POB.encode())).decode()
        guide = load_guide(code.rstrip("="), {"10": "Life"})
        self.assertEqual(guide.title, "Shaman · Level 88")
        campaign, maps = guide.sections["Skills"]
        self.assertEqual(campaign.rows, [("Main", "Maul 5 · Rage (+10%)")])
        self.assertEqual(maps.rows, [("Fire Storm", "")])
        self.assertEqual(
            guide.sections["Gear"][0].rows, [("Weapon", "Oak staff\nUpgrade")]
        )
        self.assertEqual(guide.sections["Notes"][0].rows[-1][1], "Second & 中文")
        first, second = guide.sections["Passives"]
        self.assertEqual(first.title, "Campaign")
        self.assertEqual(
            second.rows,
            [
                ("Life", "Reassign · Weapon set 2 · #10"),
                ("Passive", "Allocate · #40"),
                ("Passive", "Refund · #20"),
                ("Passive", "Keep · #30"),
            ],
        )

    def test_legacy_export_does_not_use_poe2_names(self) -> None:
        xml = """<PathOfBuilding><Build className="Witch" ascendClassName="None"/>
        <Skills><Skill><Gem nameSpec="Arc"/></Skill></Skills>
        <Tree><Spec nodes="10"/></Tree></PathOfBuilding>"""
        guide = load_guide(xml, {"10": "Life"})
        self.assertEqual(guide.title, "Witch")
        self.assertEqual(guide.sections["Skills"][0].rows, [("Arc", "")])
        self.assertEqual(guide.sections["Passives"][0].rows[0][0], "Passive")

    def test_native(self) -> None:
        data = """{"name":"Druid", "skills":[{"id":"SkillGemBearMaul","level_interval":[1,30],
        "support_skills":["SupportGemRage",{"id":"SupportGemFast","additional_text":"Swap"}]}],
        "passives":["life",{"id":"mana","weapon_set":2}],"inventory_slots":[{"inventory_id":"Ring","unique_name":"Gold"}]}"""
        guide = load_guide(data, {"life": "Life"})
        self.assertEqual(
            guide.sections["Skills"][0].rows,
            [("Bear Maul · Lv 1–30", "Rage · Fast — Swap")],
        )
        self.assertEqual(guide.sections["Gear"][0].rows, [("Ring", "Gold")])
        self.assertEqual(guide.sections["Passives"][0].rows[0], ("Life", "life"))

    def test_invalid_input(self) -> None:
        for data in (
            "",
            "not a code",
            "<broken",
            "<Other/>",
            "<!DOCTYPE x><x/>",
            "{}",
            '{"name":"Test","skills":[{}]}',
            '{"name":"Test","passives":[2]}',
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_guide(data, {})
