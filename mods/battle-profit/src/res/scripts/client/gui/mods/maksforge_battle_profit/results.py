import time

import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

from gui.mods.maksforge_battle_profit import costs, profit
from gui.mods.maksforge_battle_profit.config import MAX_AGE_SECONDS

LOG_PREFIX = '[maksforge.battle_profit]'
RETRY_SECONDS = 2.0
MAX_ATTEMPTS = 15
SHOW_WITHOUT_COSTS_AFTER = 1.5
# The client runs one results request at a time and fails any other. After a battle the game asks for its results
# screen first and signals when that is done; the mod asks only then, or after this long without a signal.
SIGNAL_TIMEOUT_SECONDS = 10.0
# During a battle the results are out of reach; the messages about what was paid get this long to come in.
PAID_MESSAGES_SECONDS = 3.0

_pending = {}
_seen = set()
_popups = {}
_lobby = {'visit': 0, 'ready': False}


def install(garage, battle):
    from PlayerEvents import g_playerEvents
    from gui.shared import EVENT_BUS_SCOPE, events, g_eventBus
    from messenger.proto.events import g_messengerEvents
    if _popups:
        return
    costs.load()
    _popups.update(garage=garage, battle=battle)
    g_messengerEvents.serviceChannel.onChatMessageReceived += _on_message
    g_playerEvents.onAccountBecomeNonPlayer += _on_lobby_left
    g_playerEvents.onAvatarReady += _on_battle_loaded
    g_playerEvents.onPlayerEntityChanging += _on_leaving
    g_playerEvents.onAvatarBecomeNonPlayer += _stop_battle_popups
    g_eventBus.addListener(events.LobbySimpleEvent.BATTLE_RESULTS_PROCESSED, _on_lobby_ready, EVENT_BUS_SCOPE.LOBBY)


def uninstall():
    from PlayerEvents import g_playerEvents
    from gui.shared import EVENT_BUS_SCOPE, events, g_eventBus
    from messenger.proto.events import g_messengerEvents
    if not _popups:
        return
    g_messengerEvents.serviceChannel.onChatMessageReceived -= _on_message
    g_playerEvents.onAccountBecomeNonPlayer -= _on_lobby_left
    g_playerEvents.onAvatarReady -= _on_battle_loaded
    g_playerEvents.onPlayerEntityChanging -= _on_leaving
    g_playerEvents.onAvatarBecomeNonPlayer -= _stop_battle_popups
    g_eventBus.removeListener(events.LobbySimpleEvent.BATTLE_RESULTS_PROCESSED, _on_lobby_ready, EVENT_BUS_SCOPE.LOBBY)
    _popups.clear()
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
    _stop_battle_popups()


def _on_battle_loaded(*_):
    try:
        if _popups['battle']:
            _popups['battle'].start()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _on_leaving(*_):
    try:
        if _popups['battle']:
            _popups['battle'].leave()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _stop_battle_popups(*_):
    try:
        if _popups['battle']:
            _popups['battle'].stop()
    except Exception:
        LOG_CURRENT_EXCEPTION()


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
        if not message.data or _is_old(message):
            return
        if message.type == SYS_MESSAGE_TYPE.autoMaintenance.index():
            costs.on_maintenance(message.data)
        if message.type != SYS_MESSAGE_TYPE.battleResults.index():
            return
        arena_id = message.data.get('arenaUniqueID')
        if not arena_id or arena_id in _seen:
            return
        _seen.add(arena_id)
        _pending[arena_id] = {'order': len(_seen), 'received': time.time(), 'data': message.data, 'busy': False,
                              'attempts': 0, 'shown': False}
        if _lobby['ready']:
            _start(arena_id)
        elif _popups['battle'] and _cache() is None:
            visit = _popups['battle'].visit
            BigWorld.callback(PAID_MESSAGES_SECONDS, lambda: _show_in_battle(arena_id, message.data, visit))
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _is_old(message):
    return bool(message.sentTime) and time.time() - message.sentTime > MAX_AGE_SECONDS


def _show_in_battle(arena_id, data, visit):
    try:
        if not _popups or visit != _popups['battle'].visit or _cache() is not None:
            return
        tank = profit.only_tank(data.get('playerVehicles') or {})
        paid = costs.take_paid(tank)
        cost = costs.usual(tank) if paid is None else paid
        summary = dict(profit.from_message(data, tank_name, _event_bonus(data), cost), about=paid is None and cost is not None)
        LOG_NOTE(LOG_PREFIX, 'during the next battle: earned %s, costs %s (%s), xp %s' % (
            summary['earned'], cost, 'reported' if paid is not None else 'usual', summary['xp']))
        _popups['battle'].show(arena_id, summary)
    except Exception:
        LOG_CURRENT_EXCEPTION()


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
        summary = profit.from_results(results, tank_name)
        if summary is None:
            return
        LOG_NOTE(LOG_PREFIX, 'earned %(earned)d, costs %(costs)d, profit %(profit)d, xp %(xp)d' % summary)
        tank = profit.only_tank(results['personal'])
        if tank is not None:
            costs.remember(tank, summary['costs'])
        garage = _popups['garage']
        (garage.update if shown else garage.show)(arena_id, summary)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _show_without_costs(arena_id):
    try:
        battle = _pending.get(arena_id)
        if battle is None or battle['shown'] or _cache() is None:
            return
        battle['shown'] = True
        _popups['garage'].show(arena_id, profit.from_message(battle['data'], tank_name, _event_bonus(battle['data'])))
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _event_bonus(data):
    def bonus(currency):
        try:
            from chat_shared import SYS_MESSAGE_TYPE
            from gui.shared.system_factory import collectMessengerServerFormatter
            formatter = collectMessengerServerFormatter(SYS_MESSAGE_TYPE.battleResults.index())
            return formatter._getAdditionalBonusValue(data.get('detailedRewards') or {}, currency) or 0
        except Exception:
            LOG_CURRENT_EXCEPTION()
            return 0
    return bonus


def tank_name(intCD):
    from items import vehicles
    return vehicles.getVehicleType(intCD).shortUserString
