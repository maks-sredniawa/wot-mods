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
        if os.path.isfile(CONFIG_PATH):
            loaded = _read(CONFIG_PATH)
            return dict((key, loaded.get(key, value)) for key, value in DEFAULTS.items())
        save(DEFAULTS)
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return dict(DEFAULTS)


def save(settings):
    _write(CONFIG_PATH, settings)


def load_tanks(account):
    """Tank id -> what is known about its switch, see switches.py. Raises when the file cannot be read."""
    if not os.path.isfile(TANKS_PATH):
        return {}
    return dict((int(tank), state) for tank, state in _read(TANKS_PATH).get(str(account), {}).items())


def save_tanks(account, tanks):
    accounts = _read(TANKS_PATH) if os.path.isfile(TANKS_PATH) else {}
    accounts[str(account)] = dict((str(tank), state) for tank, state in tanks.items())
    _write(TANKS_PATH, accounts)


def _read(path):
    with codecs.open(path, 'r', 'utf-8-sig') as f:
        return json.load(f)


def _write(path, content):
    try:
        if not os.path.isdir(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)
        with codecs.open(path, 'w', 'utf-8') as f:
            json.dump(content, f, indent=4, sort_keys=True)
    except Exception:
        LOG_CURRENT_EXCEPTION()
