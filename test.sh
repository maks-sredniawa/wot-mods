#!/usr/bin/env bash
set -euo pipefail

PYTHON27="${PYTHON27:-$(pyenv prefix 2.7.18 2>/dev/null)/bin/python2.7}"
cd "$(dirname "$0")"
[ $# -gt 0 ] || set -- $(ls mods) ../template

for mod in "$@"; do
    echo "== ${mod##*/}"
    (cd "mods/$mod" && "$PYTHON27" -B -m unittest discover -s tests)
done
