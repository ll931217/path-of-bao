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
blood check && blood lint && blood build -o path-of-bao
BAO_TEST_X11=1 xvfb-run -a blood test --engine native
```

The desktop test needs a disposable X11 display. It takes the clipboard and grabs shortcuts to verify import, progress and click-through behavior. Installation tests use temporary game folders. A plain `blood test` runs without accessing your desktop.
