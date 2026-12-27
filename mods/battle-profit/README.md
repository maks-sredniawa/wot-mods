# Battle Profit

A World of Tanks mod that shows the real credit profit of each battle, after repairs, ammunition and consumables: in the garage, during the next battle and on the results screen.

- **In the garage**, a small pop-up slides in beside the game's own notifications and adds the battle up like the game's financial report: what you earned, then repair, ammunition and consumables, then the profit or loss, and below it the experience. A battle whose profit you have already seen on the results screen doesn't pop up again.
- **During the next battle**, when the one you left early ends, a smaller one fades in under your team list for a few seconds, with the profit and the experience. It replaces the game's own notice, which shows only the credits earned.
- **On the results screen**, the big credits number is the profit (or the loss, and says which), with what you earned and what it cost below it. The game shows the experience there itself.

How it counts:

- **Profit** is the credits earned minus automatic repair, ammunition and consumables, the same sum as the total in the game's own battle report. Gold and bonds are not counted, nor are directives that are bought again automatically.
- **Experience** is the battle's total, the same number as in the game's own battle message and report, with every bonus in it.
- **Several battles** show one after another. A battle that ends while you are already in the next one shows again, with the exact profit, when you are back in the garage.
- **Bonuses** all count: premium, personal and clan reserves, events such as Holiday Ops, and credits from missions.
- **Costs during a battle:** the game hands out the exact results only in the garage. Until then the mod adds up the repair, ammunition and consumables payments the game reports. When it reports none, the pop-up says *about* and uses the average of your last ten battles in that tank, kept in `mods/configs/maksforge.battle_profit/costs.json`.
- **Costs not known yet:** the pop-up says *Counting costs* and never calls the earned credits profit.

The mod reads only your own battle results. The game's own notifications in the garage stay. All of this is for random battles and the main garage; other modes and their garages (Onslaught, Frontline, events) don't have it.

## Install

From [WG Mods](https://wgmods.net/), the download is a zip that includes OpenWG Gameface: extract it into your `World_of_Tanks` folder. From a GitHub release:

1. Install [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface), which draws the pop-up. Most modpacks include it.
2. Copy `maksforge.battle_profit_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`.

## Settings

The mod writes `mods/configs/maksforge.battle_profit/config.json` the first time the client starts. Restart the client after editing it:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | Turns the mod off without uninstalling it |
| `seconds` | `6` | How long the pop-up stays in the garage, from 1 to 60 |
| `battle_popup` | `true` | The pop-up during the next battle |
| `battle_seconds` | `5` | How long it stays there, from 1 to 60 |
| `hide_game_notice` | `true` | Hides the game's own notice about the previous battle once the mod's pop-up for that battle is on screen. If the pop-up does not appear, the game's notice shows a few seconds later, or as you leave the battle |
| `results_screen` | `true` | The profit on the results screen |

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh battle-profit                     # dist/maksforge.battle_profit_<version>.wotmod
mods/battle-profit/bundle.sh 2.4.2.2         # the same with OpenWG Gameface, as a zip for that game version
./test.sh battle-profit
```

To bundle an already released file instead of a fresh build, pass its path as the second argument of `bundle.sh`.

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `battle-profit-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
