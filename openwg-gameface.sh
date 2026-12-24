GAMEFACE_VERSION="1.2.2"
GAMEFACE_URL="https://gitlab.com/-/project/68695173/uploads/a802bb95952c95d37092baff511bc9e7/net.openwg.gameface_${GAMEFACE_VERSION}.wotmod"
GAMEFACE_SHA256="2bb65f28663e3ab34b5a1102a1bbd1f6e17a65e1f6a898a8645c4ab732b50184"

bundle_with_gameface() {
    NAME="$1"
    GAME_VERSION="${2:?usage: mods/$NAME/bundle.sh <game version> [released .wotmod], for example 2.4.2.2}"
    REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    MOD="${3:-$("$REPO/build.sh" "$NAME")}"
    GAMEFACE="net.openwg.gameface_${GAMEFACE_VERSION}.wotmod"
    STAGE="$REPO/build/$NAME/bundle"
    MODS="$STAGE/mods/$GAME_VERSION"
    OUT="$REPO/dist/$(basename "${MOD%.wotmod}")_wot_${GAME_VERSION}_with_OpenWG_Gameface.zip"

    rm -rf "$STAGE" && mkdir -p "$MODS/net.openwg" "$REPO/dist"
    cp "$MOD" "$MODS/"
    curl -fsSL -o "$MODS/net.openwg/$GAMEFACE" "$GAMEFACE_URL"
    echo "$GAMEFACE_SHA256  $MODS/net.openwg/$GAMEFACE" | sha256sum --check --quiet
    curl -fsSL -o "$STAGE/LICENSE-OpenWG-Gameface.txt" \
        "https://gitlab.com/openwg/wot.gameface/-/raw/v${GAMEFACE_VERSION}/LICENSE"

    rm -f "$OUT"
    (cd "$STAGE" && zip -q -X -r "$OUT" LICENSE-OpenWG-Gameface.txt mods)
    echo "$OUT"
}
