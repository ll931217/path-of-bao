# Path of Bao

Follow a Path of Building guide in a click-through GTK overlay on Linux with i3 and X11. A small [Blood](https://github.com/anomalyco/blood) program decodes export codes locally. Python handles the XML, planner files, GTK controls and X11 shortcuts. The overlay never reads game memory or sends game input.

## Run

On Arch, install `clang`, `gtk3`, `python`, `python-gobject` and `python-xlib`. Install [Blood](https://github.com/anomalyco/blood#get-started) and ensure `blood` is on PATH. The manifest pins 0.0.22.

```sh
blood build -o bao-decode
./overlay.py --fetch-tree
./overlay.py
```

The optional second command downloads the [PoB2 1.0 passive tree](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/b949cfcb0de85effa68285cc86835b081a545258/src/TreeData/1_0/tree.json), verifies its digest and caches node names. Other tree versions, PoE1 and unknown nodes show IDs. All other functions work offline.

Open the manager on a separate workspace or monitor and leave it running. Paste the **export code** from Path of Building and press Enter. Long or multiline pastes import immediately. Links require the underlying code. **Open build** also accepts local XML, text codes and PoE2 planner files. To start with a specific guide, use `./overlay.py --hud "/path/to/guide.build"`.

Switch to the game and press **Ctrl+Alt+B**. The overlay appears on the visible game's monitor or at the right of the primary display if the game isn't visible. Toggle again to reposition after changing monitors. Only run one instance at a time.

| Hold Ctrl+Alt and press | Action |
| --- | --- |
| B | Show or hide the overlay |
| Left / Right | Cycle skills, gear, passives and notes |
| Page Up / Page Down | Change the selected section's stage |
| Up / Down | Move between entries |
| Enter | Check or uncheck the current entry |
| Home / End | Scroll long details |

Navigation shortcuts are global while the overlay is visible. Closing the manager releases the shortcuts. The last source, chosen folder and per-build checks are saved in `$XDG_STATE_HOME/path-of-bao/state.json` (normally under `~/.local/state`). Treat this file as private.

Progress is manual. The guide uses available skill and item sets, equipped slots, tree specifications and note paragraphs. Passive changes compare successive specifications. Exported node IDs do not imply a leveling order. The overlay does not simulate damage or reconstruct an interactive tree.

## Install files in the game

Confirm the detected settings folder under **Documents → My Games**. Lutris prefixes and the local Documents folder are checked, with preference for PoE2. Use **Game folder** for another prefix. Choose **Install .build / .filter** and select an existing file.

- A PoE2 `.build` goes into `BuildPlanner/`. Open the planner in game to use it. [PoB2 has its own planner exporter](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Modules/BuildExportPoE2.lua). Importing a clipboard code by itself only updates the overlay.
- A [local loot filter](https://github.com/NeverSinkDev/NeverSink-Filter-for-PoE2#how-to-install) goes directly in the settings folder. Select or reload it in the game options. Bundled sound files and ZIP archives are outside this importer.

Existing files are never replaced. Rename a new file to keep both versions. The destination filesystem must support hard links for atomic installation. Basic file checks cannot guarantee compatibility with every game patch.

## Verify

```sh
blood test && blood check && blood lint && blood build -o bao-decode
ruff check && ruff format --check
uvx mypy --check-untyped-defs --ignore-missing-imports .
BAO_TEST_X11=1 xvfb-run -a python -m unittest
```

The X11 test uses an isolated display and temporary settings. It checks the popup input region, clipboard import, navigation and both file destinations.
