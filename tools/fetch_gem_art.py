"""Build the optional offline gem cache. Requires lxml, Pillow and requests."""

import argparse
import base64
import hashlib
import io
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from lxml import html
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CDN = re.compile(r"https://cdn\.poe2db\.tw/image/(?:[\w-]+/)+[\w-]+\.webp", re.ASCII)


def pinned(source, key):
    text = (ROOT / source).read_text()
    return re.search(rf'priv const {key}: str = "([0-9a-f]+)"', text)[1]


def fetch(url, path, limit):
    if path and path.is_file() and path.stat().st_size <= limit:
        return path.read_bytes()
    with requests.get(url, timeout=15, stream=True, allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code} for {url}")
        data = bytearray()
        for chunk in response.iter_content(64 * 1024):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError(f"Too much data from {url}")
    if not data:
        raise ValueError(f"Bad size for {url}")
    if path:
        path.write_bytes(data)
    return data


def key(prefix, name):
    return prefix + re.sub("[^a-z0-9]", "", name.lower())


def cards(page, prefix):
    tree = html.fromstring(page.decode("utf-8"))
    for card in tree.xpath('//div[@class="d-flex border-top rounded"]'):
        body = card.find('div[@class="flex-grow-1 ms-2"]')
        if body is None or len(body) < 2 or body[1].get("class") != "default":
            continue
        url = card.xpath(".//img/@src")
        if not url or not CDN.fullmatch(url[0]):
            continue
        name = body[0].text_content().strip()
        tags = body[1].text_content().strip()
        # The description starts in the tail of the last block (tags or tier).
        header = "".join(part.text_content() for part in body.findall("div"))
        description = body.text_content().removeprefix(header).strip()
        yield (
            key(prefix, name),
            url[0],
            {"name": name, "tags": tags, "description": description},
        )


def aliases(cache):
    rev = pinned("storage.blood", "TREE_REV")
    url = f"https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/{rev}/src/Data/Gems.lua"
    data = fetch(url, cache and cache / "Gems.lua", 2_000_000)
    if hashlib.sha256(data).hexdigest() != pinned("recognition.blood", "GEM_HASH"):
        raise ValueError("Gems.lua did not match the pinned digest")
    # Read literal fields only. Never execute the downloaded Lua.
    for record in data.decode().split('\n\t["')[1:]:
        name = re.search(r'\n\t\tname = "([^"]+)"', record)
        game = re.search(r'\n\t\tgameId = "[^"]+/(Support|Skill)Gem([^"]+)"', record)
        if name and game:
            prefix = "s:" if game[1] == "Support" else "a:"
            yield key(prefix, game[2]), key(prefix, name[1])


def icon(url, cache):
    digest = hashlib.sha256(url.encode()).hexdigest()
    try:
        data = fetch(url, cache and cache / f"{digest}.webp", 512_000)
        with Image.open(io.BytesIO(data), formats=["WEBP"]) as image:
            if max(image.size) > 512:
                return ""
            rgba = image.convert("RGBA")
            rgba.thumbnail((32, 32), Image.Resampling.LANCZOS)
            tile = Image.new("RGBA", (32, 32))
            tile.paste(rgba, ((32 - rgba.width) // 2, (32 - rgba.height) // 2))
            buffer = io.BytesIO()
            tile.save(buffer, format="PNG")
            return base64.b64encode(buffer.getvalue()).decode("ascii")
    except (
        requests.RequestException,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ):
        return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, help="Reuse downloaded source files")
    cache = parser.parse_args().cache_dir
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    entries = {}
    urls = {}
    for page, prefix in [("Skill_Gems", "a:"), ("Support_Gems", "s:")]:
        source = fetch(
            f"https://poe2db.tw/us/{page}", cache and cache / f"{page}.html", 8_000_000
        )
        unique = set()
        for label, url, entry in cards(source, prefix):
            entry["icon"] = urls.setdefault(url, str(len(urls)))
            entries.setdefault(label, entry)
            unique.add(label)
            # The planner uses a different prefix for item-granted skills.
            if prefix == "a:":
                entries.setdefault(key(prefix, "UniqueSkillGem" + entry["name"]), entry)
                # Default attacks share a display name but have distinct weapon art.
                variant = re.search(
                    r"/(dualwield|twohand)(mace|sword)defaultskill\.webp$", url
                )
                if variant:
                    hand, weapon = variant.groups()
                    kind = "2h" if hand == "twohand" else weapon
                    entries["a:playerdefault" + kind + weapon] = entry
        if len(unique) < 400:
            raise ValueError(f"Unexpected card layout on {page}")
    for alias, canonical in aliases(cache):
        if canonical in entries:
            entries.setdefault(alias, entries[canonical])
    with ThreadPoolExecutor(max_workers=4) as pool:
        images = pool.map(lambda url: icon(url, cache), urls)
        icons = {index: png for index, png in zip(urls.values(), images) if png}
    if len(icons) < len(urls) * 0.9:
        raise ValueError("Too few valid gem icons, keeping the existing cache")
    base = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
    dest = base / "path-of-bao" / "gem-art-v1.json"
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, mode="w", delete=False) as output:
        json.dump({"entries": entries, "icons": icons}, output, separators=(",", ":"))
    os.replace(output.name, dest)
    print(
        f"{len(entries)} gem names and aliases, {len(icons)}/{len(urls)} icons in {dest}"
    )


if __name__ == "__main__":
    main()
