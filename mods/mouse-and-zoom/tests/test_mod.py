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
            if self.game.api.template:
                self.game.api.open()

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

    def controls(self, kind):
        template = self.game.api.template
        return dict((control['varName'], control) for control in template['column1'] + template['column2'] if control['type'] == kind)

    def test_every_view_has_a_bar_and_a_typed_number_with_the_games_range(self):
        self.start()
        numbers, bars = self.controls('createNumericStepper'), self.controls('createSlider')
        ranges = {'arcade': 1.5, 'sniper': 1.5, 'strategic': 3.0, 'trajectory': 3.0, 'freecam': 3.0}
        self.assertEqual(dict((name, control['args']) for name, control in numbers.items()),
                         dict((name, (0.01, highest, 0.01)) for name, highest in ranges.items()))
        self.assertEqual(dict((name, control['args']) for name, control in bars.items()),
                         dict((name + 'Bar', (0.01, highest, 0.01)) for name, highest in ranges.items()))
        self.assertTrue(all(control['manual'] for control in numbers.values()))

    def test_moving_the_bar_sets_the_value(self):
        self.start()
        self.game.api.apply(arcadeBar=0.5)
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.5}])
        self.assertEqual((self.game.api.shown['arcade'], self.game.api.shown['arcadeBar']), (0.5, 0.5))

    def test_the_typed_number_counts_when_both_changed(self):
        self.start()
        self.game.api.apply(arcade=0.27, arcadeBar=0.5)
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.27}])

    def test_the_control_left_alone_does_not_undo_the_other(self):
        self.start()
        self.game.api.apply(arcade=0.27)
        self.game.api.apply(customZoom=True)
        self.game.api.apply(sniperBar=0.9)
        self.game.api.apply(arcadeBar=0.6)
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.27}, {'mouseSniperSens': 0.9}, {'mouseArcadeSens': 0.6}])

    def test_bar_can_go_back_to_where_it_was_after_the_page_is_opened_again(self):
        self.start()
        self.game.api.apply(arcade=0.27)
        self.game.api.open()
        self.game.api.apply(arcadeBar=0.35)
        self.assertEqual(self.game.account.values['mouseArcadeSens'], 0.35)

    def test_value_past_the_games_range_is_held_at_its_end(self):
        self.start()
        self.game.api.apply(arcade=9.0)
        self.assertEqual(self.game.account.values['mouseArcadeSens'], 1.5)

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


class LinkTest(ModTest):

    def pair(self, name='arcade'):
        return self.game.api.page[name], self.game.api.page[name + 'Bar']

    def test_number_follows_the_bar_and_the_bar_follows_the_number(self):
        self.start()
        self.game.api.move(arcadeBar=0.5)
        self.game.api.answer()
        self.assertEqual(self.pair(), (0.5, 0.5))
        self.game.api.move(arcade=0.27)
        self.game.api.answer()
        self.assertEqual((self.pair(), self.pair('sniper')), ((0.27, 0.27), (0.42, 0.42)))
        self.assertEqual((self.game.core.applied, self.game.log.exceptions), ([], 0))

    def test_fast_drag_ends_with_both_at_the_last_place(self):
        self.start()
        for step in range(36, 60):
            self.game.api.move(sniperBar=step / 100.0)
        self.game.api.answer()
        self.assertEqual(self.pair('sniper'), (0.59, 0.59))

    def test_going_back_to_an_earlier_value_later_still_moves_the_other(self):
        self.start()
        pairs = importlib.import_module('gui.mods.maksforge_mouse_and_zoom.pairs')
        self.game.api.move(arcadeBar=0.5)
        self.game.api.answer()
        self.game.api.move(arcadeBar=0.6)
        self.game.api.answer()
        later = pairs.time.time() + 5
        pairs.time = type('Clock', (), {'time': staticmethod(lambda: later)})
        self.game.api.move(arcade=0.5)
        self.game.api.answer()
        self.assertEqual(self.pair(), (0.5, 0.5))

    def test_applying_sets_the_linked_value_once(self):
        self.start()
        self.game.api.move(arcadeBar=0.5)
        self.game.api.answer()
        self.game.api.apply()
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.5}])

    def test_page_that_cannot_link_them_shows_only_the_number(self):
        self.start(linked=False)
        template = self.game.api.template
        kinds = [control['type'] for control in template['column1'] + template['column2']]
        self.assertEqual((kinds.count('createNumericStepper'), kinds.count('createSlider')), (5, 0))
        self.game.api.apply(arcade=0.27)
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.27}])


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

    def test_fini_after_the_garage_leaves_the_page_api(self):
        self.start()
        self.mod.fini()
        self.assertEqual((self.game.api.onWindowOpened.handlers, self.game.api.live, self.game.log.exceptions), ([], [], 0))


if __name__ == '__main__':
    unittest.main()
