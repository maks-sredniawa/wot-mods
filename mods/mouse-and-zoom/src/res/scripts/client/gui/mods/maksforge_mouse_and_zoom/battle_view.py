from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE
from frameworks.wulf import ViewFlags, ViewModel, ViewSettings, WindowFlags, WindowLayer
from gui.impl.pub import ViewImpl, WindowImpl

from gui.mods.maksforge_mouse_and_zoom.zoom import LOG_PREFIX


class SensitivityModel(ViewModel):
    __slots__ = ('onSet', 'onZoom', 'onPlace', 'onJsLog')

    def __init__(self, properties=1, commands=4):
        super(SensitivityModel, self).__init__(properties=properties, commands=commands)

    def setContent(self, value):
        self._setString(0, value)

    def _initialize(self):
        super(SensitivityModel, self)._initialize()
        self._addStringProperty('content', '{}')
        self.onSet = self._addCommand('onSet')
        self.onZoom = self._addCommand('onZoom')
        self.onPlace = self._addCommand('onPlace')
        self.onJsLog = self._addCommand('onJsLog')


class SensitivityView(ViewImpl):

    def __init__(self, layout_id, content, on_set, on_zoom, on_failure):
        settings = ViewSettings(layout_id)
        settings.flags = ViewFlags.VIEW
        settings.model = SensitivityModel()
        settings.model.setContent(content)
        super(SensitivityView, self).__init__(settings)
        self.__on_set = on_set
        self.__on_zoom = on_zoom
        self.__on_failure = on_failure
        self.is_placed = False

    def _getEvents(self):
        model = self.getViewModel()
        return ((model.onSet, self.__onSet), (model.onZoom, self.__onZoom), (model.onPlace, self.__onPlace), (model.onJsLog, self.__onJsLog))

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

    def __onPlace(self, args=None):
        try:
            self.getParentWindow().move(int(args['x']), int(args['y']))
            self.is_placed = True
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onJsLog(self, args=None):
        args = args or {}
        write = LOG_ERROR if args.get('level') == 'error' else LOG_NOTE
        write('%s [JS] %s' % (LOG_PREFIX, args.get('msg', '')))
        if args.get('level') == 'error':
            self.__on_failure()


class SensitivityWindow(WindowImpl):

    def __init__(self, layout_id, content, on_set, on_zoom, on_failure):
        super(SensitivityWindow, self).__init__(
            WindowFlags.WINDOW, layer=WindowLayer.OVERLAY,
            content=SensitivityView(layout_id, content, on_set, on_zoom, on_failure))

    def _onReady(self):
        self.show(False)
