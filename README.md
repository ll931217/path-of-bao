# Path of Bao

Follow a Path of Building guide in a click-through GTK overlay on Linux with i3 and X11. The native app and its core tests are written in [Blood](https://github.com/anomalyco/blood). One native executable decodes guides locally, manages files and calls GTK3, Xlib, XCB and Tesseract directly. The overlay never reads game memory or sends game input.

[![Path of Bao in action. Follow the red passive ring, spot a missing support and compare a drop with Ctrl+C.](docs/ad/preview.webp)](docs/ad/path-of-bao.mp4?raw=true)

[Download the 15-second ad with sound](docs/ad/path-of-bao.mp4?raw=true) · 1080p at 60 fps · [Bloodshot film](docs/ad/bao_spot.blood.in) · [Baku 3D dial](docs/ad/dial.js)

## Run

On Arch, install `clang`, `gtk3`, `librsvg`, `fontconfig`, `libx11`, `libxcb`, `libxext`, `tesseract`, `tesseract-data-eng` and `curl`. Install [Blood](https://github.com/anomalyco/blood#get-started) and ensure `blood` is on PATH. The manifest pins 0.0.22.

```sh
blood build -o path-of-bao
install -Dm644 -t "${XDG_DATA_HOME:-$HOME/.local/share}/path-of-bao/fonts" assets/fonts/*
install -Dm644 assets/icon.svg "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/path-of-bao.svg"
gtk-update-icon-cache -ft "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
./path-of-bao --fetch-tree
./path-of-bao --fetch-gems
./path-of-bao
```

The app loads Anton and OpenMono privately from the data directory and falls back to system fonts if needed. The bundled fonts were decompressed from [Blood’s site assets](https://github.com/anomalyco/blood/tree/625e8c74f8938a2f727e59770f5039bdccac9a8c/site/vendor/landing-base/public/fonts). Their SIL Open Font Licenses are in `assets/fonts`.

Run `--fetch-tree` once, including when upgrading from an older names-only cache. It uses `curl` to download the pinned [PoB2 1.0](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/b949cfcb0de85effa68285cc86835b081a545258/src/TreeData/1_0/tree.json) and [0.4](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/b949cfcb0de85effa68285cc86835b081a545258/src/TreeData/0_4/tree.json) trees, verifies their hashes and caches names, positions and connections. Unsupported versions, PoE1 and unmapped nodes remain available in **List**. Run `--fetch-gems` once to verify and cache the [PoB2 1.0 gem names](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/b949cfcb0de85effa68285cc86835b081a545258/src/Data/Gems.lua) for skill scans. These two commands use pinned, hash-checked downloads. Scanning and following characters work offline.

For optional Skills artwork and descriptions, install `python-lxml`, `python-pillow` and `python-requests` on Arch, then run `python tools/fetch_gem_art.py` and reopen the app. This caches current [PoE2DB skills](https://poe2db.tw/us/Skill_Gems) and [supports](https://poe2db.tw/us/Support_Gems) with planner aliases from the pinned PoB gem data. Art and descriptions can change with game updates. Rerun the command to refresh them. Missing artwork falls back to initials. The manager reads the local cache at startup and hovering works offline.

Use **Main** or **Swap** in Gear to view one weapon set at a time. Shared equipment stays visible. The pane and HUD label recognized two-handed weapons. In planner builds, `Weapon2` is the swap set, not a second hand. Progress counts only the selected set and level-appropriate gear. Earlier and later weapon rows are hidden when a current weapon is available; other out-of-range items are dimmed. Checks are preserved when switching sets or leveling up. If the level is unknown, all level ranges stay available.

For offline Gear icons, use the same Python dependencies and run `python tools/fetch_gear_art.py`, then reopen the app. This caches common leveling items from [PoE2DB](https://poe2db.tw/us/Helmets). Add `--all` to fetch more bases and uniques across the supported categories. Cards try the item name or the base on the first line of the planner note, then representative slot art, then a built-in symbol. No guide data is sent.

**The overlay is optional.** Leave the manager running on another i3 workspace or monitor. Tracking, linked exports and focused-game scans continue with the overlay hidden. Closing the manager stops the app. Choose **Help** in the top bar for the in-app guide to character tracking, gem changes, scans and shortcuts. Press **Esc** or click outside the menu to close it.

## Import and refresh a guide

Use **Paste code / URL** for a PoB export or a link of the form `https://pobb.in/<id>`. Only links trigger a download. The app requests the raw export with an eight-second timeout, a 2 MiB limit and no redirects.

**Open build** accepts XML, text codes, PoE2 planner files and multi-stage planner ZIPs such as Mobalytics exports. ZIPs are read in archive order without extracting files to disk. Keep each archive under 6 MiB with at most 40 compatible `.build` or planner `.json` files for the same class, 2 MiB per file and 8 MiB expanded in total. The file chooser includes discovered PoB directories. Set `BAO_POB_BUILDS` to an absolute directory to add another shortcut.

Use **Refresh** to review additions and removals from the original file or link. Accepting a revision keeps the previous guide. Unique, unchanged rows in the same named stage keep their checks and overrides even if reordered. Review changed and duplicate rows manually. Previously used revisions restore their own progress. A pasted code alone has no refresh source.

To start with a specific guide, use `./path-of-bao --hud "/path/to/guide.build"`.

The progress bar and guide transitions use [Blood’s motion library](https://github.com/anomalyco/blood/tree/v0.0.22/pkg/motion). For immediate changes without springs or fades, run `BAO_REDUCED_MOTION=1 ./path-of-bao`.

## Characters and builds

1. Choose **Character** or use **+ New** with the exact in-game name. The previous guide and checklist are available under **Unassigned**.
2. Paste a code, open a guide or choose from **Build**. Builds already associated with this character come first. A **+** before a build means it will start a separate checklist for this character. Importing the same source again restores its progress.
3. Each character remembers its last build. Each character and build pair keeps independent rows, stages and checks. Choosing a character with neither a build nor a snapshot hides the HUD and releases navigation shortcuts.

![Path of Bao manager showing skill links, gear checks and the passive route for a sample Stormweaver build](assets/screenshots/manager.png)

At startup and when selecting **Game folder**, Path of Bao reads PoE2’s `active_builds` from `poe2_production_Config.ini`. It imports available local files from `BuildPlanner` and keeps the characters even when their files are missing. Choosing another guide overrides the planner selection. These actions leave the game files untouched.

**Tracking starts automatically** when you launch Path of Bao, including after upgrading from a version with Follow turned off. With the game focused, **C** (Character), **G** (Skills) and **P** (Passives) each trigger one scan. The app reads the last 4 MiB of the client log for known characters’ last observed levels and classes, then checks for new lines every half second. For the Lutris layout it looks for `logs/Client.txt` in the Wine prefix. Override the path with `BAO_CLIENT_LOG=/absolute/path/to/Client.txt`. Detection uses English system messages. The app saves the resulting levels, classes and guide progress. It does not store log lines or chat.

A fresh level-up or death notice for a saved character switches to their build. The highest matching level label in each section, such as `Level 15`, `Lv 30` or `Levels 35–45`, selects the stage. Other stages remain manual. Historical messages never switch profiles.

## Overview and gear

Open **Overview** in the top bar for prioritized next steps, upcoming milestones and a comparison of saved character stats with guide targets. Check the export date before making decisions. A dash means the value is unavailable. The two builds may use different skills, buffs or calculation settings.

- Use **Link export** for your own PoB2 build or character JSON. Relink once if you previously used Link gems. Gear checks use the saved equipment, including supported base names, uniques and modifier requirements. Each matching gear card lists the individual checks. Unrecognized text or ambiguous slots can require manual confirmation. Use the switch to override a result and **AUTO** to resume detection.
- With the HUD visible and the game focused, hover an item and press **Ctrl+C**. The overlay reads the clipboard once after a short delay and previews English item text for up to 12 seconds. Navigate to dismiss it. **Compare copied item** in Overview also works with the HUD hidden. Compare the slot, matching requirements and possible attribute or resistance losses. These estimates cover recognized modifiers only.
- Choose **Find Upgrade** on an active gear card. Review the league, category, maximum level, budget and required or optional modifiers. Check the unmapped requirements before choosing **Open trade search**. This opens the official site in your browser. Path of Bao never fetches listings or places orders.
- For a recalculation, link your character's PoB2 XML or export code and choose **Simulate in PoB2**. Try a copied item, runes, supports, passives or a respec. The optional [local engine](SIMULATIONS.md) uses private temporary copies of the export and any requested item text. Normal comparisons do not save the clipboard. Character JSON alone cannot run simulations.

## Following a passive tree

Skills, Gear and Passives share one page. Click a section heading or a row to focus it in the compact HUD. Each section has its own stage selector when multiple stages exist. Drag the dividers to resize the panes. Divider positions survive stage and build changes until you quit.

Choose **Show Notes** beside the build title to read the author's notes in a resizable panel on the right. **Hide Notes** gives the full width back to the guide. HUD shortcuts skip Notes while the panel is closed. A notes-only guide opens full width.

- A red ring marks the next reachable point. Red nodes are already taken and white nodes are planned. Scroll over the map to zoom around the pointer or use **−** and **+**. Drag the background to pan. **Center** returns to your selection and **Overview** fits the route on screen. Click a planned node to inspect it, **Next** to return to the recommendation, or **Ascendancy** to inspect a separate ascendancy point.
- Spend the point in game and leave the tree open. The overlay updates when the client confirms the allocation. For manual tracking, click **Mark taken** or press **Ctrl+Alt+Enter** with Passives focused in the HUD. To correct a manual check, select the node and choose **Undo**, or toggle it in **List**.
- The app prefers points connected to your most recently checked node. It uses guide order to break ties or pick another branch at a dead end. A PoB export can contain a final set of nodes without an author-specified leveling order. Review refunds, weapon-set changes and disconnected nodes in **List**. The app never spends a point for you.

Choose **Next 3**, **Next 5** or **Next 10** to preview shared points in gold. The number limits the preview. Check your available points in game. Hover the summary for effects and planned refunds. Hover a node to inspect its cost and any shorter route outside the guide. Enter a name or effect and press **Find** repeatedly to cycle through this layer, starting with guide matches. **Center** returns to your selection. Previewing leaves progress unchanged.

![Passives HUD with a red ring around Elemental Force, the next point above Elemental Damage](assets/screenshots/passives-hud.png)

### Track new points without reopening the tree

1. Select your character, build and passive stage. After a detected login, confirm your character using **C** in game or the character picker. Passive notices do not include your character name.
2. Allocate or refund points in PoE2 as usual. Path of Bao reads fresh success messages from `Client.txt`, matches their IDs to the active stage and saves the checks for this character and build. The HUD and manager focus Passives and show the next reachable point. This also works with the HUD hidden or the tree zoomed in. No screenshot or extra keypress is needed.
3. If a point is missing, check **Game folder** and the English client log path above. Use **List** to correct individual entries or scan the tree for points spent before tracking began. **Undo scan** preserves checks later confirmed by the log.

When the log confirms a later point, Path of Bao checks missing regular passives along the shortest planned path back to your connected tree. If two paths are equally short, it leaves the gap for you to review in **List**. You can correct inferred checks there if you took a different route.

Tracking skips historical messages, unresolved logins, off-plan points and ambiguous matches. A confirmed refund clears a regular check or completes a planned **Refund** step. Check weapon sets, reassignments, inherited points and linked exports separately. For numeric PoB nodes, run `path-of-bao --fetch-tree` and restart if the tree data is missing.

### Scan allocated passives

1. Select or scan the correct character and build. The passive tree itself does not identify your character.
2. Press **P** to open the in-game passive tree and scan it. Zoom out until the central portrait, the bright star on its rim and a continuous path of at least three allocated regular nodes are visible. Move the pointer away from the path to dismiss tooltips.
3. If you adjusted the view, press **Ctrl+Alt+G** to scan the current view. Path of Bao matches the star, portrait and lit node positions against the build's tree, checks the matching planned passives, and focuses the next reachable point. Review the result in **List**. **Undo scan** removes just the checks added by the most recent scan that added points to this character and build.

Only regular passives connected to the visible start can be detected. Partly hidden paths, different tree versions, very small nodes, search highlights and unusual display settings can cause misses or false matches. Clear any search, adjust the zoom and scan again. Scans never uncheck points. Correct individual checks manually after a refund. Check ascendancy and weapon-set changes separately.

Level-ups can change the stage. Skill scans do not update passive progress. If you link character JSON containing `character.passives.hashes`, those nodes count as taken for that character until the snapshot changes. Free starting nodes do not count toward progress. Manual checks remain separate for each character and build.

## Login and equipped gems

Show the overlay before logging in. When the English PoE2 log records a login connection followed by the first instance, the HUD asks which saved character you chose. Scan your character as described below or hold **Ctrl+Alt**, cycle with **Left / Right** and press **Enter** to confirm. With the HUD hidden, press **C** in game or use the manager’s character picker. A zone change alone won't trigger the prompt. If you change characters without reconnecting to the login server, use the picker.

The login lines do not include your name or equipped gems. Direct account access requires [a registered GGG application](https://www.pathofexile.com/developer/docs). Path of Bao works locally and does not ask for credentials.

### How gem changes are detected

The PoE2 logs tested here recorded passive changes but provided no reliable gem equip or removal notices. Path of Bao compares two kinds of updates separately for each character.

- **Skills scans** compare visible names. **Newly visible** and **Out of view** can also result from scrolling or text recognition. **Support visible** reports a newly recognized support or link. For example, **Chain → Arc** means Chain was visible in Arc’s sockets. Moving Chain to Spark updates the link even if the same gems stay visible. A support can disappear from the scan when its socket becomes unreadable. This never counts as an unequip.
- **Link export** compares successive valid snapshots from your character export. The first sets the baseline. Refresh the same file after changing gems. The manager and visible HUD report **Equipped** and **Unequipped** for changes in skill and support counts. Moving a support between skills or changing only its level, quality or notes does not count as a swap. The snapshot changes only when the file is refreshed.

### Scan the focused game

1. Save the exact name of each character in the manager. Press **C** in game to open **Character**. A unique match selects that profile and its last build. After a detected login, confirm or scan your character before scanning skills. A matching level-up or death also resolves the login automatically.
2. Press **G** to open **Skills**. Once Path of Bao reads a skill name, it checks the visible support sockets in the same image. **No hover is needed** for recognizable icons. Leave the panel open. Left-click, right-click or drag gems into or out of the left Skills panel. Path of Bao waits 350 ms after release, then reads skill names, socket icons and any visible support tooltip. Rapid clicks can share one scan. Look for green ticks on the support gems under each skill in the **Skills** pane.
3. Press **Ctrl+Alt+G** with Skills still open to start scanning again after switching windows, opening chat, pressing Escape or Space, changing panels, or a missed read. You can also use it after scrolling. If a support is missing, scan once with the skill name and sockets visible. Then hover the support and press **Ctrl+Alt+G** again without scrolling. Empty scans preserve the previous result.
4. Check the result against the panel. The scanner expects English text, Latin character names of at least three letters or digits, and the default left-side keyboard and mouse layout. UI scaling, letterboxing, scrolling and obscured text can cause misses. Icon matching needs a game window at least 600 pixels tall. Use a linked export to confirm the full setup, including tiers, levels and off-screen skills.

### Compare skill links

Each skill has one row of support gems in guide order. A green **✓** means Path of Bao found that support linked to this skill. An unticked gem is still unconfirmed. A **+** marks an extra support after the planned gems. The HUD uses the same marks.

![Orb of Storms in the Skills HUD with a tick beside Shock Conduction and no tick beside Arcane Surge](assets/screenshots/skills-hud.png)

Hover over a gem in the manager for its name, source, levels, quality, notes and cached description when available. Empty circles are placeholders. They don’t indicate how many sockets you’ve unlocked. If the row extends past the pane, hold **Shift** and scroll over it.

- **Complete** means one copy of the active skill has every planned support for your current level. Extra supports are fine. **Partial** means the skill was found but at least one planned link is missing or unreadable. **Not detected** means there is no unambiguous match. Only current-level rows count. If your level is unknown, all ranges are shown and duplicate matches stay manual.
- Flip the switch or use **Ctrl+Alt+Enter** in the HUD to override a row. **AUTO** returns it to detection. Existing manual checks stay in place for that character, build and stage.
- A scan updates visible groups and remembers skills that scroll out of view. A fresh linked export replaces those observations and can confirm removals. Later scans update the skills they see. Scans match support families, while exports compare tiers.
- Extra skills and supports with unknown links appear at the end of the list as read-only rows. If the guide has no planned skills, the Skills pane shows the available snapshots directly.

The same support can appear under multiple skills. A match on one skill only ticks that skill’s copy. The scanner pairs each socket with the skill heading directly above it. If a tooltip covers the heading, the scanner can reuse the previous heading when the active skill icon, support artwork and socket position still match. **Link unknown** means the scanner saw a support without a clear match to a skill, for example from a tooltip alone or a cropped row. Show the skill name and sockets together and press **Ctrl+Alt+G** to try again. Older scans have no link data until you rescan.

The offline scanner compares the sockets against 540 fingerprints derived from [PoE2DB support icons](https://poe2db.tw/us/Support_Gems). It skips unknown artwork and close matches. For 33 icons shared by different support families, such as Rapid Attacks and Frantic Rapid Attacks, it needs the hovered gem’s tooltip to confirm the name. You may need to confirm again after a swap, a restart or a change in panel position. A linked export can distinguish gems with identical artwork.

Both scan modes work with the HUD hidden. The scanner checks the standard unmodified **C**, **G** and **P** keys while the game has focus. It waits 350 ms for the panel to appear. Holding a key or mouse button does not repeat the scan. Switching windows cancels pending scans. Closing a panel with the same key can also trigger a scan. The scanner suppresses panel shortcuts during chat opened with Enter. Use Escape to clear that state if Enter served another purpose. For remapped controls use **Ctrl+Alt+G**.

[GGG’s overlay rules](https://www.pathofexile.com/developer/docs) limit screen reads to one per manual keypress. They don’t explicitly address mouse buttons. Path of Bao treats a manual mouse button press in Skills as a trigger for at most one capture. It never sends input to the game or captures on a repeating timer. It briefly hides the HUD and reads the focused game window in memory. Only matched names, categories, skill links and recognized guide checks are saved. Screenshots and raw OCR text are never stored or uploaded. Login and log events never trigger a capture.

### Link a character export

**Link export** watches one file at a time and saves the available skills, equipment and PoB statistics for each character.

- **Path of Building 2** — Import your actual character into PoB, save the XML or put its exported code in a text file, select the matching character in Path of Bao and click **Link export**. Choose that file. The active skill set stays bound to this character. Refresh the character in PoB and save to the same path to update. A planned guide can look identical to a character export, so only link a build that reflects what you have equipped.
- **Character JSON** — If you already have a local [Get Character response](https://www.pathofexile.com/developer/docs/reference#characters) for PoE2, choose its JSON file. The initial link opens the named character. On subsequent file changes, Path of Bao switches profiles automatically when `character.current` is true. The file must include `character.skills`, with supports inside each skill’s `socketedItems`. An external source must keep this file up to date. Path of Bao does not fetch it.

The app checks the linked file every two seconds. An unchanged file cannot identify a new login. Missing or incomplete exports leave the last valid snapshot in place. Use **Link export → Stop watching** to disconnect the file and keep saved snapshots. Viewing equipped skills leaves your planned skills and checklist intact.

## Overlay controls

Switch to the game and press **Ctrl+Alt+B**. The overlay appears on the visible game's monitor or at the right of the primary display if the game isn't visible. Toggle again to reposition after changing monitors. Only run one instance at a time.

| Hold Ctrl+Alt and press | Action |
| --- | --- |
| B | Show or hide the overlay |
| G | Scan Character, Skills or the passive tree once in the focused game |
| Left / Right | Cycle guide sections |
| Page Up / Page Down | Change the selected section's stage |
| Up / Down | Move between entries |
| Enter | Check or uncheck a guide entry |
| Home / End | Scroll long details |

Navigation shortcuts are global while the overlay is visible. Closing the manager releases the shortcuts. Profiles, selections and progress live in `$XDG_STATE_HOME/path-of-bao/state.json` (normally under `~/.local/state`). Each distinct guide source is stored once in a sibling `.guide` file. Keep the whole directory private and back it up together.

## Install files in the game

Confirm the detected settings folder under **Documents → My Games**. Lutris prefixes and the local Documents folder are checked, with preference for PoE2. Use **Game folder** for another prefix. Choose **Install .build / .filter** and select an existing file.

- A PoE2 `.build` goes into `BuildPlanner/`. Open the planner in game to use it. [PoB2 has its own planner exporter](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Modules/BuildExportPoE2.lua). Importing a clipboard code by itself only updates the overlay.
- A [local loot filter](https://github.com/NeverSinkDev/NeverSink-Filter-for-PoE2#how-to-install) goes directly in the settings folder. Select or reload it in the game options. Bundled sound files and ZIP archives are outside this importer.

Existing files are never replaced. Rename a new file to keep both versions. The destination filesystem must support hard links for atomic installation. Basic file checks cannot guarantee compatibility with every game patch.

## Optional AI client access

Run `./path-of-bao --report` for a read-only JSON summary of the saved selection. To use it from an MCP client, configure a local stdio server with command `uv` and arguments `run`, `--script`, and the absolute path to `tools/bao_mcp.py`. It uses the executable in the repository root unless you set `BAO_BINARY` to another absolute path.

The server provides `next_steps`, `character_stats`, `equipment`, `skill_links` and the `review_build` prompt. The client can share results with its AI provider. Only enable this in a client you trust. Treat imported guide text as data and check the source date before acting on suggestions.

## Verify

```sh
blood check && blood lint && blood build -o path-of-bao
BAO_TEST_X11=1 xvfb-run -a blood test --engine native
ruff check tools && ruff format --check tools
uv run --with mcp==1.30.0 --with mypy mypy --strict tools/bao_*.py tools/test_bao_*.py
uv run --with mcp==1.30.0 python tools/test_bao_mcp.py
python -m unittest tools.test_bao_sim
```

The desktop test needs a disposable X11 display. It takes the clipboard and grabs shortcuts to verify import, progress, login confirmation, OCR on an offscreen label, snapshot refresh, simultaneous sections, passive routing and click-through behavior. Installation tests use temporary game folders. A plain `blood test` runs without accessing your desktop.
