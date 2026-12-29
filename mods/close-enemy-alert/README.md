# Close Enemy Alert

A World of Tanks mod that brightens the minimap icon of every spotted enemy close to your tank.

When a spotted enemy comes within 150 m of you, the dark outline and class stripes of its minimap icon light up in the enemy colour (red, or blue in the game's colour-blind mode), so it looks like a solid glowing icon. That makes the tank's class harder to read while the icon is lit. The icon goes back to normal once the enemy is 10% further away than that, so it doesn't flicker at the edge. An enemy that was spotted far away and then drives up to you turns bright too.

It uses the highlight the game's own minimap icons already have, so XVM's minimap should show it as well. It only marks enemies the minimap is showing at that moment: the faded icons of last known positions stay as they are, and it shows nothing the game doesn't already show. After your tank is destroyed, no icon is brightened.

## Install

Copy `maksforge.close_enemy_alert_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`. No other mods are needed.

## Settings

The mod writes `mods/configs/maksforge.close_enemy_alert/config.json` the first time the client starts:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | `false` turns the mod off without uninstalling it |
| `distance` | `150` | How close, in metres, an enemy must be to turn bright |

Restart the client after editing it.

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh close-enemy-alert                       # dist/maksforge.close_enemy_alert_<version>.wotmod
./test.sh close-enemy-alert
```

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `close-enemy-alert-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
