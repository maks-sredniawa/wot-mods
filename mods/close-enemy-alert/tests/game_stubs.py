"""Stand-ins for the game modules a mod imports, so tests run outside the client (Python 2.7 or 3)."""
import os
import sys
import types

MODS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'res', 'scripts', 'client', 'gui', 'mods')


class Position(object):

    def __init__(self, x, z, y=0):
        self.x, self.y, self.z = x, y, z


class Entry(object):

    def __init__(self, entry_id, x, enemy=True):
        self.entry_id = entry_id
        self.position = Position(x, 0)
        self.class_tag = 'heavyTank'
        self.enemy = enemy
        self.alive = self.active = self.spotted = True

    def getID(self):
        return self.entry_id

    def getClassTag(self):
        return self.class_tag

    def isEnemy(self):
        return self.enemy

    def isAlive(self):
        return self.alive

    def isActive(self):
        return self.active

    def isInAoI(self):
        return self.spotted


class ArenaVehiclesPlugin(object):

    def __init__(self):
        self._entries = {}
        self.calls = []

    def start(self):
        self.calls.append('start')

    def stop(self):
        self.calls.append('stop')
        self._entries.clear()

    def getVehiclePosition(self, vehicleID):
        return self._entries[vehicleID].position

    def _invoke(self, entryID, name, *args):
        self.calls.append((entryID, name))


class Game(object):

    def __init__(self):
        self.own_position = Position(0, 0)
        self.own_alive = True
        self.own_position_requests = 0
        self.callbacks = {}
        self._next = 0

    def get_own_position(self):
        self.own_position_requests += 1
        return self.own_position

    def callback(self, delay, function):
        self._next += 1
        self.callbacks[self._next] = function
        return self._next

    def cancel(self, callback_id):
        del self.callbacks[callback_id]

    def tick(self):
        due, self.callbacks = self.callbacks, {}
        for function in due.values():
            function()


class Log(object):

    def __init__(self):
        self.notes = []
        self.errors = []
        self.exceptions = 0

    def note(self, *args):
        self.notes.append(' '.join(str(a) for a in args))

    def error(self, *args):
        self.errors.append(' '.join(str(a) for a in args))

    def exception(self):
        self.exceptions += 1


def module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


def install():
    """Replaces the game modules with fresh stubs and forgets every loaded mod module."""
    for name in [name for name in sys.modules if name == 'gui' or name.startswith('gui.')]:
        del sys.modules[name]
    log = Log()
    module('debug_utils', LOG_NOTE=log.note, LOG_ERROR=log.error, LOG_CURRENT_EXCEPTION=log.exception)
    game = Game()
    module('BigWorld', callback=game.callback, cancelCallback=game.cancel)
    gui = module('gui')
    gui.__path__ = []
    gui.mods = module('gui.mods')
    gui.mods.__path__ = [MODS_DIR]
    getter = module('gui.battle_control.avatar_getter', getOwnVehiclePosition=game.get_own_position,
                    isVehicleAlive=lambda: game.own_alive)
    module('gui.battle_control', avatar_getter=getter)
    plugin_class = type('ArenaVehiclesPlugin', (ArenaVehiclesPlugin,), {
        'start': lambda self: ArenaVehiclesPlugin.start(self), 'stop': lambda self: ArenaVehiclesPlugin.stop(self)})
    path = 'gui'
    for part in ('Scaleform', 'daapi', 'view', 'battle', 'shared', 'minimap'):
        path += '.' + part
        module(path).__path__ = []
    module(path + '.plugins', ArenaVehiclesPlugin=plugin_class)
    return log, game, plugin_class
