#!/usr/bin/env bash
set -euo pipefail

GUIFLASH_VERSION="0.6.7"
GUIFLASH_SHA256="a5943b9d5bb50baa30a776dc9dfceb799b61f2df1dcde5d875e793b3fee54830"

GAME_VERSION="${1:?usage: mods/gunner-hud/bundle.sh <game version> [released .wotmod], for example 2.4.2.2}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
MOD="${2:-$("$REPO/build.sh" gunner-hud)}"
GUIFLASH="gambiter.guiflash_${GUIFLASH_VERSION}.wotmod"
STAGE="$REPO/build/gunner-hud/bundle"
MODS="$STAGE/mods/$GAME_VERSION"
OUT="$REPO/dist/$(basename "${MOD%.wotmod}")_wot_${GAME_VERSION}_with_GUIFlash.zip"

rm -rf "$STAGE" && mkdir -p "$MODS" "$REPO/dist"
cp "$MOD" "$MODS/"
curl -fsSL -o "$MODS/$GUIFLASH" \
    "https://github.com/CH4MPi/GUIFlash/releases/download/v${GUIFLASH_VERSION}/${GUIFLASH}"
echo "$GUIFLASH_SHA256  $MODS/$GUIFLASH" | sha256sum --check --quiet
unzip -p "$MODS/$GUIFLASH" LICENSE > "$STAGE/LICENSE-GUIFlash.txt"

rm -f "$OUT"
(cd "$STAGE" && zip -q -X -r "$OUT" LICENSE-GUIFlash.txt mods)
echo "$OUT"
