import time

import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

from gui.mods.maksforge_battle_profit import profit

LOG_PREFIX = '[maksforge.battle_profit]'
RETRY_SECONDS = 2.0
MAX_ATTEMPTS = 15
SHOW_WITHOUT_COSTS_AFTER = 1.5
# The client runs one results request at a time and fails any other. After a battle the game asks for its results
# screen first and signals when that is done; the mod asks only then, or after this long without a signal.
SIGNAL_TIMEOUT_SECONDS = 10.0
# The game sends the last messages again after a restart, so an old battle must not pop up as a new one.
MAX_AGE_SECONDS = 30 * 60

_pending = {}
_seen = set()
_listeners = []
_lobby = {'visit': 0, 'ready': False}


def install(show, update):
    from PlayerEvents import g_playerEvents
    from gui.shared import EVENT_BUS_SCOPE, events, g_eventBus
    from messenger.proto.events import g_messengerEvents
    if _listeners:
        return
    _listeners.extend((show, update))
    g_messengerEvents.serviceChannel.onChatMessageReceived += _on_message
    g_playerEvents.onAccountBecomeNonPlayer += _on_lobby_left
    g_eventBus.addListener(events.LobbySimpleEvent.BATTLE_RESULTS_PROCESSED, _on_lobby_ready, EVENT_BUS_SCOPE.LOBBY)


def uninstall():
    from PlayerEvents import g_playerEvents
    from gui.shared import EVENT_BUS_SCOPE, events, g_eventBus
    from messenger.proto.events import g_messengerEvents
    if not _listeners:
        return
    g_messengerEvents.serviceChannel.onChatMessageReceived -= _on_message
    g_playerEvents.onAccountBecomeNonPlayer -= _on_lobby_left
    g_eventBus.removeListener(events.LobbySimpleEvent.BATTLE_RESULTS_PROCESSED, _on_lobby_ready, EVENT_BUS_SCOPE.LOBBY)
    del _listeners[:]
    _pending.clear()
    _seen.clear()


def on_garage_opened():
    if _lobby['ready']:
        _fetch_pending()
        return
    visit = _lobby['visit']
    BigWorld.callback(SIGNAL_TIMEOUT_SECONDS, lambda: visit == _lobby['visit'] and _on_lobby_ready())


def _on_lobby_left(*_):
    _lobby['visit'] += 1
    _lobby['ready'] = False


def _on_lobby_ready(*_):
    try:
        _lobby['ready'] = True
        _fetch_pending()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _fetch_pending():
    for arena_id in sorted(_pending, key=lambda key: _pending[key]['order']):
        if time.time() - _pending[arena_id]['received'] > MAX_AGE_SECONDS:
            del _pending[arena_id]
        elif not _pending[arena_id]['busy']:
            _start(arena_id)


def _on_message(_, message):
    try:
        from chat_shared import SYS_MESSAGE_TYPE
        if message.type != SYS_MESSAGE_TYPE.battleResults.index() or not message.data:
            return
        arena_id = message.data.get('arenaUniqueID')
        if not arena_id or arena_id in _seen or _is_old(message):
            return
        _seen.add(arena_id)
        _pending[arena_id] = {'order': len(_seen), 'received': time.time(), 'data': message.data, 'busy': False,
                              'attempts': 0, 'shown': False}
        if _lobby['ready']:
            _start(arena_id)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _is_old(message):
    return bool(message.sentTime) and time.time() - message.sentTime > MAX_AGE_SECONDS


def _start(arena_id):
    if _cache() is None:
        return
    battle = _pending[arena_id]
    battle['busy'] = True
    battle['attempts'] = 0
    BigWorld.callback(SHOW_WITHOUT_COSTS_AFTER, lambda: _show_without_costs(arena_id))
    _request(arena_id)


def _cache():
    return getattr(BigWorld.player(), 'battleResultsCache', None)


def _request(arena_id):
    try:
        battle = _pending.get(arena_id)
        if battle is None:
            return
        cache = _cache()
        if cache is None or battle['attempts'] >= MAX_ATTEMPTS:
            battle['busy'] = False
            return
        battle['attempts'] += 1
        cache.get(arena_id, lambda code, results: _on_results(arena_id, code, results))
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _on_results(arena_id, code, results):
    try:
        if arena_id not in _pending:
            return
        if code <= 0 or not results:
            BigWorld.callback(RETRY_SECONDS, lambda: _request(arena_id))
            return
        shown = _pending.pop(arena_id)['shown']
        summary = profit.from_results(results, _tank_name)
        if summary is None:
            return
        LOG_NOTE(LOG_PREFIX, 'earned %(earned)d, costs %(costs)d, profit %(profit)d' % summary)
        show, update = _listeners
        (update if shown else show)(arena_id, summary)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _show_without_costs(arena_id):
    try:
        battle = _pending.get(arena_id)
        if battle is None or battle['shown'] or _cache() is None:
            return
        battle['shown'] = True
        _listeners[0](arena_id, profit.without_costs(battle['data'], _tank_name))
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _tank_name(intCD):
    from items import vehicles
    return vehicles.getVehicleType(intCD).shortUserString
