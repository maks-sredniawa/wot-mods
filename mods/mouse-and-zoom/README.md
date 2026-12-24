# Mouse and Zoom

A World of Tanks mod that lets you type your mouse sensitivity as an exact number and choose your own sniper zoom steps.

- **Mouse sensitivity:** a bar to move and a number to type for the arcade, sniper and artillery sights, the trajectory view and the free camera, in steps of 0.01. The two are one setting and move together. It is the same setting as the slider in the game's controls, so a change in one place shows in the other. The two artillery bars go up to 10.00, past the game's own 3.00. The other bars end where the game's do, and a typed number or the + button can go on to 10.00.
- **Window beside the Esc menu:** press Esc in the garage or in a battle and a small window opens beside the game's menu, with a bar, a − and a + button and the number for every sight, and your zoom steps. Sensitivity changes work straight away, and so do zoom steps in a battle. The window and the mod's settings page need a mouse: neither can be used with only a keyboard. It needs [OpenWG Gameface](https://gitlab.com/openwg/wot.gameface).
- **Keys in battle:** two keys of your choice raise or lower the sensitivity of the sight you are using by 0.01, and faster while held. The new number shows above the crosshair with [GUIFlash](https://github.com/CH4MPi/GUIFlash) installed, and in the chat without it. No key is set at first.
- **Zoom steps:** up to 20 steps of your own, from x1 to x50, in place of the game's x2, x4, x8, x16 and x25. Set in the garage, they work from the next battle; set in the window during a battle, at once. All of them work whatever the game's x16 and x25 option says.

The numbers are shown at two decimals. A finer value set with the game's slider stays as it is until you change that number.

## Install

From [WG Mods](https://wgmods.net/), the download is a zip that includes OpenWG Gameface: extract it into your `World_of_Tanks` folder. Mod Menu is not in the zip. The window beside the Esc menu works without it, but the settings page and the keys in battle need it, as in step 1 below.

From a GitHub release:

1. Install [Mod Menu](https://github.com/Aslain/modmenu) by Aslain, or [Mods settings API](https://wgmods.net/) by izeberg, which draw the settings page. Most modpacks include one of them. The bars need Mod Menu 2.1.06 or newer; the other page shows only the numbers. Without it the zoom steps still work from the config file, but the sensitivity fields don't show.
2. Copy `maksforge.mouse_and_zoom_<version>.wotmod` into `World_of_Tanks/mods/<game version>/`.

Don't use it together with another mod that changes the zoom steps, such as `zoomX` in PMOD: turn one of them off.

## Settings

Open the mod settings in the garage and choose *Mouse and Zoom*. The zoom is also in `mods/configs/maksforge.mouse_and_zoom/config.json`, which the mod writes the first time the client starts. Restart the client after editing it:

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | `false` gives the game's own zoom steps back. The sensitivities stay, because they are the game's settings |
| `custom_zoom` | `false` | Uses your own zoom steps |
| `zoom_steps` | `[2, 4, 8, 16, 25]` | Your steps |

The game never narrows its view below 0.017 radians, so with a narrow field of view the highest real zoom can be under x50, for example about x46 at 80. The window beside the Esc menu shows it, and a step above it works as the highest real one.

## Build

From the top of the repository, with `zip` and Python 2.7, the game's script runtime (`pyenv install 2.7.18`, or set `PYTHON27`):

```sh
./build.sh mouse-and-zoom                       # dist/maksforge.mouse_and_zoom_<version>.wotmod
mods/mouse-and-zoom/bundle.sh 2.4.2.2         # the same with OpenWG Gameface, as a zip for that game version
./test.sh mouse-and-zoom
```

To bundle an already released file instead of a fresh build, pass its path as the second argument of `bundle.sh`.

## Release

Bump `<version>` in `src/meta.xml`, merge, then push a tag `mouse-and-zoom-v<version>`. CI builds the `.wotmod` and attaches it to a GitHub release.

## Support

Questions and bug reports: open an issue at https://github.com/maks-sredniawa/wot-mods/issues or write to wotmods.support@maksforge.com. For a bug, include your game version and `game.log` from the game folder.

This is a free fan-made mod by MaksForge. It is not affiliated with or endorsed by Wargaming.
