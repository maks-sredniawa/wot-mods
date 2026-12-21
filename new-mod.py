#!/usr/bin/env python3
"""Starts a new mod in mods/ from template/, with its id, files and package named after it."""
import argparse
import re
import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import escape

REPO = Path(__file__).resolve().parent
TEMPLATE = REPO / "template"
SLUG = "example_mod"
NAME = "Example Mod"
DESCRIPTION = "Writes a line to game.log when a battle loads."


def lowercase_first(text: str) -> str:
    return text[0].lower() + text[1:]


def rewritten(text: str, slug: str, name: str, description: str) -> str:
    for old, new in (
        (DESCRIPTION, description),
        (lowercase_first(DESCRIPTION), lowercase_first(description)),
        (SLUG, slug),
        (SLUG.replace("_", "-"), slug.replace("_", "-")),
        (NAME, name),
    ):
        text = text.replace(old, new)
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True, help="snake_case id, e.g. ping_distance. The mod id becomes maksforge.<slug>.")
    parser.add_argument("--name", required=True, help='Name shown in the README and release titles, e.g. "Ping Distance".')
    parser.add_argument("--description", required=True, help="One sentence for meta.xml and the README, ending with a full stop.")
    args = parser.parse_args()

    if not re.fullmatch(r"[a-z][a-z0-9_]*", args.slug):
        sys.exit("--slug must be lowercase letters, digits and underscores, starting with a letter")
    if not args.name.strip() or not args.description.strip():
        sys.exit("--name and --description must not be empty")
    folder = args.slug.replace("_", "-")
    target = REPO / "mods" / folder
    if target.exists():
        sys.exit(f"mods/{folder} already exists")

    for source in sorted(path for path in TEMPLATE.rglob("*") if path.is_file() and path.suffix != ".pyc"):
        path = target / str(source.relative_to(TEMPLATE)).replace(SLUG, args.slug)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = source.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            shutil.copyfile(source, path)
            continue
        quote = escape if source.suffix == ".xml" else str
        path.write_text(rewritten(text, args.slug, quote(args.name), quote(args.description)), encoding="utf-8")
        print(path.relative_to(REPO))
    print(f"\nDone. Next: ./test.sh {folder} && ./build.sh {folder}, then add it to the table in README.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
