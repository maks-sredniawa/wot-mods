import json

from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE
from frameworks.wulf import ViewModel
from gui.impl.pub.view_component import ViewComponent
from openwg_gameface import gf_mod_inject

from gui.mods.maksforge_battle_profit.results import LOG_PREFIX

ASSETS = 'coui://gui/gameface/mods/maksforge_battle_profit/'


class _Model(ViewModel):
    __slots__ = ('onShown', 'onDone', 'onJsLog')
    PAGE = None

    def __init__(self, properties=2, commands=3):
        super(_Model, self).__init__(properties=properties, commands=commands)

    def getContent(self):
        return self._getString(0)

    def setContent(self, value):
        self._setString(0, value)

    def _initialize(self):
        super(_Model, self)._initialize()
        self._addStringProperty('content', '')
        self.onShown = self._addCommand('onShown')
        self.onDone = self._addCommand('onDone')
        self.onJsLog = self._addCommand('onJsLog')
        assets = '%s%s/%s' % (ASSETS, self.PAGE, self.PAGE)
        gf_mod_inject(self, 'maksforge_battle_profit.' + self.PAGE, styles=[assets + '.css'], modules=[assets + '.js'])


class PopupModel(_Model):
    __slots__ = ()
    PAGE = 'ProfitToastView'


class ResultsModel(_Model):
    __slots__ = ()
    PAGE = 'ResultsProfitView'


class _View(ViewComponent):
    MODEL = None

    def __init__(self, layoutID):
        super(_View, self).__init__(layoutID=layoutID, model=self.MODEL)

    @property
    def viewModel(self):
        return super(_View, self).getViewModel()

    def show(self, content):
        with self.viewModel.transaction() as model:
            model.setContent(content)

    def _getEvents(self):
        return ((self.viewModel.onJsLog, self.__onJsLog),)

    def __onJsLog(self, args=None):
        args = args or {}
        message = '%s [JS] %s' % (LOG_PREFIX, args.get('msg', ''))
        if args.get('level') == 'error':
            LOG_ERROR(message)
        else:
            LOG_NOTE(message)


class PopupView(_View):
    MODEL = PopupModel

    def __init__(self, layoutID, popups):
        super(PopupView, self).__init__(layoutID)
        self.__popups = popups

    def _onLoading(self, *args, **kwargs):
        super(PopupView, self)._onLoading(*args, **kwargs)
        try:
            self.__popups.attach(self)
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def _finalize(self):
        try:
            self.__popups.detach(self)
        except Exception:
            LOG_CURRENT_EXCEPTION()
        super(PopupView, self)._finalize()

    def _getEvents(self):
        return super(PopupView, self)._getEvents() + (
            (self.viewModel.onShown, self.__onShown),
            (self.viewModel.onDone, self.__onDone))

    def __onShown(self, args=None):
        try:
            self.__popups.on_shown((args or {}).get('id'))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onDone(self, args=None):
        try:
            self.__popups.on_done((args or {}).get('id'))
        except Exception:
            LOG_CURRENT_EXCEPTION()


class ResultsView(_View):
    MODEL = ResultsModel

    def __init__(self, layoutID, summary, on_shown):
        super(ResultsView, self).__init__(layoutID)
        self.__summary = summary
        self.__on_shown = on_shown

    def _onLoading(self, *args, **kwargs):
        super(ResultsView, self)._onLoading(*args, **kwargs)
        try:
            self.show(json.dumps(self.__summary))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def _getEvents(self):
        return super(ResultsView, self)._getEvents() + ((self.viewModel.onShown, self.__onShown),)

    def __onShown(self, args=None):
        try:
            self.__on_shown()
        except Exception:
            LOG_CURRENT_EXCEPTION()
