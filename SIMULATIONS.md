# Local PoB2 simulations

Use an export of the character you play. The report reflects that export's main skill, weapon set, level and configuration. Re-export after changing equipment. Neither scans nor an author's target guide establish your current damage.

## One-time setup

Install Python 3.11+, Git and LuaJIT (Arch packages `python git luajit`). The adapter runs local Python and Lua code from two trusted directories. Use a dedicated clean checkout of [Path of Assistant](https://github.com/ariftahab/path-of-assistant) at the tested revision. The adapter checks the checkout's HEAD for compatibility. Local modifications still execute.

```sh
export BAO_ASSISTANT_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/path-of-bao/engines/assistant"
git init "$BAO_ASSISTANT_DIR"
git -C "$BAO_ASSISTANT_DIR" fetch --depth=1 https://github.com/ariftahab/path-of-assistant.git be993d448ebd7ede17da2131022a19278eb7139e
git -C "$BAO_ASSISTANT_DIR" checkout --detach FETCH_HEAD
```

Set `POB2_INSTALL_DIR` to an existing [PoB2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) installation containing `Launch.lua` or `src/Launch.lua`. The backend also detects common Linux installation paths. For a separate copy of the tested version use

```sh
export POB2_INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/path-of-bao/engines/pob"
git clone --depth 1 --branch v0.28.0 https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2.git "$POB2_INSTALL_DIR"
```

The adapter discovers the two directories above automatically. For other paths, keep the two environment variables in the session launching the adapter. Each invocation runs a separate local PoB2 worker with temporary settings and gem cache. It requires no Path of Assistant web server, login, AI provider or network access after setup.

## Run from Overview

The repository build finds `tools/bao_sim.py` alongside the executable. If you installed the binary separately, install the adapter too.

```sh
install -Dm755 tools/bao_sim.py "${XDG_DATA_HOME:-$HOME/.local/share}/path-of-bao/tools/bao_sim.py"
```

Select your character and use **Link export** to choose its PoB2 XML or code file. Open **Overview → Simulate in PoB2**, choose a calculation and press **Simulate**. For a copied item, press **Ctrl+C** over the item in game first. A new selection or changed export invalidates an older result.

## Try a change

From the Path of Bao source directory, substitute your own XML or PoB2 export-code file for `hero.xml`. Build files must be regular files up to 8 MiB. For item comparisons, save the English Ctrl+C item text to `drop.txt` or supply it on standard input (64 KiB maximum).

```sh
python tools/bao_sim.py item hero.xml --item-file drop.txt
python tools/bao_sim.py rune hero.xml --slot "Weapon 1"
python tools/bao_sim.py support hero.xml --skill Spark
python tools/bao_sim.py passive hero.xml --points 5 --goal dps
python tools/bao_sim.py respec hero.xml --points 3 --goal ehp
```

- Item reports show each compatible active slot, including separate ring alternatives. Resistance totals are uncapped. Inspect any unsupported modifiers and verify attribute requirements in game.
- Omit `--slot` or `--skill` to examine active socketed items or the top linked damage skills. Socket availability, conditional effects and utility supports need human review.
- Passive recommendations can leave your guide. Choose 1–15 points and a goal of `dps`, `ehp` or `no_loss`. The search tests a limited set of changes and recalculates the proposed plan. Review each refund and the reported trade-offs before spending points.

The adapter never edits your export or applies the proposed change. To test all five calculations against a synthetic Spark character, run `BAO_TEST_SIM=1 python -m unittest tools.test_bao_sim` with both checkouts configured.
