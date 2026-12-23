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

CONFIG_PATH = os.path.join('mods', 'configs', 'maksforge.mouse_and_zoom', 'config.json')
GAME_ZOOMS = [2, 4, 8, 16, 25]


class ModTest(unittest.TestCase):

    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)
        self.mod = None

    def tearDown(self):
        if self.mod:
            self.mod.fini()
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp)

    def start(self, config=None, garage=True, **game):
        self.game = game_stubs.Game(**game)
        if config is not None:
            os.makedirs(os.path.dirname(CONFIG_PATH))
            with open(CONFIG_PATH, 'w') as f:
                json.dump(config, f)
        self.mod = importlib.import_module('gui.mods.mod_maksforge_mouse_and_zoom')
        self.mod.init()
        if garage:
            self.game.garage({})

    def config(self):
        with open(CONFIG_PATH) as f:
            return json.load(f)

    def scrolled(self, camera):
        steps = [camera._cfg['zoom']]
        while camera.scroll() != steps[-1]:
            steps.append(camera._cfg['zoom'])
        return steps


class SensitivityTest(ModTest):

    def test_page_shows_the_games_values_at_two_decimals(self):
        self.start()
        shown = self.game.api.shown
        self.assertEqual([shown[name] for name in ('arcade', 'sniper', 'strategic', 'trajectory', 'freecam')],
                         [0.35, 0.42, 0.4, 0.35, 0.5])
        self.assertEqual(self.game.log.exceptions, 0)

    def test_fields_take_typed_numbers_in_hundredths(self):
        self.start()
        fields = [control for control in self.game.api.template['column1'] if control['type'] == 'createNumericStepper']
        self.assertEqual([(field['args'], field['manual']) for field in fields], [((0.01, 5.0, 0.01), True)] * 5)

    def test_typed_value_is_set_in_the_game_and_only_that_one(self):
        self.start()
        self.game.api.apply(arcade=0.27)
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.27}])
        self.assertEqual(self.game.account.values['mouseArcadeSens'], 0.27)
        self.assertEqual(self.game.account.values['mouseSniperSens'], 0.4237)

    def test_float_noise_from_the_page_is_rounded(self):
        self.start()
        self.game.api.apply(arcade=0.27000000000000002, sniper=0.41999999)
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.27}])

    def test_view_that_is_switched_off_in_the_game_still_keeps_the_value(self):
        self.start()
        self.game.core.off = ('mouseAssistAimSens',)
        self.game.api.apply(trajectory=0.61)
        self.assertEqual(self.game.account.values['mouseAssistAimSens'], 0.61)

    def test_change_in_the_games_own_settings_reaches_the_page(self):
        self.start()
        self.game.core.applySettings({'mouseSniperSens': 0.9})
        self.assertEqual(self.game.api.shown['sniper'], 0.9)
        self.assertEqual(self.game.core.applied, [{'mouseSniperSens': 0.9}])

    def test_the_games_values_win_over_what_the_page_saved_last_time(self):
        saved = {'enabled': True, 'arcade': 3.0, 'sniper': 3.0, 'strategic': 3.0, 'trajectory': 3.0, 'freecam': 3.0,
                 'customZoom': True, 'zoomSteps': '3, 6'}
        self.start(saved=saved)
        self.assertEqual((self.game.api.shown['arcade'], self.game.api.shown['customZoom']), (0.35, False))
        self.assertEqual((self.game.core.applied, self.game.account.values['mouseArcadeSens']), ([], 0.35))

    def test_another_account_shows_its_own_values(self):
        self.start()
        self.game.account.values['mouseArcadeSens'] = 0.8
        self.game.garage({})
        self.assertEqual(self.game.api.shown['arcade'], 0.8)
        self.assertEqual(self.game.core.applied, [])


class ZoomTest(ModTest):

    def test_game_zoom_is_untouched_until_switched_on(self):
        self.start()
        camera = self.game.sniper()
        self.assertEqual((self.scrolled(camera), camera.shake()), (GAME_ZOOMS, 0.2))

    def test_own_steps_replace_the_games_from_the_next_battle(self):
        self.start()
        self.game.api.apply(customZoom=True, zoomSteps='10, 2.5; x25 100')
        self.assertEqual(self.scrolled(self.game.sniper()), [2.5, 10, 25, 100])
        self.assertEqual(self.config()['zoom_steps'], [2.5, 10, 25, 100])

    def test_every_step_has_a_shake_value_even_past_the_games_five(self):
        self.start({'custom_zoom': True, 'zoom_steps': [1, 2, 3, 4, 8, 16, 25, 50, 100]})
        camera = self.game.sniper(1)
        values = [camera.shake()]
        while camera.scroll() != 100:
            values.append(camera.shake())
        values.append(camera.shake())
        self.assertEqual(len(values), 9)
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertEqual((values[0], values[3], values[-1]), (0.6, 0.5, 0.2))

    def test_all_steps_work_without_the_games_x16_and_x25_option(self):
        self.start({'custom_zoom': True, 'zoom_steps': [2, 4, 6, 8, 10]})
        camera = self.game.sniper()
        camera.increased = False
        self.assertEqual(self.scrolled(camera), [2, 4, 6, 8, 10])

    def test_remembered_zoom_moves_to_the_nearest_own_step(self):
        self.start({'custom_zoom': True, 'zoom_steps': [3, 10, 20]})
        self.assertEqual(self.game.sniper(8.0)._cfg['zoom'], 10)

    def test_unreadable_steps_are_changed_back(self):
        self.start({'custom_zoom': True, 'zoom_steps': [3, 10]})
        for text in ('', 'abc', '0.5, 2', '2, 101', 'nan', 'inf', ', '.join(str(step) for step in range(1, 22))):
            self.game.api.apply(zoomSteps=text)
            self.assertEqual(self.game.api.shown['zoomSteps'], '3, 10')
        self.assertEqual(self.config()['zoom_steps'], [3, 10])
        self.assertEqual(self.game.log.exceptions, 0)

    def test_broken_steps_in_the_config_leave_the_games_zoom(self):
        self.start({'custom_zoom': True, 'zoom_steps': 'many'})
        self.assertEqual(self.scrolled(self.game.sniper()), GAME_ZOOMS)

    def test_switching_the_mod_off_gives_the_games_zoom_back(self):
        self.start({'custom_zoom': True, 'zoom_steps': [3, 10]})
        self.game.api.apply(enabled=False)
        self.assertEqual(self.scrolled(self.game.sniper()), GAME_ZOOMS)


class InstallTest(ModTest):

    def test_first_start_writes_default_config(self):
        self.start()
        self.assertEqual(self.config(), {'enabled': True, 'custom_zoom': False, 'zoom_steps': GAME_ZOOMS})

    def test_nothing_is_read_before_the_garage(self):
        self.start(garage=False)
        self.assertIsNone(self.game.api.template)
        self.game.core.applySettings({'mouseSniperSens': 0.9})
        self.assertEqual(self.game.log.exceptions, 0)

    def test_zoom_from_the_config_works_without_the_settings_page(self):
        self.start({'custom_zoom': True, 'zoom_steps': [3, 10]}, settings_page=False)
        self.assertEqual(self.scrolled(self.game.sniper()), [3, 10])
        self.assertEqual(len(self.game.log.errors), 1)

    def test_fini_restores_the_game(self):
        self.start(garage=False)
        patched = dict(self.game.sniper.__dict__)
        self.mod.init()
        self.assertEqual(dict(self.game.sniper.__dict__), patched)
        self.mod.fini()
        for name in ('_readBaseCfg', '_readConfigs', '_SniperCamera__getZooms'):
            self.assertIs(self.game.sniper.__dict__[name], game_stubs.SniperCamera.__dict__[name])
        self.assertEqual((self.game.garage.handlers, self.game.core.onSettingsApplied.handlers), ([], []))


if __name__ == '__main__':
    unittest.main()
