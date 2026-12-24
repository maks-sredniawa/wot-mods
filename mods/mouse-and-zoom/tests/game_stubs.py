"""Stand-ins for the game modules a mod imports, so tests run outside the client (Python 2.7 or 3)."""
import os
import sys
import types

MODS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'res', 'scripts', 'client', 'gui', 'mods')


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


def module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


class AccountSettings(object):
    values = {}

    @staticmethod
    def getSettings(key):
        return AccountSettings.values[key]

    @staticmethod
    def setSettings(key, value):
        AccountSettings.values[key] = value


class SettingsCore(object):
    """Like the game: one of the sensitivities can be switched off, and then applying it does nothing."""

    def __init__(self):
        self.onSettingsApplied = Event()
        self.applied = []
        self.off = ()

    def applySettings(self, diff):
        self.applied.append(dict(diff))
        AccountSettings.values.update((key, value) for key, value in diff.items() if key not in self.off)
        self.onSettingsApplied(diff)


class SettingsApi(object):
    """Like izeberg's API: it shows what it saved last time, and an update from a mod comes back to its callback."""

    def __init__(self, saved=None):
        self.shown = saved
        self.callback = None
        self.onWindowOpened = Event()
        self.page = {}
        self.template = None
        self.held = set()

    def setModTemplate(self, linkage, template, callback):
        assert self.callback is None
        self.linkage, self.template, self.callback = linkage, template, callback
        if self.shown is None:
            self.shown = dict((control['varName'], control['value']) for column in ('column1', 'column2')
                              for control in template[column] if 'varName' in control)
            self.shown['enabled'] = template['enabled']
        return self.shown

    def getModSettings(self, linkage, template):
        return self.shown

    def checkKeyset(self, keys):
        return all(key in self.held for key in keys)

    def updateModSettings(self, linkage, values):
        self.shown = values
        self.callback(linkage, values)

    def open(self):
        self.page = dict(self.shown)
        self.onWindowOpened()

    def apply(self, **values):
        """An open page sends what its controls show, and does not redraw when a mod updates its values."""
        self.page.update(values)
        self.updateModSettings(self.linkage, dict(self.page))


class FovExtended(object):
    projection = type('Projection', (), {'fov': 1.0})()
    actualDefaultVerticalFov = 1.05
    horizontalFov = 95

    @staticmethod
    def clampFov(fov):
        return min(3.12, max(0.017, fov))


class SniperCamera(object):
    """The parts of the game's camera that deal with zoom, including its one shake value per zoom step.

    Like the game, every camera shares one configuration that is read only once per client start."""
    increased = True
    shared = None

    def __init__(self, zoom=2.0):
        self.saved_zoom = zoom
        self.camera = object()
        self.shown = None
        self.left = False
        self.__dynamicCfg = {}
        self._readConfigs('section')
        self.__zoom = self._cfg['zoom']

    def enable(self):
        self.shared['active'] = self.camera
        self.__zoom = self._cfg['zoom']
        self.__applyZoom(self.__zoom)

    def __applyZoom(self, zoom):
        self.shown = zoom

    def __updateZoom(self):
        zooms = self.__getZooms()
        self._cfg['zoom'] = self.__zoom = min(zooms[-1], max(zooms[0], self.__zoom))
        if self.camera is self.shared['active']:
            self.__applyZoom(self.__zoom)

    @property
    def _baseCfg(self):
        return self.shared['base']

    @property
    def _cfg(self):
        return self.shared['cfg']

    def _readBaseCfg(self, section):
        self._baseCfg['zooms'] = [2.0, 4.0, 8.0, 16.0, 25.0]

    def _readConfigs(self, section):
        if not self._baseCfg:
            self._readBaseCfg(section)
        zooms = self._baseCfg['zooms']
        if not self._cfg:
            self._cfg.update(zooms=zooms, zoom=min(max(self.saved_zoom, zooms[0]), zooms[-1]))
        self.__dynamicCfg['zoomExposure'] = [0.6, 0.5, 0.4, 0.3, 0.2]

    def __getZooms(self):
        return self._cfg['zooms'] if self.increased else self._cfg['zooms'][:3]

    def scroll(self, direction=1):
        zooms, before = self.__getZooms(), self.__zoom
        if direction < 0 and before == zooms[0]:
            self.left = True
        further = [step for step in zooms[::direction] if (step - before) * direction > 0]
        if further:
            self._cfg['zoom'] = self.__zoom = further[0]
            self.__applyZoom(self.__zoom)
        return self.__zoom

    def shake(self):
        zooms = self._cfg['zooms']
        index = zooms.index(self.__zoom) if self.__zoom in zooms else 0
        return self.__dynamicCfg['zoomExposure'][index]


class LiveSettingsApi(SettingsApi):
    """Like Aslain's menu: it reports a control while it moves, a little later, and lets a mod move another one."""

    def __init__(self, saved=None):
        super(LiveSettingsApi, self).__init__(saved)
        self.live = []
        self.waiting = []

    def registerLiveSettingsChange(self, linkage, callback):
        self.live.append(callback)

    def unregisterLiveSettingsChange(self, linkage, callback):
        self.live.remove(callback)

    def setControlValue(self, linkage, control, value):
        limits = [item['args'][:2] for column in ('column1', 'column2') for item in self.template[column]
                  if item.get('varName') == control and item.get('args')]
        self.move(**{control: min(limits[0][1], max(limits[0][0], value)) if limits else value})
        return True

    def move(self, **values):
        self.page.update(values)
        self.waiting.append(dict(self.page))
        assert len(self.waiting) < 50

    def answer(self):
        while self.waiting:
            values = self.waiting.pop(0)
            for callback in self.live:
                callback(self.linkage, values)


class GuiFlash(object):

    def __init__(self):
        self.components = {}

    def createComponent(self, alias, kind, props):
        self.components[alias] = dict(props)

    def updateComponent(self, alias, props):
        self.components[alias].update(props)

    def deleteComponent(self, alias):
        del self.components[alias]


class Clock(object):
    """BigWorld's callbacks, run by the test."""

    def __init__(self):
        self.now, self.last, self.waiting = 0.0, 0, {}

    def callback(self, delay, action):
        self.last += 1
        self.waiting[self.last] = (self.now + delay, action)
        return self.last

    def cancel(self, number):
        del self.waiting[number]

    def run(self, seconds):
        end = self.now + seconds
        while self.waiting:
            number = min(self.waiting, key=lambda number: self.waiting[number][0])
            if self.waiting[number][0] > end:
                break
            self.now, action = self.waiting.pop(number)
            action()
        self.now = end


class Chat(object):

    def __init__(self):
        self.focused, self.messages = False, []

    def isFocused(self):
        return self.focused

    def addClientMessage(self, text):
        self.messages.append(text)


class Command(Event):
    pass


class ViewModel(object):

    def __init__(self, properties=0, commands=0):
        self.values, self.names, self.sizes = [], [], [properties, commands]
        self._initialize()
        assert self.sizes == [0, 0]

    def _initialize(self):
        pass

    def _addStringProperty(self, name, value):
        self.sizes[0] -= 1
        self.names.append(name)
        self.values.append(value)

    def _addCommand(self, name):
        self.sizes[1] -= 1
        return Command()

    def _setString(self, index, value):
        assert isinstance(value, str)
        self.values[index] = value


class ViewSettings(object):

    def __init__(self, layout_id):
        self.layout_id, self.flags, self.model = layout_id, None, None


class ViewImpl(object):

    def __init__(self, settings):
        self.settings, self.window = settings, None

    def getViewModel(self):
        return self.settings.model

    def getParentWindow(self):
        return self.window


class WindowImpl(object):
    opened = []

    def __init__(self, flags, content, layer):
        self.flags, self.content, self.layer, self.focus = flags, content, layer, None
        content.window = self

    def load(self):
        for event, handler in self.content._getEvents():
            event += handler
        WindowImpl.opened.append(self)
        self._onReady()

    def destroy(self):
        WindowImpl.opened.remove(self)

    def show(self, focus):
        self.focus = focus

    def move(self, x, y):
        self.place = (x, y)


class Resource(object):

    def __init__(self, path, layouts):
        self.path, self.layouts = path, layouts

    def dyn(self, key):
        return Resource(self.path + (key,), self.layouts)

    def __call__(self):
        return self.layouts.get(self.path, -1)


class Account(object):
    """The player in the garage, who has an input handler too."""
    inputHandler = type('LobbyInputHandler', (), {})()


class Avatar(object):

    def __init__(self, sight):
        self.cursor = False
        self.inputHandler = type('AvatarInputHandler', (), {'ctrlModeName': sight, 'ctrls': {}})()

    def isForcedGuiControlMode(self):
        return self.cursor


def _control(kind):
    def create(text, varName=None, value=None, *args, **kwargs):
        control = dict(kwargs, type=kind, text=text)
        if varName:
            control.update(varName=varName, value=value, args=args)
        return control
    return create


class Game(object):
    """Replaces the game modules with fresh stubs and forgets every loaded mod module."""

    def __init__(self, settings_page=True, saved=None, linked=True, gui_flash=True, gameface=True):
        roots = ('gui', 'AvatarInputHandler', 'account_helpers', 'skeletons', 'helpers', 'PlayerEvents', 'messenger', 'BigWorld', 'Keys', 'frameworks')
        for name in [name for name in sys.modules if name.split('.')[0] in roots]:
            del sys.modules[name]
        self.log = Log()
        self.core = SettingsCore()
        self.api = (LiveSettingsApi if linked else SettingsApi)(saved)
        self.garage = Event()
        self.account = AccountSettings
        self.account.values = {'mouseArcadeSens': 0.35, 'mouseSniperSens': 0.4237, 'mouseStrategicSens': 0.4,
                               'mouseAssistAimSens': 0.35, 'mouseDeathFreecamSens': 0.5}
        module('debug_utils', LOG_NOTE=self.log.note, LOG_ERROR=self.log.error, LOG_CURRENT_EXCEPTION=self.log.exception)
        module('PlayerEvents', g_playerEvents=type('Events', (), {'onAccountShowGUI': self.garage})())
        for name in ('gui', 'gui.mods', 'AvatarInputHandler', 'AvatarInputHandler.DynamicCameras', 'account_helpers',
                     'account_helpers.settings_core', 'skeletons', 'skeletons.account_helpers'):
            module(name).__path__ = []
        sys.modules['gui.mods'].__path__ = [MODS_DIR]
        self.sniper = type('SniperCamera', (object,), dict((name, value) for name, value in SniperCamera.__dict__.items()
                                                            if name not in ('__dict__', '__weakref__')))
        self.sniper.shared = {'base': {}, 'cfg': {}, 'active': None}
        module('AvatarInputHandler.DynamicCameras.SniperCamera', SniperCamera=self.sniper)
        module('account_helpers.AccountSettings', AccountSettings=AccountSettings)
        module('account_helpers.settings_core.settings_constants', CONTROLS=type('CONTROLS', (), {
            'MOUSE_ARCADE_SENS': 'mouseArcadeSens', 'MOUSE_SNIPER_SENS': 'mouseSniperSens',
            'MOUSE_STRATEGIC_SENS': 'mouseStrategicSens', 'MOUSE_ASSIST_AIM_SENS': 'mouseAssistAimSens',
            'MOUSE_FREECAM_SENS': 'mouseDeathFreecamSens'}))
        module('skeletons.account_helpers.settings_core', ISettingsCore=object)
        module('helpers', dependency=type('dependency', (), {'instance': staticmethod(lambda _: self.core)}))
        if settings_page:
            templates = type('templates', (), dict((name, staticmethod(_control(name))) for name in (
                'createLabel', 'createCheckbox', 'createInput', 'createNumericStepper', 'createSlider', 'createHotkey')))
            module('gui.modsSettingsApi', g_modsSettingsApi=self.api, templates=templates)
        self.clock, self.chat, self.player = Clock(), Chat(), None
        self.keys = type('InputHandler', (), {'onKeyDown': Event()})()
        self.flash = GuiFlash()
        module('Keys', KEY_ESCAPE='ESC')
        self.view = type('FovExtended', (object,), {
            'clampFov': FovExtended.__dict__['clampFov'], 'actualDefaultVerticalFov': 1.05, 'horizontalFov': 95.0,
            'instance': classmethod(lambda owner: owner())})
        module('AvatarInputHandler.cameras', FovExtended=self.view)
        module('BigWorld', projection=lambda: FovExtended.projection, camera=lambda: self.sniper.shared['active'], player=lambda: self.player, callback=self.clock.callback, cancelCallback=self.clock.cancel)
        sys.modules['gui'].InputHandler = module('gui.InputHandler', g_instance=self.keys)
        module('messenger').__path__ = []
        sys.modules['messenger'].MessengerEntry = module(
            'messenger.MessengerEntry', g_instance=type('Entry', (), {'gui': self.chat})())
        if gui_flash:
            module('gui.mods.gambiter', g_guiFlash=self.flash).__path__ = []
            module('gui.mods.gambiter.flash', COMPONENT_ALIGN=type('Align', (), {'CENTER': 'center'}),
                   COMPONENT_TYPE=type('Type', (), {'LABEL': 'Label'}))

        path = ('mods', 'maksforge_mouse_and_zoom', 'views', 'SensitivityView')
        for name in ('frameworks', 'gui.impl', 'gui.Scaleform', 'gui.Scaleform.daapi', 'gui.Scaleform.daapi.view',
                     'gui.Scaleform.daapi.view.battle', 'gui.Scaleform.daapi.view.battle.shared'):
            module(name).__path__ = []
        module('gui.impl.gen', R=type('R', (), {'mods': Resource(path[:1], {path: 77} if gameface else {})})())
        module('gui.impl.pub', ViewImpl=ViewImpl, WindowImpl=WindowImpl)
        module('frameworks.wulf', ViewModel=ViewModel, ViewSettings=ViewSettings, ViewFlags=type('F', (), {'VIEW': 1}),
               WindowFlags=type('W', (), {'WINDOW': 1, 'WINDOW_FULLSCREEN': 1024}),
               WindowLayer=type('L', (), {'OVERLAY': 11}))
        WindowImpl.opened = []

        class IngameMenu(object):

            def onWindowClose(self):
                self._dispose()

            def _populate(self):
                self.populated = True

            def _dispose(self):
                self.disposed = True

            def _doLeaveArena(self):
                self.asked = True

        class LobbyMenu(object):

            def onWindowClose(self):
                self._dispose()

            def _populate(self):
                pass

            def _dispose(self):
                self.disposed = True

            def logoffClick(self):
                self.asked = 'log off'

            def quitClick(self):
                self.asked = 'quit'

        class SettingsWindow(object):

            def _populate(self):
                pass

            def _dispose(self):
                pass

        class GameInputMgr(object):

            def handleGlobalKeyEvent(self, keyCode, eventType):
                if keyCode == 27:
                    game.show_garage_menu()

        game = self
        self.menu, self.garage_menu, self.settings_window = IngameMenu, LobbyMenu, SettingsWindow
        self.garage_menus, self.garage_keys = [], GameInputMgr()
        self.untouched = [(owner, name, owner.__dict__[name]) for owner, name in (
            (IngameMenu, '_populate'), (IngameMenu, '_dispose'), (IngameMenu, '_doLeaveArena'),
            (LobbyMenu, '_populate'), (LobbyMenu, '_dispose'), (LobbyMenu, 'logoffClick'), (LobbyMenu, 'quitClick'),
            (SettingsWindow, '_populate'), (SettingsWindow, '_dispose'), (GameInputMgr, 'handleGlobalKeyEvent'))]
        module('gui.Scaleform.managers').__path__ = []
        module('gui.Scaleform.managers.GameInputMgr', GameInputMgr=GameInputMgr, _KEY_ESCAPE=27)
        module('gui.Scaleform.daapi.view.battle.shared.ingame_menu', IngameMenu=IngameMenu)
        module('gui.Scaleform.daapi.view.lobby').__path__ = []
        module('gui.Scaleform.daapi.view.lobby.LobbyMenu', LobbyMenu=LobbyMenu)
        for name in ('gui.Scaleform.daapi.view.common', 'gui.Scaleform.daapi.view.common.settings'):
            module(name).__path__ = []
        module('gui.Scaleform.daapi.view.common.settings.SettingsWindow', SettingsWindow=SettingsWindow)

    def windows(self):
        return WindowImpl.opened

    def show_garage_menu(self):
        """Like the game, it opens no second menu while one is open."""
        if not self.garage_menus or hasattr(self.garage_menus[-1], 'disposed'):
            self.garage_menus.append(self.garage_menu())
            self.garage_menus[-1]._populate()

    def press_escape_in_garage(self, arrives_after=0.03):
        """The garage hears of the key from Scaleform, some frames after BigWorld's own handlers."""
        self.press('ESC')
        self.clock.callback(arrives_after, lambda: self.garage_keys.handleGlobalKeyEvent(27, 'keyDown'))
        self.clock.run(0.5)

    def battle(self, sight='sniper'):
        self.player = Avatar(sight)

    def press(self, key):
        self.api.held.add(key)
        self.keys.onKeyDown(type('KeyEvent', (), {'key': key})())

    def release(self, key):
        self.api.held.discard(key)
