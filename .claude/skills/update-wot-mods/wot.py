#!/usr/bin/env python3
"""The mechanical half of the update-wot-mods skill. Run a command with --help for its options."""
import argparse
import difflib
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent
REPO = SKILL.parents[2]
GAME = Path(os.environ.get('WOT_DIR', Path.home() / '.local/share/Steam/steamapps/common/World of Tanks/eu'))
# The game's own code is Wargaming's, so the copy the diffs need stays on this computer.
KEPT = Path(os.environ.get('WOT_MODS_DATA', Path.home() / '.local/share/wot-mods'))
BASELINE = KEPT / 'baseline.json'
STAGE = REPO / 'build' / 'wgmods'
SITE = 'https://wgmods.net'
PORT = 8791
GAMEFACE_RELEASES = 'https://gitlab.com/api/v4/projects/openwg%2Fwot.gameface/releases?per_page=1'
GUIFLASH_RELEASES = 'https://api.github.com/repos/CH4MPi/GUIFlash/releases/latest'


def game_version():
    text = (GAME / 'version.xml').read_text(encoding='utf-8', errors='replace')
    return re.search(r'v\.([\d.]+)', text).group(1)


def slugs():
    return sorted(path.name for path in (REPO / 'mods').iterdir() if (path / 'src/meta.xml').is_file())


def meta(slug, tag):
    text = (REPO / 'mods' / slug / 'src/meta.xml').read_text(encoding='utf-8')
    return re.search(r'<%s>(.*?)</%s>' % (tag, tag), text).group(1).strip()


def fetch(url):
    request = urllib.request.Request(url, headers={'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json',
                                                   'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def python27():
    if os.environ.get('PYTHON27'):
        return os.environ['PYTHON27']
    prefix = subprocess.run(['pyenv', 'prefix', '2.7.18'], capture_output=True, text=True, check=True).stdout.strip()
    return prefix + '/bin/python2.7'


def interface_uses(slug):
    """Class names and pictures of the game's own interface that the mod's pages rely on."""
    classes, pictures = set(), set()
    for path in (REPO / 'mods' / slug / 'src').rglob('*'):
        if path.suffix in ('.js', '.css', '.html'):
            text = path.read_text(encoding='utf-8')
            classes.update(re.findall(r'class\*="([^"]+)"', text))
            pictures.update(found for found in re.findall(r'img://([^)"\']+)', text) if 'maksforge' not in found)
    return classes, pictures


def missing_interface(wanted):
    classes = set().union(*(pair[0] for pair in wanted.values()))
    pictures = set().union(*(pair[1] for pair in wanted.values()))
    for package in sorted((GAME / 'res/packages').glob('gui*.pkg')):
        with zipfile.ZipFile(package) as archive:
            names = set(archive.namelist())
            pictures -= names
            for name in names:
                if classes and name.startswith('gui/gameface') and name.endswith(('.css', '.js')):
                    content = archive.read(name)
                    classes = {one for one in classes if one.encode() not in content}
    return classes | pictures


def scripts_package():
    return str(GAME / 'res/packages/scripts.pkg')


def baseline():
    return json.loads(BASELINE.read_text()) if BASELINE.exists() else {'game': None, 'mods': {}}


def fingerprints():
    package = scripts_package()
    interpreter = python27()
    found = {}
    for slug in slugs():
        run = subprocess.run([interpreter, '-B', str(SKILL / 'fingerprint.py'), package,
                              str(REPO / 'mods' / slug / 'src')], capture_output=True, text=True)
        if run.returncode:
            sys.exit('fingerprint of %s failed:\n%s' % (slug, run.stderr))
        found[slug] = json.loads(run.stdout)
    wanted = {slug: interface_uses(slug) for slug in found}
    gone = missing_interface(wanted)
    for slug, (classes, pictures) in wanted.items():
        found[slug]['missing'] += sorted((classes | pictures) & gone)
    return found


def compare(old, new):
    """('BROKEN'|'UNKNOWN'|'CHANGED'|'NEARBY'|'SAME', lines) for one mod."""
    lines = ['missing from the game: ' + name for name in new['missing']]
    if old is None:
        return 'BROKEN' if lines else 'UNKNOWN', lines
    lines += ['missing from the game: ' + module for module in sorted(old['modules'])
              if module not in new['modules'] and module in new['wanted']]
    changed, nearby = [], []
    for module, now in sorted(new['modules'].items()):
        before = old['modules'].get(module)
        if before is None:
            changed.append('not in the baseline: ' + module)
            continue
        gone = sorted((set(before['names']) - set(now['names'])) & set(new['words']))
        names = sorted(name for name in set(before['used']) | set(now['used'])
                       if before['used'].get(name) != now['used'].get(name))
        changed += ['no longer mentioned: %s: %s' % (module, name) for name in gone]
        changed += ['changed: %s: %s' % (module, name) for name in names]
        if not names and not gone and before['all'] != now['all']:
            nearby.append('changed elsewhere in the file: ' + module)
    changed += ['no longer reached: ' + module for module in sorted(old['modules'])
                if module not in new['modules'] and module not in new['wanted']]
    verdict = 'BROKEN' if lines else 'CHANGED' if changed else 'NEARBY' if nearby else 'SAME'
    return verdict, lines + changed + nearby


NOT_PUBLIC = 'not public yet, its first version is still in review'


def wg_versions(mod_id):
    """The published versions, or None while the mod itself is not public yet."""
    try:
        page = fetch('%s/api/mods/%d/' % (SITE, mod_id))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise
    return [(one['version'], one['game_version']['version']) for one in page['versions']]


def pinned(script, name):
    text = (REPO / script).read_text(encoding='utf-8')
    return re.search(name + r'_VERSION="([^"]+)"', text).group(1)


def tried(call):
    try:
        return call()
    except Exception as error:
        return 'could not check (%s)' % error


def cmd_status(_args):
    game = game_version()
    print('Game installed: %s   baseline: %s' % (game, baseline()['game'] or 'none'))
    listed = json.loads((SKILL / 'mods.json').read_text())
    for slug in slugs():
        if slug not in listed:
            print('%-22s %-8s %-13s NOT IN mods.json' % (slug, meta(slug, 'version'), installed_state(slug)))
            continue
        versions = tried(lambda: wg_versions(listed[slug]['wgmods']))
        if versions is None:
            state = NOT_PUBLIC
        elif isinstance(versions, str):
            state = versions
        else:
            state = 'up to date' if (meta(slug, 'version'), game) in versions else 'NEEDS %s' % game
            state += '   listed: ' + ', '.join('%s for %s' % pair for pair in versions[:3])
        print('%-22s %-8s %-13s WG Mods %s' % (slug, meta(slug, 'version'), installed_state(slug), state))
    print('OpenWG Gameface: pinned %s, latest %s' % (
        pinned('openwg-gameface.sh', 'GAMEFACE'), tried(lambda: fetch(GAMEFACE_RELEASES)[0]['tag_name'].lstrip('v'))))
    print('GUIFlash:        pinned %s, latest %s' % (
        pinned('mods/gunner-hud/bundle.sh', 'GUIFLASH'), tried(lambda: fetch(GUIFLASH_RELEASES)['tag_name'].lstrip('v'))))


def cmd_check(_args):
    known = baseline()
    print('Game code in %s compared with %s' % (game_version(), known['game'] or 'nothing: no baseline yet'))
    for slug, new in fingerprints().items():
        verdict, lines = compare(known['mods'].get(slug), new)
        print('%-22s %s' % (slug, verdict))
        for line in lines:
            print('    ' + line)


def cmd_accept(_args):
    found = fingerprints()
    known = baseline()['mods']
    broken = [slug for slug, new in found.items() if compare(known.get(slug), new)[0] == 'BROKEN']
    if broken:
        sys.exit('Still missing game code: %s. Fix those mods first.' % ', '.join(broken))
    for new in found.values():
        del new['wanted'], new['words']
    used = {module for new in found.values() for module in new['modules']}
    KEPT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(KEPT / 'scripts.zip', 'w', zipfile.ZIP_DEFLATED) as kept, \
            zipfile.ZipFile(scripts_package()) as game:
        for name in game.namelist():
            if name.endswith('.pyc') and module_name(name) in used:
                kept.writestr(name, game.read(name))
    BASELINE.write_text(json.dumps({'game': game_version(), 'mods': found}, indent=1, sort_keys=True) + '\n')
    print('Baseline is now %s (%s)' % (game_version(), KEPT))


def module_name(path):
    parts = path[:-len('.pyc')].split('/')[2:]
    return '.'.join(parts[:-1] if parts[-1] == '__init__' else parts)


def cmd_diff(args):
    sides = []
    for package in (KEPT / 'scripts.zip', scripts_package()):
        run = subprocess.run([python27(), '-B', str(SKILL / 'fingerprint.py'), str(package), '--listing', args.module],
                             capture_output=True, text=True)
        if run.returncode:
            sys.exit('%s is not in %s' % (args.module, package))
        sides.append(run.stdout.splitlines())
    changes = list(difflib.unified_diff(*sides, 'baseline', 'installed', lineterm='', n=args.context))
    print('\n'.join(changes) if changes else '%s did not change' % args.module)


def game_running():
    for entry in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            if b'WorldOfTanks.exe' in entry.read_bytes().split(b'\0')[0]:
                return True
        except OSError:
            continue
    return False


def released(slug, folder):
    tag = '%s-v%s' % (slug, meta(slug, 'version'))
    run = subprocess.run(['gh', 'release', 'download', tag, '-p', file_name(slug), '-D', str(folder), '--clobber'],
                         cwd=REPO, capture_output=True, text=True)
    if run.returncode:
        print('%s SKIPPED, no file from release %s: %s' % (slug, tag, run.stderr.strip()))
        return None
    return folder / file_name(slug)


def file_name(slug):
    return '%s_%s.wotmod' % (meta(slug, 'id'), meta(slug, 'version'))


def install_folders():
    folders = [GAME / 'mods' / game_version(), GAME / 'Aslain_custom_mods/mods/version']
    return [folder for folder in folders if folder.is_dir()]


def installed_state(slug):
    in_place = (GAME / 'mods' / game_version()).is_dir() and all(
        (folder / file_name(slug)).is_file() for folder in install_folders())
    return 'installed' if in_place else 'NOT INSTALLED'


def cmd_install(args):
    if game_running():
        sys.exit('World of Tanks is running. Close it, then run this again.')
    if args.built:
        files = {slug: Path(subprocess.run([str(REPO / 'build.sh'), slug], capture_output=True, text=True,
                                           check=True).stdout.strip()) for slug in args.mods or slugs()}
    else:
        folder = REPO / 'build' / 'released'
        folder.mkdir(parents=True, exist_ok=True)
        files = {slug: released(slug, folder) for slug in args.mods or slugs()}
    folders = install_folders()
    if not (GAME / 'mods' / game_version()).is_dir():
        sys.exit('No mods/%s folder yet. Start the game once, or run the modpack installer.' % game_version())
    for slug, source in files.items():
        if source is None:
            continue
        for folder in folders:
            for old in folder.glob(meta(slug, 'id') + '_*.wotmod'):
                old.unlink()
            shutil.copyfile(source, folder / source.name)
            print('%s -> %s' % (source.name, folder))
    present = [path.name for path in (GAME / 'mods' / game_version()).rglob('*.wotmod')]
    for needed in ('net.openwg.gameface', 'gambiter.guiflash'):
        if not any(name.startswith(needed) for name in present):
            print('MISSING in mods/%s: %s' % (game_version(), needed))


def cmd_log(_args):
    lines = (GAME / 'game.log').read_text(encoding='utf-8', errors='replace').splitlines()
    for slug in slugs():
        installed = GAME / 'mods' / game_version() / file_name(slug)
        if not installed.exists():
            print('%-22s NOT INSTALLED for %s' % (slug, game_version()))
            continue
        since = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(installed.stat().st_mtime))
        package = meta(slug, 'id').split('.', 1)[1]
        own = [line for line in lines if line[1:20] > since and package in line and line[1:5].isdigit()]
        errors = [line for line in own if '[ERROR]' in line or '[EXCEPTION]' in line or 'Traceback' in line]
        print('%-22s %d lines, %d errors since %s' % (slug, len(own), len(errors), since))
        for line in errors[:10] or own[-1:]:
            print('    ' + line[:260])


def cmd_stage(args):
    game = game_version()
    listed = json.loads((SKILL / 'mods.json').read_text())
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    notes = json.loads(Path(args.notes).read_text(encoding='utf-8')) if args.notes else {}
    jobs = []
    for slug in args.mods or slugs():
        if slug not in listed:
            print('%s NOT IN mods.json' % slug)
            continue
        version = meta(slug, 'version')
        versions = wg_versions(listed[slug]['wgmods'])
        if versions is None:
            print('%s skipped, WG Mods %s' % (slug, NOT_PUBLIC))
            continue
        if (version, game) in versions:
            print('%s %s is already listed for %s' % (slug, version, game))
            continue
        packed = released(slug, STAGE)
        if packed is None:
            continue
        if (REPO / 'mods' / slug / 'bundle.sh').is_file():
            made = subprocess.run([str(REPO / 'mods' / slug / 'bundle.sh'), game, str(packed)],
                                  capture_output=True, text=True, check=True).stdout.strip()
            packed = Path(shutil.copy(made, STAGE))
        jobs.append({'mod': listed[slug]['wgmods'], 'id': meta(slug, 'id'), 'name': meta(slug, 'name'), 'version': version, 'game': game,
                     'file': packed.name, 'changelog': notes.get(slug, {}).get(
                         'changelog', '%s for %s\n- Works with %s.\n\n%s для %s\n- Работает с версией %s.' % (
                             (version, game, game) * 2)),
                     'comment': notes.get(slug, {}).get(
                         'comment', 'The same %s release, checked against game version %s. Source: '
                                    'https://github.com/maks-sredniawa/wot-mods' % (version, game))})
        print('%s: %s (%d bytes)' % (slug, packed.name, packed.stat().st_size))
    (STAGE / 'plan.json').write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding='utf-8')
    print('%d upload(s) staged' % len(jobs))


class Handler(http.server.SimpleHTTPRequestHandler):

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', SITE)
        self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()


def cmd_serve(_args):
    print('Serving %s on 127.0.0.1:%d' % (STAGE, PORT), flush=True)
    http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Handler, directory=str(STAGE))).serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)

    def command(name, run, text):
        added = commands.add_parser(name, help=text)
        added.set_defaults(run=run)
        return added

    command('status', cmd_status, 'the installed game version and what WG Mods lists for each mod')
    command('check', cmd_check, "compare the game code the mods use with the baseline")
    diff = command('diff', cmd_diff, 'show how one game module changed since the baseline')
    diff.add_argument('module')
    diff.add_argument('--context', type=int, default=12)
    command('accept', cmd_accept, 'save the installed game version as the baseline')
    install = command('install', cmd_install, 'put the mods into the game, with the game closed')
    install.add_argument('mods', nargs='*')
    install.add_argument('--built', action='store_true', help='build from the source instead of using the releases')
    command('log', cmd_log, 'what each mod wrote to game.log since it was installed, and every error that names it')
    stage = command('stage', cmd_stage, 'prepare the WG Mods uploads that are still needed')
    stage.add_argument('mods', nargs='*')
    stage.add_argument('--notes', help='JSON file: {mod: {"changelog": ..., "comment": ...}} for mods whose code changed')
    command('serve', cmd_serve, 'serve the staged uploads to the browser')
    args = parser.parse_args()
    args.run(args)


if __name__ == '__main__':
    main()
