# MaksForge mods for World of Tanks

Free mods for World of Tanks, each installed on its own.

| Mod | What it does |
| --- | --- |
| [Gunner HUD](mods/gunner-hud/) | Aim timer with the dual accuracy cooldown, reload times for every shell, magazine damage, gun heat and an armor penetration estimate |
| [Battle Profit](mods/battle-profit/) | Shows what each battle really earned after repairs, ammunition and consumables: in the garage, during the next battle and on the results screen. The pop-ups in the garage and during the next battle also show the experience |
| [Garage Filter Extras](mods/garage-filter-extras/) | Hides rented tanks from the garage and can show only tanks that are not premium |
| [Equipment Finder](mods/equipment-finder/) | Shows on each equipment card which of your other tanks carry that piece when the depot has none |
| [Mouse and Zoom](mods/mouse-and-zoom/) | Sets mouse sensitivity as exact numbers and lets you choose your own sniper zoom steps |
| [Crew Auto Return](mods/crew-auto-return/) | Turns on the game's own crew Auto Return for all your tanks, and for new ones after their first battle |
| [Ping Distance](mods/ping-distance/) | Keeps the distance visible on map position pings, not only while aiming at them |

Download a mod from the [releases](https://github.com/maks-sredniawa/wot-mods/releases); its page above says how to install it and what else it needs.

## Working on the mods

Needs `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`).

```sh
./test.sh                     # every mod's tests, or ./test.sh <mod> for one
./build.sh <mod>              # dist/<mod id>_<version>.wotmod
python3 new-mod.py --slug <slug> --name "<Name>" --description "<One sentence.>"
```

- **One folder per mod** in `mods/`, with its own `README.md`, `src/` and `tests/`. Its version is in `src/meta.xml`.
- **Release:** bump that version, merge, then push the tag `<mod>-v<version>`, for example `ping-distance-v0.1.0`. Only that mod is released.
- **A new game version:** run the Claude Code skill `/update-wot-mods`. It checks the game code the mods use, installs them and uploads them to WG Mods.
- **A new mod** starts from `template/`, which writes one line to `game.log` and has a config file and tests. Then write the mod, add the game modules it imports to `tests/game_stubs.py`, fill in its README and add it to the table above.
- **Names:** files, package and log prefix carry `maksforge_<slug>` or `maksforge.<slug>`, because every installed mod shares the `gui.mods` package.
- **Python 2.7:** the code must compile there; the tests also run on Python 3.
- **Never crash the client:** wrap every game hook in `try`/`except Exception: LOG_CURRENT_EXCEPTION()`.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

MIT licence. These are free fan-made mods by MaksForge. They are not affiliated with or endorsed by Wargaming.
