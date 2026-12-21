from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE
from frameworks.wulf import ViewModel
from gui.impl.pub.view_component import ViewComponent
from openwg_gameface import gf_mod_inject

from gui.mods.maksforge_battle_profit import toast

MODEL_NAME = 'maksforge_battle_profit.ProfitToastView'
ASSETS = 'coui://gui/gameface/mods/maksforge_battle_profit/ProfitToastView/ProfitToastView'


class ProfitToastModel(ViewModel):
    __slots__ = ('onShown', 'onDone', 'onJsLog')

    def __init__(self, properties=2, commands=3):
        super(ProfitToastModel, self).__init__(properties=properties, commands=commands)

    def getContent(self):
        return self._getString(0)

    def setContent(self, value):
        self._setString(0, value)

    def _initialize(self):
        super(ProfitToastModel, self)._initialize()
        self._addStringProperty('content', '')
        self.onShown = self._addCommand('onShown')
        self.onDone = self._addCommand('onDone')
        self.onJsLog = self._addCommand('onJsLog')
        gf_mod_inject(self, MODEL_NAME, styles=[ASSETS + '.css'], modules=[ASSETS + '.js'])


class ProfitToastView(ViewComponent):

    def __init__(self, layoutID):
        super(ProfitToastView, self).__init__(layoutID=layoutID, model=ProfitToastModel)

    @property
    def viewModel(self):
        return super(ProfitToastView, self).getViewModel()

    def show(self, content):
        with self.viewModel.transaction() as model:
            model.setContent(content)

    def _onLoading(self, *args, **kwargs):
        super(ProfitToastView, self)._onLoading(*args, **kwargs)
        try:
            toast.attach(self)
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def _finalize(self):
        try:
            toast.detach(self)
        except Exception:
            LOG_CURRENT_EXCEPTION()
        super(ProfitToastView, self)._finalize()

    def _getEvents(self):
        return ((self.viewModel.onShown, self.__onShown),
                (self.viewModel.onDone, self.__onDone),
                (self.viewModel.onJsLog, self.__onJsLog))

    def __onShown(self, args=None):
        try:
            toast.on_shown((args or {}).get('id'))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onDone(self, args=None):
        try:
            toast.on_done((args or {}).get('id'))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onJsLog(self, args=None):
        args = args or {}
        message = '%s [JS] %s' % (toast.LOG_PREFIX, args.get('msg', ''))
        if args.get('level') == 'error':
            LOG_ERROR(message)
        else:
            LOG_NOTE(message)
