# Battle Profit

A World of Tanks mod that shows the real credit profit of each battle, after repairs, ammunition and consumables, in a small pop-up in the garage.

When a battle's result comes in, a pop-up slides in on the right of the garage, beside the game's own notifications: green with your profit, or red with your loss. Beside it are the tank, the outcome, what you earned and what it cost.

- **Profit** is the credits earned minus automatic repair, ammunition and consumables, the same sum as the total in the game's own battle report. Gold and bonds are not counted, nor are directives that are bought again automatically.
- **Several battles** show one after another. A battle that ends while you are already in the next one shows when you are back in the garage, and so does one whose results screen the game opened first.
- **Costs not known yet:** the pop-up says *Counting costs* and never calls the earned credits profit.

The mod reads only your own battle results. It changes nothing in battle, and the game's own notification stays. The pop-up shows in the main garage; other garages (Onslaught, Frontline, events) don't have it.

## Install

1. Install [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface), which draws the pop-up. Most modpacks include it.
2. Copy `maksforge.battle_profit_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`.

## Settings

The mod writes `mods/configs/maksforge.battle_profit/config.json` the first time the client starts. Restart the client after editing it:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | Turns the mod off without uninstalling it |
| `seconds` | `6` | How long the pop-up stays, from 1 to 60 |

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh battle-profit                     # dist/maksforge.battle_profit_<version>.wotmod
./test.sh battle-profit
```

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `battle-profit-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
