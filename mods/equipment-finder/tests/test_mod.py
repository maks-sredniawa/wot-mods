"""Runs the mod against stubbed game modules (Python 2.7 or 3)."""
import importlib
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import game_stubs
from game_stubs import Tank

CONFIG_PATH = os.path.join('mods', 'configs', 'maksforge.equipment_finder', 'config.json')
RAMMER, VENTS, OPTICS, OPTICS_LEVEL_2 = 249, 505, 761, 1017


class ModTest(unittest.TestCase):

    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp)

    def start(self, config=None, tanks=(), current=None, depot=None, **game):
        self.game = game_stubs.Game(**game)
        self.game.items.tanks = list(tanks)
        self.game.items.depot = depot or {}
        self.game.current.item = current
        if config is not None:
            os.makedirs(os.path.dirname(CONFIG_PATH))
            with open(CONFIG_PATH, 'w') as f:
                f.write(config if isinstance(config, str) else json.dumps(config))
        self.mod = importlib.import_module('gui.mods.mod_maksforge_equipment_finder')
        self.mod.init()

    def shown(self, view):
        return dict((int(device), names) for device, names in json.loads(view.viewModel.getTanks()).items())


class OtherTanksTest(ModTest):

    def test_names_the_other_tanks_sorted_when_the_depot_has_none(self):
        current = Tank(1, 'T110E5')
        self.start(tanks=[current, Tank(2, 'Kolczatka', [RAMMER, VENTS]), Tank(3, 'HWK 40', [RAMMER])], current=current)
        self.assertEqual(self.shown(self.game.open_garage()), {RAMMER: ['HWK 40', 'Kolczatka'], VENTS: ['Kolczatka']})
        self.assertEqual(self.game.log.exceptions, 0)

    def test_counts_every_loadout_and_each_tank_once(self):
        self.start(tanks=[Tank(2, 'Kolczatka', [RAMMER, None], [RAMMER, OPTICS])])
        self.assertEqual(self.shown(self.game.open_garage()), {RAMMER: ['Kolczatka'], OPTICS: ['Kolczatka']})

    def test_levels_of_experimental_equipment_are_separate(self):
        self.start(tanks=[Tank(2, 'Kolczatka', [OPTICS]), Tank(3, 'HWK 40', [OPTICS_LEVEL_2])])
        self.assertEqual(self.shown(self.game.open_garage()), {OPTICS: ['Kolczatka'], OPTICS_LEVEL_2: ['HWK 40']})

    def test_leaves_out_what_the_depot_still_has(self):
        self.start(tanks=[Tank(2, 'Kolczatka', [RAMMER, VENTS])], depot={RAMMER: 1})
        self.assertEqual(self.shown(self.game.open_garage()), {VENTS: ['Kolczatka']})

    def test_config_can_show_it_with_pieces_in_the_depot_too(self):
        self.start({'only_when_depot_is_empty': False}, tanks=[Tank(2, 'Kolczatka', [RAMMER])], depot={RAMMER: 1})
        self.assertEqual(self.shown(self.game.open_garage()), {RAMMER: ['Kolczatka']})

    def test_leaves_out_what_the_equipped_tank_carries_in_any_loadout(self):
        current = Tank(1, 'T110E5', [VENTS], [RAMMER])
        self.start(tanks=[current, Tank(2, 'Kolczatka', [RAMMER, VENTS, OPTICS])], current=current)
        self.assertEqual(self.shown(self.game.open_garage()), {OPTICS: ['Kolczatka']})

    def test_follows_changes_of_the_inventory_and_of_the_selected_tank(self):
        first, second = Tank(1, 'T110E5', [RAMMER]), Tank(2, 'Kolczatka', [VENTS])
        self.start(tanks=[first, second], current=first)
        view = self.game.open_garage()
        self.assertEqual(self.shown(view), {VENTS: ['Kolczatka']})
        self.game.current.item = second
        self.game.current.onChanged()
        self.assertEqual(self.shown(view), {RAMMER: ['T110E5']})
        self.game.items.tanks = [Tank(1, 'T110E5'), second]
        self.game.synced(1, {})
        self.assertEqual(self.shown(view), {})

    def test_tanks_are_looked_through_only_while_cards_are_on_screen(self):
        self.start(tanks=[Tank(2, 'Kolczatka', [RAMMER])])
        view = self.game.open_garage(cards=False)
        self.game.synced(1, {})
        self.assertEqual(self.shown(view), {})
        view.viewModel.onCards({'shown': True})
        self.assertEqual(self.shown(view), {RAMMER: ['Kolczatka']})
        view.viewModel.onCards({'shown': False})
        self.game.items.tanks = []
        self.game.synced(1, {})
        self.assertEqual(self.shown(view), {RAMMER: ['Kolczatka']})

    def test_closed_garage_stops_listening(self):
        self.start()
        self.game.open_garage().destroy()
        self.assertEqual((self.game.synced.handlers, self.game.current.onChanged.handlers), ([], []))


class InstallTest(ModTest):

    def test_first_start_writes_default_config(self):
        self.start()
        with open(CONFIG_PATH) as f:
            self.assertEqual(json.load(f), {'enabled': True, 'only_when_depot_is_empty': True})

    def test_second_start_does_not_register_twice(self):
        self.start()
        self.mod.init()
        self.assertEqual((list(self.game.presenters), self.game.log.exceptions), ([game_stubs.LAYOUT_ID], 0))

    def test_stays_off_when_disabled(self):
        self.start({'enabled': False})
        self.assertEqual(self.game.presenters, {})

    def test_stays_off_without_gameface(self):
        self.start(gameface=False)
        self.assertEqual((self.game.presenters, len(self.game.log.errors)), ({}, 1))

    def test_stays_off_when_the_game_did_not_register_the_view(self):
        self.start(registered=False)
        self.assertEqual((self.game.presenters, len(self.game.log.errors)), ({}, 1))

    def test_a_failure_leaves_the_garage_working(self):
        self.start()
        self.game.items.getVehicles = None
        self.assertEqual(self.shown(self.game.open_garage()), {})
        self.assertEqual(self.game.log.exceptions, 1)

    def test_page_messages_reach_the_log(self):
        self.start()
        view = self.game.open_garage()
        view.viewModel.onJsLog({'level': 'info', 'msg': 'ready'})
        view.viewModel.onJsLog({'level': 'error', 'msg': 'broken'})
        self.assertEqual(self.game.log.notes, ['[maksforge.equipment_finder] [JS] ready'])
        self.assertEqual(self.game.log.errors, ['[maksforge.equipment_finder] [JS] broken'])


if __name__ == '__main__':
    unittest.main()
