"""Adds the mod's view to the game's equipment screen."""
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR

LOG_PREFIX = '[maksforge.equipment_finder]'
LAYOUT_PATH = ('mods', 'maksforge_equipment_finder', 'views', 'OtherTanksView')

_original = {}


def install(settings):
    try:
        import openwg_gameface
    except ImportError:
        LOG_ERROR(LOG_PREFIX, 'OpenWG Gameface is not installed, the mod stays off')
        return
    layout_id = _layout_id()
    if layout_id < 0:
        LOG_ERROR(LOG_PREFIX, 'the game did not register the view, the mod stays off')
        return
    if _original:
        return
    from gui.impl.lobby.tank_setup.ammunition_setup.base_hangar import BaseHangarAmmunitionSetupView
    from gui.mods.maksforge_equipment_finder import view
    original = BaseHangarAmmunitionSetupView.__dict__['_onLoading']

    def with_other_tanks(setup, *args, **kwargs):
        original(setup, *args, **kwargs)
        try:
            setup.setChildView(layout_id, view.OtherTanksView(layout_id, settings))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    _original.update(screen=BaseHangarAmmunitionSetupView, method=original)
    BaseHangarAmmunitionSetupView._onLoading = with_other_tanks


def uninstall():
    if _original:
        _original['screen']._onLoading = _original['method']
        _original.clear()


def _layout_id():
    from gui.impl.gen import R
    node = getattr(R, LAYOUT_PATH[0], None)
    for key in LAYOUT_PATH[1:]:
        if node is None:
            return -1
        node = node.dyn(key)
    return node() if node is not None else -1
