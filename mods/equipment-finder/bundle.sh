#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/../../openwg-gameface.sh"
bundle_with_gameface equipment-finder "$@"
