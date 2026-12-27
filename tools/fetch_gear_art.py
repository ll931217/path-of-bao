"""Cache PoE2DB inventory thumbnails locally without sending build data."""

import argparse
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fetch_gem_art import CDN, fetch, icon, key
from lxml import html

# Common leveling bases double as representative art for slot-only guides.
BASES = {
    "Helmets": "Rusted_Greathelm",
    "Gloves": "Stocky_Mitts",
    "Boots": "Rough_Greaves",
    "Body_Armours": "Iron_Cuirass Fur_Plate",
    "Rings": "Iron_Ring",
    "Belts": "Rawhide_Belt",
    "Amulets": "Amber_Amulet",
    "Charms": "Ruby_Charm",
    "Life_Flasks": "Greater_Life_Flask",
    "Mana_Flasks": "Medium_Mana_Flask",
    "One_Hand_Maces": "Smithing_Hammer",
    "Two_Hand_Maces": "Forge_Maul",
    "Talismans": "Changeling_Talisman",
    "Tower_Shields": "Painted_Tower_Shield",
    "Bows": "Shortbow",
    "Quivers": "Fire_Quiver",
    "Wands": "Bone_Wand",
    "Staves": "Ashen_Staff",
    "Sceptres": "Rattling_Sceptre",
    "Foci": "Twig_Focus",
    "Quarterstaves": "Long_Quarterstaff",
    "Crossbows": "Tense_Crossbow",
    "Spears": "Hardwood_Spear",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache-dir", type=Path, help="Reuse downloaded pages and images"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Also download other bases and uniques in these categories",
    )
    args = parser.parse_args()
    cache = args.cache_dir
    if cache:
        cache.mkdir(parents=True, exist_ok=True)

    def items(page):
        data = fetch(
            f"https://poe2db.tw/us/{page}", cache and cache / f"{page}.html", 8_000_000
        )
        tree = html.fromstring(data.decode("utf-8"))
        urls = {}
        for image in tree.xpath('//a/img[contains(@src,"/Art/2DItems/")]'):
            name = image.getparent().get("href", "")
            url = image.get("src")
            if not name or "/" in name or not CDN.fullmatch(url) or "/Currency/" in url:
                continue
            if args.all or name in BASES[page].split():
                urls.setdefault(key("", name), url)
        return urls

    with ThreadPoolExecutor(max_workers=4) as pool:
        urls = {}
        for group in pool.map(items, BASES):
            urls.update(group)
        unique = dict.fromkeys(urls.values())
        images = dict(zip(unique, pool.map(lambda url: icon(url, cache), unique)))
    icons = {name: images[url] for name, url in urls.items() if images[url]}
    missing = [
        name
        for group in BASES.values()
        for name in group.split()
        if key("", name) not in icons
    ]
    if missing:
        raise ValueError(f"Missing base art, keeping previous cache: {missing}")
    dest = (
        Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
        / "path-of-bao/gear-art-v1.json"
    )
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, mode="w", delete=False) as output:
        json.dump(icons, output, separators=(",", ":"))
    os.replace(output.name, dest)
    print(f"{len(icons)} equipment icons in {dest}")


if __name__ == "__main__":
    main()
