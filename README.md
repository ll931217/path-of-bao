# Path of Bao

Follow a Path of Building guide in a click-through GTK overlay on Linux with i3 and X11. The application and its tests are written in [Blood](https://github.com/anomalyco/blood). One native executable decodes guides locally, manages files and calls GTK3, Xlib and XCB directly. The overlay never reads game memory or sends game input.

## Run

On Arch, install `clang`, `gtk3`, `fontconfig`, `libx11`, `libxcb` and `libxext`. Install [Blood](https://github.com/anomalyco/blood#get-started) and ensure `blood` is on PATH. The manifest pins 0.0.22.

```sh
blood build -o path-of-bao
install -Dm644 -t "${XDG_DATA_HOME:-$HOME/.local/share}/path-of-bao/fonts" assets/fonts/*
install -Dm644 assets/icon.svg "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/path-of-bao.svg"
gtk-update-icon-cache -ft "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
./path-of-bao --fetch-tree
./path-of-bao
```

The app loads Anton and OpenMono privately from the data directory and falls back to system fonts if needed. The bundled fonts were decompressed from [Blood’s site assets](https://github.com/anomalyco/blood/tree/625e8c74f8938a2f727e59770f5039bdccac9a8c/site/vendor/landing-base/public/fonts). Their SIL Open Font Licenses are in `assets/fonts`.

The optional `--fetch-tree` command uses `curl` to download the [PoB2 1.0 passive tree](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/b949cfcb0de85effa68285cc86835b081a545258/src/TreeData/1_0/tree.json), verify the download with Blood and cache node names. Other tree versions, PoE1 and unknown nodes show IDs. All other functions work offline.

Open the manager on a separate workspace or monitor and leave it running. Copy the export code from Path of Building and click **Paste PoB code**. This also accepts long or multiline exports. Links require the underlying code. **Open build** also accepts local XML, text codes and PoE2 planner files. To start with a specific guide, use `./path-of-bao --hud "/path/to/guide.build"`.

The progress bar and guide transitions use [Blood’s motion library](https://github.com/anomalyco/blood/tree/v0.0.22/pkg/motion). For immediate changes without springs or fades, run `BAO_REDUCED_MOTION=1 ./path-of-bao`.

## Characters and builds

1. Choose **Character** or use **+ New** with the exact in-game name. The previous guide and checklist are available under **Unassigned**.
2. Paste a code, open a guide or choose from **Build**. Builds already associated with this character come first. A **+** before a build means it will start a separate checklist for this character. Importing the same source again restores its progress.
3. Each character remembers its last build. Each character and build pair keeps independent rows, stages and checks. Choosing a character without a build hides the HUD and releases navigation shortcuts.

At startup and when selecting **Game folder**, Path of Bao reads PoE2’s `active_builds` from `poe2_production_Config.ini`. It imports available local files from `BuildPlanner` and keeps the characters even when their files are missing. Choosing another guide overrides the planner selection. These actions leave the game files untouched.

**Follow** is optional. The app reads the last 4 MiB of the client log for known characters’ last observed levels and classes, then checks new lines every two seconds. For the Lutris layout it looks for `logs/Client.txt` in the Wine prefix. Override the path with `BAO_CLIENT_LOG=/absolute/path/to/Client.txt`. Only English system level-up lines are recognized. The app saves the resulting levels and classes, never the log or chat.

With Follow on, a new level-up for a saved character switches to their build. The highest matching level label in the current section, such as `Level 15`, `Lv 30` or `Levels 35–45`, selects the stage. Other stages remain manual. Select the character yourself on login or character change. Loading planner files and historical level messages cannot reliably identify the current player.

## Overlay controls

Switch to the game and press **Ctrl+Alt+B**. The overlay appears on the visible game's monitor or at the right of the primary display if the game isn't visible. Toggle again to reposition after changing monitors. Only run one instance at a time.

| Hold Ctrl+Alt and press | Action |
| --- | --- |
| B | Show or hide the overlay |
| Left / Right | Cycle skills, gear, passives and notes |
| Page Up / Page Down | Change the selected section's stage |
| Up / Down | Move between entries |
| Enter | Check or uncheck the current entry |
| Home / End | Scroll long details |

Navigation shortcuts are global while the overlay is visible. Closing the manager releases the shortcuts. Profiles, selections and progress live in `$XDG_STATE_HOME/path-of-bao/state.json` (normally under `~/.local/state`). Each distinct guide source is stored once in a sibling `.guide` file. Keep the whole directory private and back it up together.

Checklist completion is manual. The guide uses available skill and item sets, equipped slots, tree specifications and note paragraphs. Passive changes compare successive specifications. Exported node IDs do not imply a leveling order. The overlay does not simulate damage or reconstruct an interactive tree.

## Install files in the game

Confirm the detected settings folder under **Documents → My Games**. Lutris prefixes and the local Documents folder are checked, with preference for PoE2. Use **Game folder** for another prefix. Choose **Install .build / .filter** and select an existing file.

- A PoE2 `.build` goes into `BuildPlanner/`. Open the planner in game to use it. [PoB2 has its own planner exporter](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/src/Modules/BuildExportPoE2.lua). Importing a clipboard code by itself only updates the overlay.
- A [local loot filter](https://github.com/NeverSinkDev/NeverSink-Filter-for-PoE2#how-to-install) goes directly in the settings folder. Select or reload it in the game options. Bundled sound files and ZIP archives are outside this importer.

Existing files are never replaced. Rename a new file to keep both versions. The destination filesystem must support hard links for atomic installation. Basic file checks cannot guarantee compatibility with every game patch.

## Verify

```sh
blood check && blood lint && blood build -o path-of-bao
BAO_TEST_X11=1 xvfb-run -a blood test --engine native
```

The desktop test needs a disposable X11 display. It takes the clipboard and grabs shortcuts to verify import, progress and click-through behavior. Installation tests use temporary game folders. A plain `blood test` runs without accessing your desktop.
