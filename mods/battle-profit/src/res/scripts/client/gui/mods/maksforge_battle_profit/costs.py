"""What a battle cost, for the time the game does not hand out its results: during the next battle."""
import json
import os
import time

from debug_utils import LOG_CURRENT_EXCEPTION

from gui.mods.maksforge_battle_profit import config

HISTORY_PATH = os.path.join(config.CONFIG_DIR, 'costs.json')
BATTLES_PER_TANK = 10
# The repair, ammo and consumables messages of a battle come around its result message.
SAME_BATTLE_SECONDS = 30.0

_paid = []
_history = {}


def load():
    del _paid[:]
    _history.clear()
    try:
        if os.path.isfile(HISTORY_PATH):
            with open(HISTORY_PATH) as f:
                _history.update((tank, [cost for cost in tank_costs if isinstance(cost, int)])
                                for tank, tank_costs in json.load(f).items())
    except Exception:
        LOG_CURRENT_EXCEPTION()


def on_maintenance(data):
    now = time.time()
    _paid[:] = [entry for entry in _paid if now - entry[2] < SAME_BATTLE_SECONDS]
    from constants import AUTO_MAINTENANCE_RESULT, AUTO_MAINTENANCE_TYPE
    counted = (AUTO_MAINTENANCE_TYPE.REPAIR, AUTO_MAINTENANCE_TYPE.LOAD_AMMO, AUTO_MAINTENANCE_TYPE.EQUIP)
    if data.get('result') == AUTO_MAINTENANCE_RESULT.OK and data.get('typeID') in counted and data.get('cost'):
        _paid.append((data.get('vehTypeCD'), -data['cost'][0], now))


def take_paid(tank):
    """The credits the game reported as spent on this tank just now, or None without any report."""
    now = time.time()
    paid = [cost for paid_tank, cost, at in _paid if paid_tank == tank and now - at < SAME_BATTLE_SECONDS]
    _paid[:] = [entry for entry in _paid if entry[0] != tank]
    return sum(paid) if paid else None


def usual(tank):
    tank_costs = _history.get(str(tank))
    return sum(tank_costs) // len(tank_costs) if tank_costs else None


def remember(tank, cost):
    _history[str(tank)] = (_history.get(str(tank), []) + [cost])[-BATTLES_PER_TANK:]
    try:
        with open(HISTORY_PATH, 'w') as f:
            json.dump(_history, f, indent=4, sort_keys=True)
    except Exception:
        LOG_CURRENT_EXCEPTION()
