import json

from CurrentVehicle import g_currentVehicle
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE
from frameworks.wulf import ViewModel
from gui.impl.pub.view_component import ViewComponent
from openwg_gameface import gf_mod_inject

from gui.mods.maksforge_equipment_finder import tanks
from gui.mods.maksforge_equipment_finder.screen import LOG_PREFIX

MODEL_NAME = 'maksforge_equipment_finder.OtherTanksView'
ASSETS = 'coui://gui/gameface/mods/maksforge_equipment_finder/OtherTanksView/OtherTanksView'


class OtherTanksModel(ViewModel):
    __slots__ = ('onCards', 'onJsLog')

    def __init__(self, properties=2, commands=2):
        super(OtherTanksModel, self).__init__(properties=properties, commands=commands)

    def getTanks(self):
        return self._getString(0)

    def setTanks(self, value):
        self._setString(0, value)

    def _initialize(self):
        super(OtherTanksModel, self)._initialize()
        self._addStringProperty('tanks', '{}')
        self.onCards = self._addCommand('onCards')
        self.onJsLog = self._addCommand('onJsLog')
        gf_mod_inject(self, MODEL_NAME, styles=[ASSETS + '.css'], modules=[ASSETS + '.js'])


class OtherTanksView(ViewComponent):

    def __init__(self, layoutID, settings):
        super(OtherTanksView, self).__init__(layoutID=layoutID, model=OtherTanksModel)
        self.__settings = settings
        self.__cardsShown = False

    @property
    def viewModel(self):
        return super(OtherTanksView, self).getViewModel()

    def _getEvents(self):
        return ((self.viewModel.onCards, self.__onCards),
                (self.viewModel.onJsLog, self.__onJsLog),
                (tanks.items_cache().onSyncCompleted, self.__refresh),
                (g_currentVehicle.onChanged, self.__refresh))

    def __onCards(self, args=None):
        self.__cardsShown = bool((args or {}).get('shown'))
        self.__refresh()

    def __refresh(self, *_):
        if not self.__cardsShown:
            return
        try:
            content = json.dumps(tanks.by_device(self.__settings['only_when_depot_is_empty']), sort_keys=True)
            if content != self.viewModel.getTanks():
                with self.viewModel.transaction() as model:
                    model.setTanks(content)
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def __onJsLog(self, args=None):
        args = args or {}
        message = '%s [JS] %s' % (LOG_PREFIX, args.get('msg', ''))
        if args.get('level') == 'error':
            LOG_ERROR(message)
        else:
            LOG_NOTE(message)
