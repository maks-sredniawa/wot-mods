from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE
from frameworks.wulf import ViewFlags, ViewModel, ViewSettings, WindowFlags, WindowLayer
from gui.impl.pub import ViewImpl, WindowImpl

from gui.mods.maksforge_mouse_and_zoom.zoom import LOG_PREFIX


class SensitivityModel(ViewModel):
    __slots__ = ('onSet', 'onZoom', 'onJsLog')

    def __init__(self, properties=1, commands=3):
        super(SensitivityModel, self).__init__(properties=properties, commands=commands)

    def setContent(self, value):
        self._setString(0, value)

    def _initialize(self):
        super(SensitivityModel, self)._initialize()
        self._addStringProperty('content', '{}')
        self.onSet = self._addCommand('onSet')
        self.onZoom = self._addCommand('onZoom')
        self.onJsLog = self._addCommand('onJsLog')


class SensitivityView(ViewImpl):

    def __init__(self, layout_id, content, on_set, on_zoom):
        settings = ViewSettings(layout_id)
        settings.flags = ViewFlags.VIEW
        settings.model = SensitivityModel()
        settings.model.setContent(content)
        super(SensitivityView, self).__init__(settings)
        self.__on_set = on_set
        self.__on_zoom = on_zoom

    def _getEvents(self):
        model = self.getViewModel()
        return ((model.onSet, self.__onSet), (model.onZoom, self.__onZoom), (model.onJsLog, self.__onJsLog))

    def __onSet(self, args=None):
        try:
            self.__on_set(args['name'], args['value'])
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onZoom(self, args=None):
        try:
            self.__on_zoom(bool(args['on']), str(args['steps']))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onJsLog(self, args=None):
        args = args or {}
        write = LOG_ERROR if args.get('level') == 'error' else LOG_NOTE
        write('%s [JS] %s' % (LOG_PREFIX, args.get('msg', '')))


class SensitivityWindow(WindowImpl):

    def __init__(self, layout_id, content, on_set, on_zoom):
        super(SensitivityWindow, self).__init__(
            WindowFlags.WINDOW | WindowFlags.WINDOW_FULLSCREEN, layer=WindowLayer.OVERLAY,
            content=SensitivityView(layout_id, content, on_set, on_zoom))

    def _onReady(self):
        self.show(False)
