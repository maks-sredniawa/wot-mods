"""Adds the mod's views to the game's garage, battle and results screens."""
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR

from gui.mods.maksforge_battle_profit import config, popups, profit, results

LAYOUT_PATH = ('mods', 'maksforge_battle_profit', 'views', 'ProfitToastView')


def install(settings, on_garage_opened):
    """The garage and the battle pop-ups (None when switched off or out of reach), or None when nothing can show."""
    try:
        import openwg_gameface
    except ImportError:
        LOG_ERROR(results.LOG_PREFIX, 'OpenWG Gameface is not installed, the mod stays off')
        return None
    layout_id = _layout_id()
    if layout_id < 0:
        LOG_ERROR(results.LOG_PREFIX, 'the game did not register the pop-up, the mod stays off')
        return None
    garage = popups.GaragePopups(config.seconds(settings, 'seconds'), on_garage_opened)
    _add_to_garage(layout_id, garage)
    battle = popups.BattlePopups(config.seconds(settings, 'battle_seconds')) if settings['battle_popup'] else None
    if battle and not _attempt(_add_to_battle, layout_id, battle):
        battle = None
    if battle and settings['hide_game_notice']:
        _attempt(_hide_game_notice, battle)
    if settings['results_screen']:
        _attempt(_add_to_results_screen, layout_id, garage)
    return garage, battle


def _attempt(add, *args):
    try:
        add(*args)
        return True
    except Exception:
        LOG_CURRENT_EXCEPTION()
        return False


def _add_to_garage(layout_id, garage):
    from gui.mods.maksforge_battle_profit import views
    from gui.shared.system_factory import registerDynamicRandomHangarPresenters
    registerDynamicRandomHangarPresenters(layout_id, lambda: views.PopupView(layout_id, garage))


def _add_to_battle(layout_id, battle):
    from gui.impl.battle.random.hud import RandomHUDView
    from gui.mods.maksforge_battle_profit import views
    _add_child(RandomHUDView, layout_id, lambda _: views.PopupView(layout_id, battle))


def _hide_game_notice(battle):
    from gui.Scaleform.daapi.view.battle.shared.battle_notifier import BattleNotifier
    original = BattleNotifier.resultsNotificationReceived

    def received(notifier, message):
        try:
            arena_id = message.data.get('arenaUniqueID')
            if arena_id and battle.is_open():
                battle.hold_notice(arena_id, lambda: original(notifier, message))
                return
        except Exception:
            LOG_CURRENT_EXCEPTION()
        original(notifier, message)

    BattleNotifier.resultsNotificationReceived = received


def _add_to_results_screen(layout_id, garage):
    from gui.impl.lobby.battle_results.random_battle_results_view import RandomBattleResultsView
    from gui.mods.maksforge_battle_profit import views

    def make(screen):
        arena_id = screen.arenaUniqueID
        summary = _shown_battle(arena_id)
        return summary and views.ResultsView(layout_id, summary, lambda: garage.skip(arena_id))

    _add_child(RandomBattleResultsView, layout_id, make)


def _add_child(view_class, layout_id, make):
    original = view_class._getChildComponents

    def with_child(view):
        children = original(view)
        try:
            extended = dict.fromkeys(children) if isinstance(children, tuple) else dict(children)
            child = make(view)
            if child:
                extended[layout_id] = lambda: child
                return extended
        except Exception:
            LOG_CURRENT_EXCEPTION()
        return children

    view_class._getChildComponents = with_child


def _shown_battle(arena_id):
    from helpers import dependency
    from skeletons.gui.battle_results import IBattleResultsService
    shown = dependency.instance(IBattleResultsService).getStatsCtrl(arena_id).getResults()
    return profit.from_results(shown.results, results.tank_name)


def _layout_id():
    from gui.impl.gen import R
    node = getattr(R, LAYOUT_PATH[0], None)
    for key in LAYOUT_PATH[1:]:
        if node is None:
            return -1
        node = node.dyn(key)
    return node() if node is not None else -1
