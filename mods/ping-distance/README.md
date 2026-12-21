# Ping Distance

A World of Tanks mod that keeps the distance visible on position pings, the markers placed with the contextual command key (T by default). In the base game the distance only shows while your crosshair is on the marker.

The game already draws that distance itself, but only while a marker is "sticky", which is what it does to the marker in your sights. This mod makes every position ping sticky as soon as it appears and keeps it that way, so the engine keeps drawing a live distance. Off-screen pings stick to the screen edge with an arrow, as the hovered one does in the base game.

It only changes how your team's own pings are drawn. It reads no enemy information.

## Install

Copy `maksforge.ping_distance_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`. No other mods are needed.

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh ping-distance                     # dist/maksforge.ping_distance_<version>.wotmod
./test.sh ping-distance
```

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `ping-distance-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
