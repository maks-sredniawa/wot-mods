#!/usr/bin/env bash
set -euo pipefail

PYTHON27="${PYTHON27:-$(pyenv prefix 2.7.18 2>/dev/null)/bin/python2.7}"
cd "$(dirname "$0")"
if [ $# -eq 0 ]; then
    set -- $(ls mods) ../template
    echo "== update-wot-mods skill"
    PYTHON27="$PYTHON27" python3 -B .claude/skills/update-wot-mods/test_wot.py
fi

for mod in "$@"; do
    echo "== ${mod##*/}"
    (cd "mods/$mod" && "$PYTHON27" -B -m unittest discover -s tests)
done
