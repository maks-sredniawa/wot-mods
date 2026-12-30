import codecs
import json
import os

from debug_utils import LOG_CURRENT_EXCEPTION

CONFIG_DIR = os.path.join('mods', 'configs', 'maksforge.close_enemy_alert')
CONFIG_PATH = os.path.join(CONFIG_DIR, 'config.json')

EFFECT_NAMES = ('sonar', 'blink')

DEFAULTS = {
    'enabled': True,
    'distance': 150,
    'effect': 'sonar',
    'duration': 4,
    'ringSize': 100,
}


def _merged(defaults, loaded):
    result = dict(defaults)
    for key, value in loaded.items():
        if key in defaults and isinstance(defaults[key], dict) and isinstance(value, dict):
            result[key] = _merged(defaults[key], value)
        elif key in defaults:
            result[key] = value
    return result


def load():
    try:
        if os.path.isfile(CONFIG_PATH):
            with codecs.open(CONFIG_PATH, 'r', 'utf-8-sig') as f:
                return _usable(_merged(DEFAULTS, json.load(f)))
        save(DEFAULTS)
    except Exception:
        LOG_CURRENT_EXCEPTION()
    return _merged(DEFAULTS, {})


def _usable(settings):
    result = dict(settings)
    for key in ('distance', 'duration', 'ringSize'):
        value = result[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
            result[key] = DEFAULTS[key]
    if result['effect'] not in EFFECT_NAMES:
        result['effect'] = DEFAULTS['effect']
    return result


def save(settings):
    try:
        if not os.path.isdir(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)
        with codecs.open(CONFIG_PATH, 'w', 'utf-8') as f:
            json.dump(settings, f, indent=4, sort_keys=True)
    except Exception:
        LOG_CURRENT_EXCEPTION()
