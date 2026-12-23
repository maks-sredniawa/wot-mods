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

    def setModTemplate(self, linkage, template, callback):
        assert self.callback is None
        self.linkage, self.template, self.callback = linkage, template, callback
        if self.shown is None:
            self.shown = dict((control['varName'], control['value']) for column in ('column1', 'column2')
                              for control in template[column] if 'varName' in control)
            self.shown['enabled'] = template['enabled']
        return self.shown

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


class SniperCamera(object):
    """The parts of the game's camera that deal with zoom, including its one shake value per zoom step."""
    increased = True

    def __init__(self, zoom=2.0):
        self.saved_zoom = zoom
        self._baseCfg, self._cfg = {}, {}
        self.__dynamicCfg = {}
        self._readConfigs('section')

    def _readBaseCfg(self, section):
        self._baseCfg['zooms'] = [2.0, 4.0, 8.0, 16.0, 25.0]

    def _readConfigs(self, section):
        self._readBaseCfg(section)
        zooms = self._baseCfg['zooms']
        self._cfg = {'zooms': zooms, 'zoom': min(max(self.saved_zoom, zooms[0]), zooms[-1])}
        self.__dynamicCfg['zoomExposure'] = [0.6, 0.5, 0.4, 0.3, 0.2]

    def __getZooms(self):
        return self._cfg['zooms'] if self.increased else self._cfg['zooms'][:3]

    def scroll(self):
        higher = [step for step in self.__getZooms() if step > self._cfg['zoom']]
        if higher:
            self._cfg['zoom'] = higher[0]
        return self._cfg['zoom']

    def shake(self):
        zooms = self._cfg['zooms']
        index = zooms.index(self._cfg['zoom']) if self._cfg['zoom'] in zooms else 0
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
        self.move(**{control: value})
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


def _control(kind):
    def create(text, varName=None, value=None, *args, **kwargs):
        control = dict(kwargs, type=kind, text=text)
        if varName:
            control.update(varName=varName, value=value, args=args)
        return control
    return create


class Game(object):
    """Replaces the game modules with fresh stubs and forgets every loaded mod module."""

    def __init__(self, settings_page=True, saved=None, linked=True):
        roots = ('gui', 'AvatarInputHandler', 'account_helpers', 'skeletons', 'helpers', 'PlayerEvents')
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
                'createLabel', 'createCheckbox', 'createInput', 'createNumericStepper', 'createSlider')))
            module('gui.modsSettingsApi', g_modsSettingsApi=self.api, templates=templates)
