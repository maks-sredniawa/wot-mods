import codecs
import json
import os

from debug_utils import LOG_CURRENT_EXCEPTION

CONFIG_DIR = os.path.join('mods', 'configs', 'maksforge.crew_auto_return')
CONFIG_PATH = os.path.join(CONFIG_DIR, 'config.json')
TANKS_PATH = os.path.join(CONFIG_DIR, 'tanks.json')

DEFAULTS = {
    'enabled': True,
}


def load():
    try:
        loaded = _read(CONFIG_PATH)
        if loaded is not None:
            return dict((key, loaded.get(key, value)) for key, value in DEFAULTS.items())
        save(DEFAULTS)
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return dict(DEFAULTS)


def save(settings):
    try:
        _write(CONFIG_PATH, settings)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def load_tanks(account):
    """Tank id -> what is known about its switch, see switches.py. Raises when the file cannot be read."""
    tanks = (_read(TANKS_PATH) or {}).get(str(account), {})
    return dict((int(tank), state) for tank, state in tanks.items())


def save_tanks(account, tanks):
    """Raises when the file cannot be written."""
    accounts = _read(TANKS_PATH) or {}
    accounts[str(account)] = dict((str(tank), state) for tank, state in tanks.items())
    _write(TANKS_PATH, accounts)


def _read(path):
    """The saved content, or None when nothing was saved yet."""
    for name in (path, path + '.old'):
        if os.path.isfile(name):
            with codecs.open(name, 'r', 'utf-8-sig') as f:
                return json.load(f)
    return None


def _write(path, content):
    if not os.path.isdir(CONFIG_DIR):
        os.makedirs(CONFIG_DIR)
    with codecs.open(path + '.new', 'w', 'utf-8') as f:
        json.dump(content, f, indent=4, sort_keys=True)
    _put_in_place(path)


def _put_in_place(path):
    # Python 2 on Windows cannot rename over a file; until the new one is in place, _read finds the old one.
    old = path + '.old'
    if os.path.isfile(path):
        _remove(old)
        os.rename(path, old)
    os.rename(path + '.new', path)
    _remove(old)


def _remove(path):
    if os.path.isfile(path):
        os.remove(path)
