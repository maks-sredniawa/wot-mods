"""Adds the mod's view to the game's garage, whose page also draws the equipment cards."""
from debug_utils import LOG_ERROR

LOG_PREFIX = '[maksforge.equipment_finder]'
LAYOUT_PATH = ('mods', 'maksforge_equipment_finder', 'views', 'OtherTanksView')

_installed = []


def install(settings):
    if _installed:
        return
    try:
        import openwg_gameface
    except ImportError:
        LOG_ERROR(LOG_PREFIX, 'OpenWG Gameface is not installed, the mod stays off')
        return
    layout_id = _layout_id()
    if layout_id < 0:
        LOG_ERROR(LOG_PREFIX, 'the game did not register the view, the mod stays off')
        return
    from gui.mods.maksforge_equipment_finder import view
    from gui.shared.system_factory import registerDynamicRandomHangarPresenters
    registerDynamicRandomHangarPresenters(layout_id, lambda: view.OtherTanksView(layout_id, settings))
    _installed.append(layout_id)


def _layout_id():
    from gui.impl.gen import R
    node = getattr(R, LAYOUT_PATH[0], None)
    for key in LAYOUT_PATH[1:]:
        if node is None:
            return -1
        node = node.dyn(key)
    return node() if node is not None else -1
