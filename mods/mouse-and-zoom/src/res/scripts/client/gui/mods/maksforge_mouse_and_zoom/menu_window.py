"""Opens a small window for sensitivity and zoom beside the game's Esc menu, in the garage and in battle."""
import json

import BigWorld
import Keys
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import battle_keys, config, sensitivity, zoom

READY_SECONDS = 2.0
GARAGE_ESCAPE_SECONDS = 0.25
LAYOUT_PATH = ('mods', 'maksforge_mouse_and_zoom', 'views', 'SensitivityView')

_state = {'window': None, 'menu': None, 'originals': []}


def install(settings, fields, set_zoom):
    if _state['originals']:
        return
    layout_id = _layout_id()
    if layout_id < 0:
        LOG_ERROR(zoom.LOG_PREFIX, 'OpenWG Gameface is not installed, the window beside the Esc menu stays off')
        return
    from gui import InputHandler
    from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow

    def change_zoom(is_on, steps):
        set_zoom(is_on, steps)
        zoom.apply_to_running_battle()

    def open_beside_menu(*_):
        if _state['menu'] is not None and settings['enabled']:
            _open(layout_id, _content(settings, fields), lambda name, value: _set(fields, name, value), change_zoom)

    def menu_opened(menu):
        _state['menu'] = menu
        open_beside_menu()

    def menu_closes(_):
        _state['menu'] = None
        close()

    InputHandler.g_instance.onKeyDown += _on_key_down
    def attach(menu_class, leaving):
        _replace(menu_class, '_populate', after=menu_opened)
        _replace(menu_class, '_dispose', before=menu_closes)
        for name in leaving:
            _replace(menu_class, name, before=lambda _: close())

    attach(_battle_menu(), ('_doLeaveArena',))
    attach(_garage_menu(), ('logoffClick', 'quitClick'))
    # The game's Settings open over the menu, which stays open behind them.
    _replace(SettingsWindow, '_populate', before=lambda _: close())
    _replace(SettingsWindow, '_dispose', after=open_beside_menu)
    _take_garage_escape()


def _battle_menu():
    from gui.Scaleform.daapi.view.battle.shared.ingame_menu import IngameMenu
    return IngameMenu


def _garage_menu():
    from gui.Scaleform.daapi.view.lobby.LobbyMenu import LobbyMenu
    return LobbyMenu


def _on_key_down(event):
    if event.key == Keys.KEY_ESCAPE and _state['window'] is not None:
        # The game handles this key press after this call, and would open the menu again if it were closed already.
        menu = _state['menu']
        BigWorld.callback(GARAGE_ESCAPE_SECONDS if _is_garage_menu(menu) else 0.0, lambda: _safely(_close_menu, menu))


def _close_menu(menu):
    if _state['window'] is not None and menu is not None and _state['menu'] is menu:
        menu.onWindowClose()


def _is_garage_menu(menu):
    return isinstance(menu, _garage_menu())


def _take_garage_escape():
    """In the garage the key comes some frames later, and opens the menu when none is open."""
    from gui.Scaleform.managers.GameInputMgr import GameInputMgr, _KEY_ESCAPE
    original = GameInputMgr.__dict__['handleGlobalKeyEvent']

    def handle(manager, key_code, event_type):
        try:
            if key_code == _KEY_ESCAPE and _state['window'] is not None and _is_garage_menu(_state['menu']):
                _close_menu(_state['menu'])
                return
        except Exception:
            LOG_CURRENT_EXCEPTION()
        original(manager, key_code, event_type)

    _state['originals'].append((GameInputMgr, 'handleGlobalKeyEvent', original))
    GameInputMgr.handleGlobalKeyEvent = handle


def _replace(owner, name, before=None, after=None):
    original = owner.__dict__[name]

    def replaced(view, *args, **kwargs):
        if before:
            _safely(before, view)
        result = original(view, *args, **kwargs)
        if after:
            _safely(after, view)
        return result

    _state['originals'].append((owner, name, original))
    setattr(owner, name, replaced)


def uninstall():
    close()
    if _state['originals']:
        from gui import InputHandler
        InputHandler.g_instance.onKeyDown -= _on_key_down
    for owner, name, original in _state['originals']:
        setattr(owner, name, original)
    _state.update(originals=[], menu=None)


def close():
    window, _state['window'] = _state['window'], None
    if window is not None:
        window.destroy()


def _open(layout_id, content, on_set, on_zoom):
    from gui.mods.maksforge_mouse_and_zoom.menu_view import SensitivityWindow
    if _state['window'] is not None:
        return
    window = SensitivityWindow(layout_id, content, on_set, on_zoom, _fail)
    _state['window'] = window
    window.load()
    BigWorld.callback(READY_SECONDS, lambda: _safely(_check, window))


def _check(window):
    """An unfinished window could cover the game's menu without being seen."""
    if _state['window'] is window and not window.content.is_placed:
        LOG_ERROR(zoom.LOG_PREFIX, 'the window beside the Esc menu did not get ready and was closed')
        close()


def _fail():
    # The page is still inside its own call, so the window goes in the next frame.
    BigWorld.callback(0.0, lambda: _safely(close))


def _content(settings, fields):
    values = sensitivity.current()
    used = battle_keys.SIGHTS.get(getattr(BigWorld.player().inputHandler, 'ctrlModeName', None))
    sights = [{'name': name, 'label': label, 'lowest': sensitivity.LOWEST, 'highest': highest, 'top': sensitivity.HIGHEST,
               'value': values[name], 'used': name == used}
              for name, label, highest, _ in fields]
    steps = zoom.checked(settings['zoom_steps']) or config.DEFAULTS['zoom_steps']
    return json.dumps({'sights': sights, 'zoom': {
        'on': bool(settings['custom_zoom']), 'steps': steps, 'most': zoom.MAX_STEPS, 'top': zoom.MAX_ZOOM, 'lowest': zoom.MIN_ZOOM,
        'highest': zoom.highest(settings), 'view': zoom.field_of_view()}})


def _set(fields, name, value):
    if name in [field[0] for field in fields]:
        value = min(sensitivity.HIGHEST, max(sensitivity.LOWEST, round(float(value), 2)))
        if sensitivity.store({name: value}):
            LOG_NOTE(zoom.LOG_PREFIX, 'set in the window: %s %.2f' % (name, value))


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
