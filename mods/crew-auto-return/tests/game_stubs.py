"""Stand-ins for the game modules the mod imports, so tests run outside the client (Python 2.7 or 3)."""
import os
import sys
import types

MODS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'res', 'scripts', 'client', 'gui', 'mods')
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
        self.exceptions = 0

    def note(self, *args):
        self.notes.append(' '.join(str(a) for a in args))

    def exception(self):
        self.exceptions += 1


class Tank(object):

    def __init__(self, intCD, name='Tank', on=False, fought=True, **flags):
        self.intCD = intCD
        self.name = self.shortUserName = name
        self.on = on
        self.lastCrew = [1, 2, 3] if fought else None
        self.isCrewLocked = self.isLocked = self.rentalIsOver = False
        self.activeInNationGroup = True
        self.isOnlyForEventBattles = self.isOnlyForBattleRoyaleBattles = False
        for flag, value in flags.items():
            assert hasattr(self, flag)
            setattr(self, flag, value)

    @property
    def isAutoReturn(self):
        return self.on and self.lastCrew is not None


def adisp_process(function):
    """Mirrors adisp: each yielded thing takes a callback, whose value goes back into the generator."""
    def run(*args):
        steps = function(*args)

        def resume(value=None):
            try:
                steps.send(value)(resume)
            except StopIteration:
                pass
        resume()
    return run


class SettingsApi(object):

    def __init__(self, saved=None):
        self.saved = saved
        self.shown = None
        self.callback = None

    def setModTemplate(self, linkage, template, callback):
        self.linkage, self.callback = linkage, callback
        self.shown = dict(self.saved or {'enabled': template['enabled']})
        return dict(self.shown)

    def updateModSettings(self, linkage, values):
        self.shown = dict(values)
        self.callback(linkage, dict(values))


def module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__path__ = []
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


class Game(object):
    """Replaces the game modules with fresh stubs and forgets every loaded mod module."""

    def __init__(self, tanks=(), page='aslain', saved_page=None):
        roots = ('gui', 'helpers', 'skeletons', 'adisp', 'BigWorld', 'PlayerEvents')
        for name in [name for name in sys.modules if name.split('.')[0] in roots]:
            del sys.modules[name]
        self.log = Log()
        self.tanks = list(tanks)
        self.requests = []
        self.messages = []
        self.timers = []
        self.refuse = set()
        self.hold_answers = False
        self.unanswered = []
        self.late_data = []
        self.hold_data = False
        self.in_garage = True
        self.synced = Event()
        self.show_garage = Event()
        self.player = type('Player', (), {'databaseID': 500})()
        self.api = SettingsApi(saved_page)
        game = self

        class Processor(object):

            def __init__(self, tank, value):
                self.tank, self.value = tank, value

            def request(self):
                return self.send

            def send(self, callback):
                game.requests.append((self.tank.intCD, self.value))
                game.unanswered.append((self.tank, self.value, callback))
                if not game.hold_answers:
                    game.answer()

        cache = type('ItemsCache', (), {'onSyncCompleted': self.synced, 'items': self, 'isSynced': lambda _: True})()
        module('debug_utils', LOG_NOTE=self.log.note, LOG_CURRENT_EXCEPTION=self.log.exception)
        module('adisp', adisp_process=adisp_process)
        module('BigWorld', callback=lambda seconds, call: self.timers.append(call), player=lambda: self.player)
        module('PlayerEvents', g_playerEvents=type('Events', (), {'onAccountShowGUI': self.show_garage})())
        messages = module('gui.SystemMessages', pushMessage=self.messages.append)
        module('gui', SystemMessages=messages)
        module('gui.mods').__path__ = [MODS_DIR]
        for name in ('gui.shared', 'gui.shared.gui_items', 'gui.shared.gui_items.processors', 'gui.shared.utils',
                     'skeletons', 'skeletons.gui'):
            module(name)
        module('gui.shared.gui_items.processors.vehicle', VehicleAutoReturnProcessor=Processor)
        module('gui.shared.utils.requesters', REQ_CRITERIA=type('Criteria', (), {'INVENTORY': IN_INVENTORY}))
        module('helpers', dependency=type('dependency', (), {'instance': staticmethod(lambda _: cache)}),
               isPlayerAccount=lambda: self.in_garage)
        module('skeletons.gui.shared', IItemsCache=object)
        templates = type('Templates', (), {'createLabel': staticmethod(lambda text: {'type': 'Label', 'text': text})})
        if page:
            module({'aslain': 'gui.aslainMenu', 'izeberg': 'gui.modsSettingsApi'}[page],
                   g_modsSettingsApi=self.api, templates=templates)

    def getVehicles(self, criteria):
        assert criteria is IN_INVENTORY
        return dict((tank.intCD, tank) for tank in self.tanks)

    def answer(self):
        tank, value, callback = self.unanswered.pop(0)
        success = tank.intCD not in self.refuse
        if success:
            self.late_data.append((tank, value))
            if not self.hold_data:
                self.deliver_data()
        callback(type('Result', (), {'success': success})())

    def enter_battle(self, applied):
        """The client answers what is still pending as failed, whether or not the server got to it."""
        self.in_garage = False
        for tank, value, callback in self.unanswered:
            if applied:
                tank.on = value
            callback(type('Result', (), {'success': False})())
        self.unanswered = []
        self.run_timers()

    def deliver_data(self):
        for tank, value in self.late_data:
            tank.on = value
        self.late_data = []
        self.synced(2, {})

    def run_timers(self, limit=1000):
        while self.timers and limit:
            self.timers.pop(0)()
            limit -= 1
        assert limit, 'the mod never stops'

    def enter_garage(self):
        self.in_garage = True
        self.show_garage({})
        self.run_timers()

    def sync(self):
        self.synced(2, {})
        self.run_timers()
