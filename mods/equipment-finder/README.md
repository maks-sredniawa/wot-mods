# Equipment Finder

A World of Tanks mod for the equipment cards in the garage. When the depot has none of a piece but other tanks of yours carry it, the card says so: on how many tanks it is, and which ones.

- It covers standard, bond, bounty and experimental equipment. Each level of experimental equipment counts separately, as the game lists them.
- Every loadout of a tank counts, not only the selected one, and a tank is named once.
- Pieces already on the tank you are equipping, in any of its loadouts, show nothing.
- When not all names fit on the card, the rest is a number. The game's own tooltip on the card lists the tanks too, up to about 120 characters.

It only shows information. It never demounts, buys or moves equipment. It works in the main garage; other modes and their garages (Onslaught, Frontline, events) don't have it.

## Install

From [WG Mods](https://wgmods.net/), the download is a zip that includes OpenWG Gameface: extract it into your `World_of_Tanks` folder. From a GitHub release:

1. Install [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface), which draws the text on the cards. Most modpacks include it.
2. Copy `maksforge.equipment_finder_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`.

## Settings

The mod writes `mods/configs/maksforge.equipment_finder/config.json` the first time the client starts. Restart the client after editing it:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | Turns the mod off without uninstalling it |
| `only_when_depot_is_empty` | `true` | `false` shows the tanks also when the depot still has the piece |

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh equipment-finder                       # dist/maksforge.equipment_finder_<version>.wotmod
mods/equipment-finder/bundle.sh 2.4.2.2         # the same with OpenWG Gameface, as a zip for that game version
./test.sh equipment-finder
```

To bundle an already released file instead of a fresh build, pass its path as the second argument of `bundle.sh`.

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `equipment-finder-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
