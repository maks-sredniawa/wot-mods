# Close Enemy Alert

A World of Tanks mod that marks an enemy on the minimap for a few seconds when it is spotted close to your tank.

When an enemy is spotted within 150 m of you, or an enemy already spotted drives that close, one of two effects plays on its minimap icon for 4 seconds. Then the icon is normal again, even if the enemy is still close.

- **Sonar rings** (`sonar`): white rings close in on the enemy, and a small amber ring stays around its icon.
- **Colour blink** (`blink`): the icon blinks between its own colour and blue. The game uses the same blue for team killers.

Each enemy has its own 4 seconds. The effect plays again for the same enemy after you lose sight of it and it is spotted again, or after it drives more than 10% past the distance and comes back.

It only marks enemies the minimap is showing at that moment, never the faded icons of last known positions, so it shows nothing the game doesn't already show. It stops when your tank is destroyed.

## Install

Copy `maksforge.close_enemy_alert_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`. No other mods are needed.

## Settings

The mod writes `mods/configs/maksforge.close_enemy_alert/config.json` the first time the client starts:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | `false` turns the mod off without uninstalling it |
| `effect` | `"sonar"` | `"sonar"` or `"blink"` |
| `distance` | `150` | How close, in metres, an enemy must be |
| `duration` | `4` | How long the effect plays, in seconds |

A change works from the next battle; the client doesn't need a restart. A value the mod can't use counts as the default.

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
