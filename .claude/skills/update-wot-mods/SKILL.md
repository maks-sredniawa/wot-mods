---
name: update-wot-mods
description: Brings every mod in this repo to the World of Tanks version installed on this computer - checks the game code they use, fixes what broke, installs them in the game and uploads them to WG Mods. Use when the owner says "update the mods", "new WoT version" or "the game was updated".
---

Running this skill is the owner's go-ahead to release, install and upload to WG Mods. Work through the steps in one go; the skill can be run again at any time and only does what is still missing.

`wot.py` here means `.claude/skills/update-wot-mods/wot.py`, run from the top of the clone. The game folder comes from `WOT_DIR`, by default the Steam one.

## 1. See what is behind

On a clean, freshly pulled `main`, run `wot.py status`.

- The target is the **installed** version. A newer one exists only once Steam has updated the game.
- `NOT IN mods.json`: a mod with no WG Mods page. Update it everywhere else and name it in the report.
- `not public yet`: the mod's first version is still in review on WG Mods, so `stage` skips it.
- `NOT INSTALLED`: an earlier run could not install it because the game was open, or the update started a new mods folder. It is on the list for this run, even when WG Mods is up to date.
- Everything `installed` and `up to date`, and the baseline on the installed version: say so and stop.
- A newer OpenWG Gameface or GUIFlash than the pinned one: read its release notes. If they mention the new game version, move the pin, in the step 3 pull request: OpenWG Gameface's version, URL and checksum are in `openwg-gameface.sh` for every mod that bundles it, GUIFlash's version and checksum in `mods/gunner-hud/bundle.sh`.

Done when every mod is either installed and up to date or on the list for this run.

## 2. Check the game code

Run `./test.sh`, then `wot.py check`. It compares the game code, interface class names and pictures each mod uses with the baseline, the last version the mods were known to work on.

| Verdict | Meaning | Next |
| --- | --- | --- |
| `SAME` | Nothing the mod touches changed | **proven** |
| `NEARBY` | The files changed, but not the parts the mod uses | **proven** |
| `CHANGED` | A part it uses changed | `wot.py diff <module>`, then decide |
| `BROKEN` | Something it needs is gone | step 3 |
| `UNKNOWN` | This computer has no baseline | needs the game, step 4 |

For `CHANGED`, read each listed part against the mod's own code: arguments, return values, attribute names, when it is called. No effect on the mod makes it **proven**; write down why. Anything else goes to step 3.

The check sees only code the mods import or name. Values that arrive through objects (vehicle descriptors, battle results) show up only in the game, so a big update (the second number changed, such as 2.4 to 2.5) needs step 4 for every mod.

It does not read Flash files either. Close Enemy Alert draws with Flash classes, so whatever its verdict, it is **proven** only once both effects have been seen in a battle, or `battle.swf` still has the class named in `effects.py` with the circle methods, and `VehicleMinimapEntry.setGUILabel`.

Done when every mod on the list is proven, needs a fix, or needs the game.

## 3. Fix

One pull request per broken mod, with a test for the new behaviour and `<version>` raised in `src/meta.xml`, through the owner's normal reviews. Before merging, install the branch's build with `wot.py install --built <mod>` and get it through step 4. After merging, push the tag `<mod>-v<version>` and wait for its release.

Other mods do not wait for this one: carry on with the proven ones.

## 4. Install and try in the game

`wot.py install [mod...]` puts the released files into the game's and the modpack's folders. It refuses while the game runs: publish the proven mods first (step 5), then ask the owner to close the game. If it reports a missing dependency, the modpack has not been updated for this version yet: tell the owner to run its installer, then install again.

For a mod that needs the game, tell the owner in one or two plain sentences what to do there (its README says what it shows), then read `wot.py log`. **Proven** means its own lines are there from the new version, it showed what it should, and there are 0 errors.

Done when `wot.py status` says `installed` for every mod. If the owner cannot close the game now, end the report with what is still to install; the next run picks it up.

When no mod is broken, unknown or waiting for the game, run `wot.py accept`, which makes this version the baseline.

## 5. Upload to WG Mods

Upload only proven mods.

1. `wot.py stage [mod...]` downloads the released files, adds the dependencies and writes the plan. For a mod whose code changed, pass `--notes` with its changelog (English, then Russian) and a comment for the moderators; an unchanged mod keeps its version number and gets a standard text.
2. Start `wot.py serve` in the background.
3. In the Playwright MCP open `https://wgmods.net/modder-section/`. If signed out, use its Log in → Europe; when that asks for a password, it is the owner's to type.
4. Pass `publish.js` to `browser_evaluate` as it is: it only reports. When every line says `would upload` or `already there`, pass it again with `SEND = true`.
5. Read the moderators' comments at the bottom of `https://wgmods.net/<id>/edit/` for each uploaded mod, and put new ones in the report.

- `does not offer this game version yet`: WG adds it some hours after the update. Finish the rest and tell the owner to run the skill again later.
- `skipped, mod state 1` or `4`: an earlier upload is still in review. Leave it there and say so.
- `SKIPPED, no file from release`: that version was never released. Push its tag (step 3) and stage it again.
- An upload that FAILED: read the message and the mod's page before trying again, because the file may have arrived.

Done when `status` or the site shows every proven mod listed or in review for the installed version.

## 6. Finish

Stop `serve`, close the browser tab, delete `.playwright-mcp/`. Report per mod, in simple words: works or fixed, installed, on WG Mods (published or in review), and what is waiting for the owner.

A new mod goes into `mods.json` with its WG Mods id once it has a page there.
