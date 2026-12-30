import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION
from gui.battle_control import avatar_getter
from gui.mods.maksforge_close_enemy_alert import config
from gui.mods.maksforge_close_enemy_alert.effects import EFFECTS

CHECK_INTERVAL = 0.2
FRAME_INTERVAL = 1 / 30.0
LEAVE_FACTOR = 1.1


class CloseEnemies(object):

    def __init__(self, plugin, settings):
        self._plugin = plugin
        self._distance = settings['distance']
        self._duration = settings['duration']
        self._settings = settings
        self._effect = EFFECTS[settings['effect']]
        self._close = set()
        self._playing = {}
        self._callback = None

    def start(self):
        self._callback = BigWorld.callback(FRAME_INTERVAL if self._playing else CHECK_INTERVAL, self._tick)

    def stop(self):
        if self._callback is not None:
            BigWorld.cancelCallback(self._callback)
            self._callback = None
        for vehicle_id in list(self._playing):
            self._end(vehicle_id)

    def _tick(self):
        self._callback = None
        try:
            self._update(BigWorld.time())
        except Exception:
            LOG_CURRENT_EXCEPTION()
        self.start()

    def _update(self, now):
        close = self._find_close()
        arrived = close - self._close
        self._close = close
        for vehicle_id, (effect, began) in list(self._playing.items()):
            if vehicle_id not in close or now - began >= self._duration:
                self._end(vehicle_id)
            else:
                effect.update(now - began)
        for vehicle_id in arrived:
            effect = self._effect(self._plugin, self._plugin._entries[vehicle_id], self._settings)
            self._playing[vehicle_id] = (effect, now)
            effect.update(0)

    def _end(self, vehicle_id):
        effect, _ = self._playing.pop(vehicle_id)
        try:
            effect.stop()
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def _find_close(self):
        spotted = [vehicle_id for vehicle_id, entry in self._plugin._entries.items() if _is_spotted_enemy(entry)]
        if not spotted or not avatar_getter.isVehicleAlive():
            return set()
        own = avatar_getter.getOwnVehiclePosition()
        if own is None:
            return set()
        return set(vehicle_id for vehicle_id in spotted
                   if _flat_distance(own, self._plugin.getVehiclePosition(vehicle_id)) <= self._limit(vehicle_id))

    def _limit(self, vehicle_id):
        return self._distance * (LEAVE_FACTOR if vehicle_id in self._close else 1)


def _is_spotted_enemy(entry):
    return entry.getClassTag() is not None and entry.isEnemy() and entry.isAlive() and entry.isActive() and entry.isInAoI()


def _flat_distance(one, other):
    return ((one.x - other.x) ** 2 + (one.z - other.z) ** 2) ** 0.5


def patch(plugin_class):
    original_start = plugin_class.start
    original_stop = plugin_class.stop
    running = {}

    def start(self):
        original_start(self)
        try:
            settings = config.load()
            if settings['enabled']:
                running[id(self)] = CloseEnemies(self, settings)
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
