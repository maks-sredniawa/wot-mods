import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION
from gui.battle_control import avatar_getter

CHECK_INTERVAL = 0.2
LEAVE_FACTOR = 1.1


class CloseEnemies(object):

    def __init__(self, plugin, distance):
        self._plugin = plugin
        self._distance = distance
        self._drawn = set()
        self._bright = set()
        self._callback = None

    def start(self):
        self._callback = BigWorld.callback(CHECK_INTERVAL, self._tick)

    def stop(self):
        if self._callback is not None:
            BigWorld.cancelCallback(self._callback)
            self._callback = None

    def _tick(self):
        self._callback = None
        try:
            self._update()
        except Exception:
            LOG_CURRENT_EXCEPTION()
        self.start()

    def _update(self):
        spotted = dict((vehicle_id, entry) for vehicle_id, entry in self._plugin._entries.items() if _is_spotted_enemy(entry))
        # An icon has nothing to brighten until its first draw, which comes a frame after it is spotted.
        close = self._close(self._drawn.intersection(spotted))
        self._drawn = set(spotted)
        for vehicle_id in self._bright - close:
            entry = self._plugin._entries.get(vehicle_id)
            if entry is not None and entry.isAlive():
                self._plugin._invoke(entry.getID(), 'unhighlight')
        # Repeated on every check because the game switches the same highlight off; it ignores a repeat.
        for vehicle_id in close:
            self._plugin._invoke(spotted[vehicle_id].getID(), 'highlight')
        self._bright = close

    def _close(self, vehicle_ids):
        if not vehicle_ids:
            return set()
        own = avatar_getter.getOwnVehiclePosition() if avatar_getter.isVehicleAlive() else None
        if own is None:
            return set()
        return set(vehicle_id for vehicle_id in vehicle_ids
                   if _flat_distance(own, self._plugin.getVehiclePosition(vehicle_id)) <= self._limit(vehicle_id))

    def _limit(self, vehicle_id):
        return self._distance * (LEAVE_FACTOR if vehicle_id in self._bright else 1)


def _is_spotted_enemy(entry):
    return entry.getClassTag() is not None and entry.isEnemy() and entry.isAlive() and entry.isActive() and entry.isInAoI()


def _flat_distance(one, other):
    return ((one.x - other.x) ** 2 + (one.z - other.z) ** 2) ** 0.5


def patch(plugin_class, distance):
    original_start = plugin_class.start
    original_stop = plugin_class.stop
    running = {}

    def start(self):
        original_start(self)
        try:
            running[id(self)] = CloseEnemies(self, distance)
            running[id(self)].start()
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def stop(self):
        try:
            enemies = running.pop(id(self), None)
            if enemies is not None:
                enemies.stop()
        except Exception:
            LOG_CURRENT_EXCEPTION()
        original_stop(self)

    plugin_class.start = start
    plugin_class.stop = stop
