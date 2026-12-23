"""Stand-ins for the game modules a mod imports, so tests run outside the client (Python 2.7 or 3)."""
import contextlib
import os
import sys
import types

MODS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'res', 'scripts', 'client', 'gui', 'mods')
LAYOUT = ('mods', 'maksforge_equipment_finder', 'views', 'OtherTanksView')
LAYOUT_ID = 90311
IN_INVENTORY = object()


class Event(object):

    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def __isub__(self, handler):
        self.handlers.remove(handler)
        return self

    def __call__(self, *args, **kwargs):
        for handler in list(self.handlers):
            handler(*args, **kwargs)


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


class ViewModel(object):

    def __init__(self, properties=0, commands=0):
        self.properties = []
        self.commands = []
        self.injected = None
        self._initialize()
        assert (len(self.properties), len(self.commands)) == (properties, commands)

    def _initialize(self):
        pass

    def _addStringProperty(self, name, value):
        self.properties.append(value)

    def _addViewModelProperty(self, name, model):
        self.properties.append(model)

    def _getString(self, index):
        return self.properties[index]

    def _setString(self, index, value):
        assert isinstance(value, str)
        self.properties[index] = value

    def _addCommand(self, name):
        self.commands.append(name)
        return Event()

    @contextlib.contextmanager
    def transaction(self):
        yield self


class ViewComponent(object):

    def __init__(self, layoutID=0, model=ViewModel):
        self.layoutID = layoutID
        self.__model = model()

    def getViewModel(self):
        return self.__model

    def load(self):
        """Stands in for the garage loading this child: the game calls _onLoading, then subscribes _getEvents."""
        self._onLoading()
        for event, handler in self._getEvents():
            event += handler

    def destroy(self):
        for event, handler in self._getEvents():
            event -= handler
        self._finalize()

    def _onLoading(self, *args, **kwargs):
        pass

    def _finalize(self):
        pass

    def _getEvents(self):
        return ()


class SetupScreen(object):
    """Stands in for the equipment screen: a plain view that takes child views by resource id."""

    def __init__(self):
        self.children = {}
        self.loaded = False

    def _onLoading(self, **kwargs):
        self.loaded = True

    def setChildView(self, resource_id, view):
        self.children[resource_id] = view
        view.load()

    def open(self):
        self._onLoading(selectedSlot=0)
        return self.children.get(LAYOUT_ID)


class Device(object):

    def __init__(self, intCD, inventoryCount=0):
        self.intCD = intCD
        self.inventoryCount = inventoryCount


class SetupLayouts(object):

    def __init__(self, setups):
        self.setups = setups

    def getUniqueItems(self):
        return [Device(intCD) for intCD in sorted(set(intCD for setup in self.setups for intCD in setup if intCD))]


class Tank(object):

    def __init__(self, intCD, name, *setups):
        self.intCD = intCD
        self.shortUserName = name
        self.optDevices = type('OptDevices', (), {'setupLayouts': SetupLayouts(setups)})()


class Items(object):

    def __init__(self):
        self.tanks = []
        self.depot = {}

    def getVehicles(self, criteria):
        assert criteria is IN_INVENTORY
        return dict((tank.intCD, tank) for tank in self.tanks)

    def getItemByCD(self, intCD):
        return Device(intCD, self.depot.get(intCD, 0))


class ResNode(object):
    """Mirrors R.<a>.dyn(<b>)...(): calling a node gives its resource id, or -1 when the game has none."""

    def __init__(self, ids, path):
        self.ids = ids
        self.path = path

    def dyn(self, key):
        return ResNode(self.ids, self.path + (key,))

    def __call__(self):
        return self.ids.get(self.path, -1)


def gf_mod_inject(model, name, styles=None, scripts=None, modules=None):
    model._addViewModelProperty('ModInjectModel', {'name': name, 'styles': styles, 'modules': modules})


def module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__path__ = []
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


class Game(object):
    """Replaces the game modules with fresh stubs and forgets every loaded mod module."""

    def __init__(self, gameface=True, registered=True):
        roots = ('gui', 'openwg_gameface', 'helpers', 'skeletons', 'frameworks', 'CurrentVehicle')
        for name in [name for name in sys.modules if name.split('.')[0] in roots]:
            del sys.modules[name]
        self.log = Log()
        self.items = Items()
        self.synced = Event()
        self.current = type('CurrentVehicle', (), {'item': None, 'onChanged': Event()})()
        cache = type('ItemsCache', (), {'items': self.items, 'onSyncCompleted': self.synced})()
        self.screen = type('BaseHangarAmmunitionSetupView', (SetupScreen,), {
            '_onLoading': lambda view, **kwargs: SetupScreen._onLoading(view, **kwargs)})
        self.game_method = self.screen.__dict__['_onLoading']
        module('debug_utils', LOG_NOTE=self.log.note, LOG_ERROR=self.log.error, LOG_CURRENT_EXCEPTION=self.log.exception)
        module('CurrentVehicle', g_currentVehicle=self.current)
        module('gui')
        module('gui.mods').__path__ = [MODS_DIR]
        for name in ('frameworks', 'gui.impl', 'gui.impl.pub', 'gui.impl.lobby', 'gui.impl.lobby.tank_setup',
                     'gui.impl.lobby.tank_setup.ammunition_setup', 'gui.shared', 'gui.shared.utils', 'skeletons', 'skeletons.gui'):
            module(name)
        module('frameworks.wulf', ViewModel=ViewModel)
        module('gui.impl.pub.view_component', ViewComponent=ViewComponent)
        module('gui.impl.lobby.tank_setup.ammunition_setup.base_hangar', BaseHangarAmmunitionSetupView=self.screen)
        module('gui.shared.utils.requesters', REQ_CRITERIA=type('Criteria', (), {'INVENTORY': IN_INVENTORY}))
        module('helpers', dependency=type('dependency', (), {'instance': staticmethod(lambda _: cache)}))
        module('skeletons.gui.shared', IItemsCache=object)
        resources = types.ModuleType('R')
        resources.mods = ResNode({LAYOUT: LAYOUT_ID} if registered else {}, ('mods',))
        module('gui.impl.gen', R=resources)
        if gameface:
            module('openwg_gameface', gf_mod_inject=gf_mod_inject)
