"""Opens a small window for sensitivity and zoom beside the game's Esc menu during a battle."""
import json

import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import battle_keys, config, sensitivity, zoom

LAYOUT_PATH = ('mods', 'maksforge_mouse_and_zoom', 'views', 'SensitivityView')

_state = {'window': None, 'originals': {}}


def install(settings, fields, set_zoom):
    if _state['originals']:
        return
    layout_id = _layout_id()
    if layout_id < 0:
        LOG_ERROR(zoom.LOG_PREFIX, 'OpenWG Gameface is not installed, the window in battle stays off')
        return
    from gui.Scaleform.daapi.view.battle.shared.ingame_menu import IngameMenu

    def change_zoom(is_on, steps):
        set_zoom(is_on, steps)
        zoom.apply_now()

    def open_beside(menu):
        if settings['enabled']:
            _open(layout_id, _content(settings, fields), menu.getParentWindow(),
                  lambda name, value: _set(fields, name, value), change_zoom)

    def after(name, action):
        original = getattr(IngameMenu, name)
        _state['originals'][name] = IngameMenu.__dict__.get(name)

        def replaced(menu, *args):
            result = original(menu, *args)
            _safely(action, menu, *args)
            return result
        setattr(IngameMenu, name, replaced)

    after('_populate', open_beside)
    after('as_setVisibilityS', lambda menu, visible: open_beside(menu) if visible else close())
    dispose = IngameMenu.__dict__['_dispose']
    _state['originals']['_dispose'] = dispose

    def close_first(menu):
        _safely(close)
        dispose(menu)
    IngameMenu._dispose = close_first


def uninstall():
    close()
    if _state['originals']:
        from gui.Scaleform.daapi.view.battle.shared.ingame_menu import IngameMenu
        for name, original in _state['originals'].items():
            if original is None:
                delattr(IngameMenu, name)
            else:
                setattr(IngameMenu, name, original)
        _state['originals'] = {}


def close():
    window, _state['window'] = _state['window'], None
    if window is not None:
        window.destroy()


def _open(layout_id, content, parent, on_set, on_zoom):
    from gui.mods.maksforge_mouse_and_zoom.battle_view import SensitivityWindow
    if _state['window'] is not None:
        return
    window = SensitivityWindow(layout_id, content, on_set, on_zoom, parent)
    _state['window'] = window
    window.load()


def _content(settings, fields):
    values = sensitivity.current()
    used = battle_keys.SIGHTS.get(getattr(BigWorld.player().inputHandler, 'ctrlModeName', None))
    sights = [{'name': name, 'label': label, 'highest': highest, 'value': values[name], 'used': name == used}
              for name, label, highest, _ in fields]
    steps = zoom.checked(settings['zoom_steps']) or config.DEFAULTS['zoom_steps']
    return json.dumps({'sights': sights, 'zoom': {
        'on': bool(settings['custom_zoom']), 'steps': steps, 'most': zoom.MAX_STEPS, 'lowest': zoom.MIN_ZOOM,
        'highest': zoom.MAX_ZOOM}})


def _set(fields, name, value):
    highest = dict((field[0], field[2]) for field in fields)
    if name in highest:
        value = min(highest[name], max(battle_keys.STEP, round(float(value), 2)))
        if sensitivity.store({name: value}):
            LOG_NOTE(zoom.LOG_PREFIX, 'set in battle: %s %.2f' % (name, value))


def _safely(action, *args):
    try:
        action(*args)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _layout_id():
    from gui.impl.gen import R
    node = getattr(R, LAYOUT_PATH[0], None)
    for key in LAYOUT_PATH[1:]:
        if node is None:
            return -1
        node = node.dyn(key)
    return node() if node is not None else -1
