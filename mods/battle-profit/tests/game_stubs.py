"""Stand-ins for the game modules a mod imports, so tests run outside the client (Python 2.7 or 3)."""
import contextlib
import os
import sys
import types

MODS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'res', 'scripts', 'client', 'gui', 'mods')
LAYOUT = ('mods', 'maksforge_battle_profit', 'views', 'ProfitToastView')
LAYOUT_ID = 90211
BATTLE_RESULTS_TYPE = 2
MAINTENANCE_TYPE = 9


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


class BattleResultsCache(object):
    """Answers like the client: one request at a time, and any other meanwhile fails with the cooldown code."""

    def __init__(self, engine):
        self.engine = engine
        self.answers = {}
        self.asked = []
        self.latency = 0
        self.waiting = False

    def get(self, arena_id, callback):
        self.asked.append(arena_id)
        if self.waiting:
            callback(-5, None)
            return
        if not self.latency:
            callback(*self.answers.get(arena_id, (-1, None)))
            return
        self.waiting = True
        self.engine.callback(self.latency, lambda: self.respond(arena_id, callback))

    def respond(self, arena_id, callback):
        self.waiting = False
        callback(*self.answers.get(arena_id, (-1, None)))


class Account(object):

    def __init__(self, engine):
        self.battleResultsCache = BattleResultsCache(engine)


class EventBus(object):

    def __init__(self):
        self.listeners = []

    def addListener(self, event_type, handler, scope=0):
        self.listeners.append((event_type, handler, scope))

    def removeListener(self, event_type, handler, scope=0):
        self.listeners.remove((event_type, handler, scope))

    def fire(self, event_type, scope):
        for registered, handler, registered_scope in list(self.listeners):
            if (registered, registered_scope) == (event_type, scope):
                handler(object())


class Avatar(object):
    pass


class Engine(object):

    def __init__(self):
        self.account = Account(self)
        self.current = self.account
        self.now = 0.0
        self.callbacks = []

    def player(self):
        return self.current

    def callback(self, delay, action):
        self.callbacks.append((self.now + delay, action))

    def advance(self, seconds):
        end = self.now + seconds
        while True:
            due = [entry for entry in self.callbacks if entry[0] <= end]
            if not due:
                break
            entry = min(due, key=lambda item: item[0])
            self.callbacks.remove(entry)
            self.now = entry[0]
            entry[1]()
        self.now = end


class Message(object):

    def __init__(self, data, type=BATTLE_RESULTS_TYPE, sentTime=None):
        self.data = data
        self.type = type
        self.sentTime = sentTime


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
        self._finalize()

    def _onLoading(self, *args, **kwargs):
        pass

    def _finalize(self):
        pass

    def _getEvents(self):
        return ()


class Screen(ViewComponent):
    """Stands in for a game screen that builds its children and loads them."""
    children = ()

    def _getChildComponents(self):
        return self.children

    def open(self):
        children = self._getChildComponents()
        if isinstance(children, tuple):
            children = dict.fromkeys(children)
        self.built = dict((key, make()) for key, make in children.items() if make)
        for child in self.built.values():
            child.load()
        return self.built.get(LAYOUT_ID)

    def close(self):
        for child in self.built.values():
            child.destroy()


class ResNode(object):
    """Mirrors R.<a>.dyn(<b>)...(): calling a node gives its resource id, or -1 when the game has none."""

    def __init__(self, ids, path):
        self.ids = ids
        self.path = path

    def dyn(self, key):
        return ResNode(self.ids, self.path + (key,))

    def __call__(self):
        return self.ids.get(self.path, -1)


class BattleResultsFormatter(object):

    def _getAdditionalBonusValue(self, detailedRewards, bonusName):
        return 0


class HolidayOpsFormatter(BattleResultsFormatter):

    def _getAdditionalBonusValue(self, detailedRewards, bonusName):
        return detailedRewards.get('ho_battle', {}).get(bonusName, 0)


class SysMessageType(object):

    def __init__(self, index):
        self.index = lambda: index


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

    def __init__(self, gameface=True):
        roots = ('gui', 'openwg_gameface', 'constants', 'helpers', 'skeletons', 'frameworks', 'messenger', 'items', 'chat_shared', 'BigWorld', 'PlayerEvents')
        for name in [name for name in sys.modules if name.split('.')[0] in roots]:
            del sys.modules[name]
        self.log = Log()
        self.engine = Engine()
        self.presenters = {}
        self.messages = Event()
        module('debug_utils', LOG_NOTE=self.log.note, LOG_ERROR=self.log.error, LOG_CURRENT_EXCEPTION=self.log.exception)
        module('BigWorld', player=self.engine.player, callback=self.engine.callback)
        module('chat_shared', SYS_MESSAGE_TYPE=type('Types', (), {
            'battleResults': SysMessageType(BATTLE_RESULTS_TYPE), 'autoMaintenance': SysMessageType(MAINTENANCE_TYPE)}))
        module('constants',
               AUTO_MAINTENANCE_TYPE=type('Type', (), {'REPAIR': 1, 'LOAD_AMMO': 2, 'EQUIP': 3, 'EQUIP_BOOSTER': 4}),
               AUTO_MAINTENANCE_RESULT=type('Result', (), {'OK': 0, 'NOT_ENOUGH_ASSETS': 1, 'NOT_PERFORMED': 2}))
        module('gui')
        module('gui.mods').__path__ = [MODS_DIR]
        for name in ('messenger', 'messenger.proto', 'gui.impl', 'gui.impl.pub', 'gui.shared', 'frameworks', 'items',
                     'gui.impl.battle', 'gui.impl.battle.random', 'gui.impl.lobby', 'gui.impl.lobby.battle_results',
                     'skeletons', 'skeletons.gui'):
            module(name)
        self.bus = EventBus()
        self.lobby_left = Event()
        player_events = type('PlayerEvents', (), {})()
        player_events.onAccountBecomeNonPlayer = self.lobby_left
        self.battle_loaded = player_events.onAvatarReady = Event()
        self.battle_left = player_events.onAvatarBecomeNonPlayer = Event()
        self.leaving_battle = player_events.onPlayerEntityChanging = Event()
        module('PlayerEvents', g_playerEvents=player_events)
        lobby_event = type('LobbySimpleEvent', (), {'BATTLE_RESULTS_PROCESSED': 'processed'})
        shared = sys.modules['gui.shared']
        shared.g_eventBus = self.bus
        shared.EVENT_BUS_SCOPE = type('Scope', (), {'LOBBY': 3})
        shared.events = type('events', (), {'LobbySimpleEvent': lobby_event})
        channel = type('Channel', (), {})()
        channel.onChatMessageReceived = self.messages
        events = type('Events', (), {})()
        events.serviceChannel = channel
        module('messenger.proto.events', g_messengerEvents=events)
        names = {67601: 'HWK 40', 55185: 'Kolczatka'}
        module('items.vehicles', getVehicleType=lambda cd: type('Type', (), {'shortUserString': names[cd]}))
        sys.modules['items'].vehicles = sys.modules['items.vehicles']
        module('frameworks.wulf', ViewModel=ViewModel)
        module('gui.impl.pub.view_component', ViewComponent=ViewComponent)
        resources = types.ModuleType('R')
        resources.mods = ResNode({LAYOUT: LAYOUT_ID} if gameface else {}, ('mods',))
        module('gui.impl.gen', R=resources)
        self.hud = type('RandomHUDView', (Screen,), {'children': (1, 2)})
        module('gui.impl.battle.random.hud', RandomHUDView=self.hud)
        self.notices = notices = []
        notifier = type('BattleNotifier', (), {'resultsNotificationReceived': lambda _, message: notices.append(message)})
        for name in ('gui.Scaleform', 'gui.Scaleform.daapi', 'gui.Scaleform.daapi.view', 'gui.Scaleform.daapi.view.battle',
                     'gui.Scaleform.daapi.view.battle.shared'):
            module(name)
        module('gui.Scaleform.daapi.view.battle.shared.battle_notifier', BattleNotifier=notifier)
        self.notifier = notifier()
        self.results_screen = type('RandomBattleResultsView', (Screen,), {'children': {5: None}, 'arenaUniqueID': 1})
        module('gui.impl.lobby.battle_results.random_battle_results_view', RandomBattleResultsView=self.results_screen)
        self.shown_results = {}
        service = type('Service', (), {'getStatsCtrl': lambda _, arena_id: type('Ctrl', (), {
            'getResults': lambda _: type('BattleResults', (), {'results': self.shown_results[arena_id]})})()})()
        module('helpers', dependency=type('dependency', (), {'instance': staticmethod(lambda _: service)}))
        module('skeletons.gui.battle_results', IBattleResultsService=object)
        self.formatters = {BATTLE_RESULTS_TYPE: HolidayOpsFormatter()}
        module('gui.shared.system_factory', registerDynamicRandomHangarPresenters=self.presenters.__setitem__,
               collectMessengerServerFormatter=self.formatters.get)
        if gameface:
            module('openwg_gameface', gf_mod_inject=gf_mod_inject)

    def open_garage(self, results_processed=True):
        self.engine.current = self.engine.account
        view = self.presenters[LAYOUT_ID]()
        view.load()
        if results_processed:
            self.results_processed()
        return view

    def results_processed(self):
        """The game's signal that its own request for the last battle's results screen is over."""
        self.bus.fire('processed', 3)

    def enter_battle(self):
        self.lobby_left()
        self.engine.current = Avatar()
        screen = self.hud()
        screen.popup = screen.open()
        return screen
