import BigWorld
from adisp import adisp_process
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE
from gui import SystemMessages
from gui.shared.gui_items.processors.vehicle import VehicleAutoReturnProcessor
from gui.shared.utils.requesters import REQ_CRITERIA
from helpers import dependency, isPlayerAccount
from PlayerEvents import g_playerEvents
from skeletons.gui.shared import IItemsCache

from gui.mods.maksforge_crew_auto_return import config
from gui.mods.maksforge_crew_auto_return.switches import Switches

LOG_PREFIX = '[maksforge.crew_auto_return]'
SETTLE_SECONDS = 2.0
PAUSE_SECONDS = 0.5
MOST_REFUSALS = 3

_state = {}


def install(enabled):
    if _state:
        return
    _state.update(enabled=enabled, visit=0, scheduled=False, busy=False, account=None, switches=None, refused=[],
                  refusals=0, done={True: [], False: []})
    _items_cache().onSyncCompleted += _on_sync
    g_playerEvents.onAccountShowGUI += _on_garage


def uninstall():
    if not _state:
        return
    _items_cache().onSyncCompleted -= _on_sync
    g_playerEvents.onAccountShowGUI -= _on_garage
    _state.clear()


def switch(enabled):
    _state.update(enabled=enabled, refusals=0)
    _schedule()


def _on_garage(*_):
    # The client answers a request cut off by a battle as failed, though the server may have applied it.
    # Fresh switches settle it from what the garage shows now.
    _state.update(visit=_state['visit'] + 1, scheduled=False, busy=False, account=None, switches=None, refusals=0)
    _schedule()


def _on_sync(*_):
    _schedule()


def _schedule():
    if not _state['busy'] and not _state['scheduled']:
        _state['scheduled'] = True
        _later(SETTLE_SECONDS)


def _later(seconds):
    visit = _state['visit']
    BigWorld.callback(seconds, lambda: _step(visit))


def _step(visit):
    if not _state or visit != _state['visit']:
        return
    _state.update(scheduled=False, busy=False)
    try:
        cache = _items_cache()
        if not isPlayerAccount() or not cache.isSynced():
            return
        tanks = cache.items.getVehicles(REQ_CRITERIA.INVENTORY).values()
        if not tanks:
            return
        tank = _next_tank(tanks)
        if tank is not None:
            _state['busy'] = True
            _ask(tank, _state['enabled'], visit)
        else:
            _report()
    except Exception:
        # Staying busy stops the mod until the next garage visit, rather than failing on every sync.
        _state['busy'] = True
        LOG_CURRENT_EXCEPTION()


def _next_tank(tanks):
    """The tank to ask for now, already saved as being changed, or None."""
    switches = _switches()
    learned = switches.observe(tanks)
    wanted = switches.wanted(tanks, _state['enabled']) if _state['refusals'] < MOST_REFUSALS else []
    tank = min(wanted, key=_last_refused) if wanted else None
    if tank is not None:
        switches.turning(tank.intCD, _state['enabled'])
    if learned or tank is not None:
        config.save_tanks(_state['account'], switches.known)
    return tank


def _last_refused(tank):
    """Sorts tanks never refused first, then the one refused longest ago."""
    refused = _state['refused']
    return refused.index(tank.intCD) if tank.intCD in refused else -1


def _switches():
    account = BigWorld.player().databaseID
    if _state['switches'] is None or _state['account'] != account:
        _state.update(switches=Switches(config.load_tanks(account)), account=account)
    return _state['switches']


@adisp_process
def _ask(tank, is_on, visit):
    result = yield VehicleAutoReturnProcessor(tank, is_on).request()
    try:
        if _state and visit == _state['visit']:
            _on_answer(tank, is_on, result.success)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _on_answer(tank, is_on, success):
    if tank.intCD in _state['refused']:
        _state['refused'].remove(tank.intCD)
    if success:
        _state['done'][is_on].append(tank.shortUserName)
    else:
        _state['refused'].append(tank.intCD)
        _state['refusals'] += 1
        LOG_NOTE(LOG_PREFIX, 'the game did not confirm the change for', tank.name)
    _later(PAUSE_SECONDS)


def _report():
    for is_on, names in _state['done'].items():
        if names:
            text = 'Crew Auto Return: turned %s for %s.' % (
                'on' if is_on else 'off', names[0] if len(names) == 1 else '%d tanks' % len(names))
            _state['done'][is_on] = []
            LOG_NOTE(LOG_PREFIX, text)
            SystemMessages.pushMessage(text)


def _items_cache():
    return dependency.instance(IItemsCache)
