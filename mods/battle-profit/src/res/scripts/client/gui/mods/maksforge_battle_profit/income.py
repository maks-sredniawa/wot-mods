"""What a battle really earned, for the message during the next battle: it leaves out bonuses such as premium's."""
import json
import os

from debug_utils import LOG_CURRENT_EXCEPTION

from gui.mods.maksforge_battle_profit import config

RATIO_PATH = os.path.join(config.CONFIG_DIR, 'income.json')

_last = {'ratio': None}


def load():
    _last['ratio'] = None
    try:
        if os.path.isfile(RATIO_PATH):
            with open(RATIO_PATH) as f:
                ratio = json.load(f)['ratio']
            if isinstance(ratio, (int, float)) and ratio > 0:
                _last['ratio'] = ratio
    except Exception:
        LOG_CURRENT_EXCEPTION()


def estimate(reported):
    """The credits likely earned, and whether that is only an estimate."""
    ratio = _last['ratio']
    if ratio is None:
        return reported, True
    return int(round(reported * ratio)), ratio != 1


def learn(reported, earned):
    if reported <= 0 or earned <= 0:
        return
    _last['ratio'] = float(earned) / reported
    try:
        with open(RATIO_PATH, 'w') as f:
            json.dump(_last, f)
    except Exception:
        LOG_CURRENT_EXCEPTION()
