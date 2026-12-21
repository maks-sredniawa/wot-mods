import json
import time
import weakref

from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR

LOG_PREFIX = '[maksforge.battle_profit]'
LAYOUT_PATH = ('mods', 'maksforge_battle_profit', 'views', 'ProfitToastView')
# A pop-up cut short by leaving the garage comes back, unless it was up long enough to read.
READ_SECONDS = 3.0
KEEP_SECONDS = 30 * 60

_queue = []
_views = weakref.WeakSet()
_state = {'seconds': 6, 'on_opened': None, 'shown_at': None}


def install(seconds, on_garage_opened):
    try:
        import openwg_gameface
    except ImportError:
        LOG_ERROR(LOG_PREFIX, 'OpenWG Gameface is not installed, the pop-up stays off')
        return False
    layout_id = _layout_id()
    if layout_id < 0:
        LOG_ERROR(LOG_PREFIX, 'the game did not register the pop-up, it stays off')
        return False
    from gui.mods.maksforge_battle_profit import toast_view
    from gui.shared.system_factory import registerDynamicRandomHangarPresenters
    del _queue[:]
    _state.update(seconds=seconds, on_opened=on_garage_opened, shown_at=None)
    registerDynamicRandomHangarPresenters(layout_id, lambda: toast_view.ProfitToastView(layout_id))
    return True


def show(battle_id, summary):
    _queue.append((battle_id, summary, time.time()))
    if len(_queue) == 1:
        _render()


def update(battle_id, summary):
    for index, (queued_id, _, queued_at) in enumerate(_queue):
        if queued_id == battle_id:
            _queue[index] = (battle_id, summary, queued_at)
            if index == 0:
                _render()
            return
    show(battle_id, summary)


def attach(view):
    _views.add(view)
    _queue[:] = [entry for entry in _queue if time.time() - entry[2] < KEEP_SECONDS]
    _render()
    _state['on_opened']()


def detach(view):
    _views.discard(view)
    if _views:
        return
    if _queue and _state['shown_at'] is not None and time.time() - _state['shown_at'] >= READ_SECONDS:
        _queue.pop(0)
    _state['shown_at'] = None


def on_shown(battle_id):
    if _queue and str(_queue[0][0]) == battle_id:
        _state['shown_at'] = time.time()


def on_done(battle_id):
    if _queue and str(_queue[0][0]) == battle_id:
        _queue.pop(0)
        _render()


def _render():
    _state['shown_at'] = None
    content = json.dumps(_content()) if _queue else ''
    for view in list(_views):
        try:
            view.show(content)
        except Exception:
            LOG_CURRENT_EXCEPTION()


def _content():
    battle_id, summary, _ = _queue[0]
    # The id goes as text: an arena id is larger than the whole numbers JavaScript keeps exactly.
    return dict(summary, id=str(battle_id), seconds=_state['seconds'])


def _layout_id():
    from gui.impl.gen import R
    node = getattr(R, LAYOUT_PATH[0], None)
    for key in LAYOUT_PATH[1:]:
        if node is None:
            return -1
        node = node.dyn(key)
    return node() if node is not None else -1
