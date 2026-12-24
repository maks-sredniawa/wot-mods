"""Shows a short text above the crosshair for a moment."""
import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION

ALIAS = 'maksforgeMouseAndZoom'
ABOVE_CROSSHAIR = -230
SECONDS = 1.5
SHADOW = {'color': 0x000000, 'alpha': 0.8, 'blurX': 2, 'blurY': 2, 'strength': 2, 'quality': 2}

_state = {'created': False, 'callback': None}


def show(text):
    try:
        from gui.mods.gambiter import g_guiFlash
    except ImportError:
        from messenger import MessengerEntry
        MessengerEntry.g_instance.gui.addClientMessage(text)
        return
    if not _state['created']:
        _create(g_guiFlash)
    html = "<font face='$FieldFont' size='20' color='#E9E2BF'>%s</font>" % text
    g_guiFlash.updateComponent(ALIAS, {'text': html, 'visible': True})
    _cancel()
    _state['callback'] = BigWorld.callback(SECONDS, _hide)


def uninstall():
    _cancel()
    if _state['created']:
        from gui.mods.gambiter import g_guiFlash
        g_guiFlash.deleteComponent(ALIAS)
        _state['created'] = False


def _create(gui_flash):
    from gui.mods.gambiter.flash import COMPONENT_ALIGN, COMPONENT_TYPE
    gui_flash.createComponent(ALIAS, COMPONENT_TYPE.LABEL, {
        'text': '', 'isHtml': True, 'visible': False, 'x': 0, 'y': ABOVE_CROSSHAIR,
        'alignX': COMPONENT_ALIGN.CENTER, 'alignY': COMPONENT_ALIGN.CENTER, 'glowfilter': SHADOW})
    _state['created'] = True


def _hide():
    _state['callback'] = None
    try:
        from gui.mods.gambiter import g_guiFlash
        g_guiFlash.updateComponent(ALIAS, {'visible': False})
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _cancel():
    if _state['callback'] is not None:
        BigWorld.cancelCallback(_state['callback'])
        _state['callback'] = None
