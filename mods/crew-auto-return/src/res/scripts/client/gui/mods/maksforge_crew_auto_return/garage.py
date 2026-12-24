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
    _state.update(enabled=enabled, visit=0, scheduled=False, busy=False, account=None, switches=None, refused=set(),
                  done={True: [], False: []})
    _items_cache().onSyncCompleted += _on_sync
    g_playerEvents.onAccountShowGUI += _on_garage


def uninstall():
    if not _state:
        return
    _items_cache().onSyncCompleted -= _on_sync
    g_playerEvents.onAccountShowGUI -= _on_garage
    _state.clear()


def switch(enabled):
    _state['enabled'] = enabled
    _state['refused'].clear()
    _schedule()


def _on_garage(*_):
    # An answer to a request sent before a battle may never come, so each visit starts afresh.
    _state.update(visit=_state['visit'] + 1, scheduled=False, busy=False, account=None, switches=None, refused=set())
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
        switches = _switches()
        if switches.observe(tanks):
            config.save_tanks(_state['account'], switches.known)
        wanted = [tank for tank in switches.wanted(tanks, _state['enabled']) if tank.intCD not in _state['refused']]
        if wanted and len(_state['refused']) < MOST_REFUSALS:
            _state['busy'] = True
            _ask(wanted[0], _state['enabled'], visit)
        else:
            _report()
    except Exception:
        # Staying busy stops the mod until the next garage visit, rather than failing on every sync.
        _state['busy'] = True
        LOG_CURRENT_EXCEPTION()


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
    if success:
        _state['switches'].changed(tank.intCD, is_on)
        config.save_tanks(_state['account'], _state['switches'].known)
        _state['done'][is_on].append(tank.shortUserName)
    else:
        _state['refused'].add(tank.intCD)
        LOG_NOTE(LOG_PREFIX, 'the game refused to change', tank.name)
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
