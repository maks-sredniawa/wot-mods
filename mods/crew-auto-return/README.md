# Crew Auto Return

A World of Tanks mod that turns on the game's own crew *Auto Return* for all your tanks. The game has it only as a switch on each tank.

- **All tanks at once:** when you enter the garage, the mod turns the switch on wherever it is off, one tank after another, and then says for how many.
- **New tanks too:** a tank gets it after its first battle, because until then the game has no crew to bring back.
- **You have the last word:** turn Auto Return off on a tank yourself and the mod leaves that tank alone. The first time the mod runs it can't know which tanks you had off on purpose, so it turns those on as well.
- **Left out:** tanks with a permanent crew, event and Steel Hunter tanks, rented tanks whose time is over, and the nation of a two-nation tank you are not using. A tank in battle waits until it is back.

## What Auto Return does

This part is the game's, not the mod's. When you select a tank, the game brings back the crew that fought in it last.

- Tanks that share a crew take it from each other as you select them.
- A crew you put in by hand is replaced by the old one when you select the tank again, unless it has fought a battle there first.

If that gets in your way on some tank, turn Auto Return off there in the garage, in the tank's own menu.

The mod changes only this switch. It never moves a crew itself, and it does nothing in battle.

## Install

Copy `maksforge.crew_auto_return_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`. No other mods are needed.

To switch it on and off in the garage, also install [Mod Menu](https://github.com/Aslain/modmenu) by Aslain or [Mods settings API](https://wgmods.net/) by izeberg. Most modpacks include one of them.

## Settings

Open the mod settings in the garage and use the switch of *Crew Auto Return*. Switching it off also turns Auto Return off again on the tanks where the mod turned it on.

**Before you uninstall:** the game keeps the switches on your account, so they stay on without the mod. To undo them, switch the mod off first, wait for its message in the garage, then delete the file. The message comes only if the mod had turned Auto Return on somewhere.

The switch is also in `mods/configs/maksforge.crew_auto_return/config.json`, which the mod writes the first time the client starts. Restart the client after editing it:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | `false` turns Auto Return off again on the tanks where the mod turned it on, and leaves the rest alone |

`tanks.json` beside it is the mod's memory of who set each tank. It stays on this computer: on another one the mod can't know which tanks you turned off.

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh crew-auto-return                       # dist/maksforge.crew_auto_return_<version>.wotmod
./test.sh crew-auto-return
```

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `crew-auto-return-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
