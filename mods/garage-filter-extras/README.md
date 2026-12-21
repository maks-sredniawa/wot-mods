# Garage Filter Extras

A World of Tanks mod that adds what the game's garage filters lack: hiding rented WoT Plus tanks, which the game always shows, and showing only tanks that are not premium.

- **Hide rented tanks:** every rented tank leaves the garage carousel, WoT Plus and Clan Wars tanks included. The game already hides most rentals behind its own *Rented* toggle, but always shows WoT Plus tanks. While this is on, that toggle has no rented tanks to bring back.
- **Only tanks that are not premium:** the opposite of the game's own *Premium* filter. Don't turn both on at once, or the carousel is empty.

The mod changes only which of your own tanks the main garage's carousel lists. It reads nothing in battle. Other garages (Onslaught, Frontline, events) are left as the game made them.

## Install

Copy `maksforge.garage_filter_extras_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`. No other mods are needed: rented tanks are hidden from the first start.

To switch the filters in the garage, also install either or both of these. Most modpacks include them:

- [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface) adds a **Non-premium** toggle to the garage's own filter popup, at the end of the *Special* row.
- [ModsSettingsAPI](https://github.com/IzeBerg/modssettingsapi) and the ModsList API it needs give both filters a settings window.

## Settings

With OpenWG Gameface installed, open the garage's filter popup and click the crossed-out Premium badge at the end of the *Special* row. The carousel changes at once. The popup's own *Reset* button leaves this toggle as it is.

With ModsSettingsAPI installed, open its window from the garage and use the **Garage Filter Extras** checkboxes: **Hide rented tanks** and **Non-premium only**. The carousel changes as soon as you apply. The popup toggle and the window stay in step.

The settings live in `mods/configs/maksforge.garage_filter_extras/config.json`, which the mod writes the first time the client starts and the window keeps up to date:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | Turns the mod off without uninstalling it |
| `hideRented` | `true` | Hides every rented tank, WoT Plus and Clan Wars ones too |
| `onlyNonPremium` | `false` | Shows only tanks that are not premium |

Restart the client after editing the file by hand. The file wins over what the window showed before.

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh garage-filter-extras              # dist/maksforge.garage_filter_extras_<version>.wotmod
./test.sh garage-filter-extras
```

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `garage-filter-extras-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
