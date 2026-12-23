"""Two keys that raise or lower the sensitivity of the sight in use during a battle."""
import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import sensitivity, zoom

STEP = 0.01
HOLD_SECONDS = 0.4
REPEAT_SECONDS = 0.08
SIGHTS = {'arcade': 'arcade', 'sniper': 'sniper', 'dualgun': 'sniper', 'twinGun': 'sniper',
          'strategic': 'strategic', 'arty': 'trajectory', 'deathfreecam': 'freecam'}


class BattleKeys(object):

    def __init__(self, keys_of, is_held, fields, show):
        self._keys_of = keys_of
        self._is_held = is_held
        self._fields = fields
        self._show = show
        self._direction = 0
        self._callback = None

    def install(self):
        from gui import InputHandler
        InputHandler.g_instance.onKeyDown += self._on_key_down

    def uninstall(self):
        from gui import InputHandler
        InputHandler.g_instance.onKeyDown -= self._on_key_down
        self._stop()

    def _on_key_down(self, _):
        try:
            if self._direction or not _is_aiming():
                return
            for direction in (1, -1):
                if self._held(direction):
                    self._direction = direction
                    self._step(HOLD_SECONDS)
                    return
        except Exception:
            self._stop()
            LOG_CURRENT_EXCEPTION()

    def _held(self, direction):
        keys = self._keys_of(direction)
        return bool(keys) and self._is_held(keys)

    def _step(self, wait):
        name = SIGHTS.get(BigWorld.player().inputHandler.ctrlModeName)
        if name is None:
            self._stop()
            return
        label, highest = self._fields[name]
        value = min(highest, max(STEP, round(sensitivity.current()[name] + self._direction * STEP, 2)))
        sensitivity.store({name: value})
        self._show('%s %.2f' % (label, value))
        self._callback = BigWorld.callback(wait, self._repeat)

    def _repeat(self):
        self._callback = None
        try:
            if _is_aiming() and self._held(self._direction):
                self._step(REPEAT_SECONDS)
            else:
                LOG_NOTE(zoom.LOG_PREFIX, 'battle key used')
                self._stop()
        except Exception:
            self._stop()
            LOG_CURRENT_EXCEPTION()

    def _stop(self):
        self._direction = 0
        if self._callback is not None:
            BigWorld.cancelCallback(self._callback)
            self._callback = None


def _is_aiming():
    """False in the garage, while the cursor is shown and while the player types in the chat."""
    from messenger import MessengerEntry
    player = BigWorld.player()
    return (hasattr(player, 'isForcedGuiControlMode') and player.inputHandler is not None
            and not player.isForcedGuiControlMode() and not MessengerEntry.g_instance.gui.isFocused())
