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

    def look_at(self, camera, step):
        camera._cfg['zoom'] = step
        camera.enable()

    def fight_with(self, **cameras):
        self.game.battle()
        self.game.player.inputHandler.ctrls = dict((name, type('Sight', (), {'camera': camera})()) for name, camera in cameras.items())

    def scrolled(self, camera):
        self.look_at(camera, camera._cfg['zooms'][0])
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

    def test_every_number_names_its_sight(self):
        self.start()
        labels = dict((name, control['text']) for name, control in self.controls('createNumericStepper').items())
        for name, control in self.controls('createSlider').items():
            self.assertIn(control['text'], labels[name[:-len('Bar')]])

    def test_every_view_has_a_bar_and_a_typed_number_with_the_games_range(self):
        self.start()
        numbers, bars = self.controls('createNumericStepper'), self.controls('createSlider')
        ranges = {'arcade': 1.5, 'sniper': 1.5, 'strategic': 10.0, 'trajectory': 10.0, 'freecam': 3.0}
        self.assertEqual(dict((name, control['args']) for name, control in numbers.items()),
                         dict((name, (0.01, 10.0, 0.01)) for name in ranges))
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

    def test_number_may_pass_the_games_bar_but_ends_at_ten(self):
        self.start()
        self.game.api.apply(arcade=9.0)
        self.assertEqual(self.game.account.values['mouseArcadeSens'], 9.0)
        self.game.api.apply(arcade=99.0)
        self.assertEqual(self.game.account.values['mouseArcadeSens'], 10.0)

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

    def test_number_past_the_end_of_the_bar_is_not_pulled_back(self):
        self.start()
        self.game.api.move(freecam=4.5)
        self.game.api.answer()
        self.assertEqual(self.pair('freecam'), (4.5, 3.0))
        self.game.api.apply()
        self.assertEqual(self.game.core.applied, [{'mouseDeathFreecamSens': 4.5}])
        self.game.api.open()
        self.game.api.move(sniperBar=0.5)
        self.game.api.answer()
        self.game.api.apply()
        self.assertEqual((self.game.core.applied[1:], self.pair('freecam')), ([{'mouseSniperSens': 0.5}], (4.5, 3.0)))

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


class BattleKeysTest(ModTest):

    def fight(self, sight='sniper', **game):
        self.start(**game)
        self.game.api.apply(raiseKey=['UP'], lowerKey=['DOWN'])
        self.game.battle(sight)

    def tap(self, key):
        self.game.press(key)
        self.game.release(key)
        self.game.clock.run(0.5)

    def value(self, name='mouseSniperSens'):
        return self.game.account.values[name]

    def text(self):
        label = self.game.flash.components.get('maksforgeMouseAndZoom', {'visible': False})
        return label['text'] if label['visible'] else None

    def test_key_boxes_sit_under_their_names(self):
        self.start()
        boxes = [control for control in self.game.api.template['column2'] if control['type'] == 'createHotkey']
        self.assertEqual([(box['varName'], box['value'], box['float']) for box in boxes],
                         [('raiseKey', [], 'below'), ('lowerKey', [], 'below')])

    def test_a_tap_changes_the_sight_in_use_by_one_hundredth(self):
        for sight, name, before in (('sniper', 'mouseSniperSens', 0.42), ('dualgun', 'mouseSniperSens', 0.42),
                                    ('arcade', 'mouseArcadeSens', 0.35), ('arty', 'mouseAssistAimSens', 0.35)):
            self.fight(sight)
            self.tap('UP')
            self.assertEqual(self.value(name), round(before + 0.01, 2))
            self.tap('DOWN')
            self.tap('DOWN')
            self.assertEqual(self.value(name), round(before - 0.01, 2))
            self.assertEqual((len(self.game.core.applied), self.game.log.exceptions), (3, 0))
            self.mod.fini()

    def test_holding_goes_on_until_release_and_stops_at_the_end(self):
        self.fight()
        self.game.press('UP')
        self.game.clock.run(1.2)
        held = self.value()
        self.assertTrue(0.48 < held < 0.58)
        self.game.release('UP')
        self.game.clock.run(2)
        self.assertEqual(self.value(), held)
        self.game.press('UP')
        self.game.clock.run(100)
        self.assertEqual(self.value(), 10.0)

    def test_other_keys_during_a_hold_do_not_add_steps(self):
        self.fight()
        self.game.press('UP')
        self.game.press('W')
        self.game.press('A')
        self.assertEqual(self.value(), 0.43)

    def test_the_number_is_shown_for_a_moment(self):
        self.fight()
        self.tap('UP')
        self.assertIn('Sniper sight 0.43', self.text())
        self.game.clock.run(2)
        self.assertIsNone(self.text())

    def test_without_guiflash_the_number_goes_to_the_chat(self):
        self.fight(gui_flash=False)
        self.tap('UP')
        self.assertEqual(self.game.chat.messages, ['Sniper sight 0.43'])

    def test_nothing_happens_without_a_key_in_the_chat_with_the_cursor_or_in_the_garage(self):
        self.start()
        self.game.battle()
        self.tap('UP')
        self.game.api.apply(raiseKey=['UP'])
        self.game.chat.focused = True
        self.tap('UP')
        self.game.chat.focused, self.game.player.cursor = False, True
        self.tap('UP')
        self.game.player = game_stubs.Account()
        self.tap('UP')
        self.game.battle('killcam')
        self.tap('UP')
        self.assertEqual((self.game.core.applied, self.game.log.exceptions), ([], 0))

    def test_switched_off_mod_leaves_the_keys_alone(self):
        self.fight()
        self.game.api.apply(enabled=False)
        self.tap('UP')
        self.assertEqual(self.game.core.applied, [])

    def test_chosen_keys_survive_a_restart_and_a_change_of_value(self):
        self.fight()
        self.tap('UP')
        saved = self.game.api.shown
        self.mod.fini()
        self.start(saved=saved)
        self.game.battle()
        self.tap('UP')
        self.assertEqual(self.value(), 0.43)
        self.assertEqual((self.game.api.shown['raiseKey'], self.game.api.shown['lowerKey']), (['UP'], ['DOWN']))


class MenuWindowTest(ModTest):

    def menu(self, sight='sniper', **game):
        self.start(**game)
        self.game.battle(sight)
        menu = self.game.menu()
        menu._populate()
        return menu

    def model(self):
        return self.game.windows()[0].content.getViewModel()

    def test_opens_with_the_menu_and_closes_with_it(self):
        menu = self.menu()
        window, = self.game.windows()
        self.assertEqual((window.flags, window.layer, window.focus, menu.populated), (1, 11, False, True))
        menu._dispose()
        self.assertEqual((self.game.windows(), menu.disposed, self.game.log.exceptions), ([], True, 0))

    def test_shows_every_sight_and_marks_the_one_in_use(self):
        self.menu('dualgun')
        items = json.loads(self.model().values[0])['sights']
        self.assertEqual([(item['name'], item['value'], item['highest']) for item in items],
                         [('arcade', 0.35, 1.5), ('sniper', 0.42, 1.5), ('strategic', 0.4, 10.0), ('trajectory', 0.35, 10.0),
                          ('freecam', 0.5, 3.0)])
        self.assertEqual([item['name'] for item in items if item['used']], ['sniper'])
        self.assertEqual(set((item['lowest'], item['top']) for item in items), set([(0.01, 10.0)]))

    def test_opens_beside_the_garage_menu_too_and_changes_the_same_settings(self):
        self.start()
        self.game.player = game_stubs.Account()
        menu = self.game.garage_menu()
        menu._populate()
        content = json.loads(self.model().values[0])
        self.assertEqual([sight['name'] for sight in content['sights'] if sight['used']], [])
        self.model().onPlace({'x': 1, 'y': 1})
        self.model().onSet({'name': 'arcade', 'value': 0.5})
        self.model().onZoom({'on': True, 'steps': '2, 30'})
        self.assertEqual(self.game.core.applied, [{'mouseArcadeSens': 0.5}])
        self.assertEqual((self.game.api.shown['arcade'], self.game.api.shown['zoomSteps']), (0.5, '2, 30'))
        self.assertEqual(self.scrolled(self.game.sniper()), [2, 30])
        self.game.press('ESC')
        self.game.clock.run(0.5)
        self.assertEqual((self.game.windows(), menu.disposed, self.game.log.exceptions), ([], True, 0))

    def test_escape_opens_and_closes_the_garage_menu_in_turn(self):
        self.start()
        self.game.player = game_stubs.Account()
        for arrives_after in (0.0, 0.03, 0.15):
            del self.game.garage_menus[:]
            for press in range(1, 5):
                self.game.press_escape_in_garage(arrives_after)
                is_open = press % 2 == 1
                self.assertEqual(len(self.game.garage_menus), (press + 1) // 2)
                self.assertEqual(hasattr(self.game.garage_menus[-1], 'disposed'), not is_open)
                self.assertEqual(len(self.game.windows()), int(is_open))
        self.assertEqual((self.game.log.errors, self.game.log.exceptions), ([], 0))

    def test_escape_in_the_garage_is_the_games_without_the_window(self):
        self.start(config={'enabled': False})
        self.game.player = game_stubs.Account()
        self.game.press_escape_in_garage()
        self.game.press_escape_in_garage()
        self.assertEqual((len(self.game.garage_menus), self.game.windows()), (1, []))
        self.assertFalse(hasattr(self.game.garage_menus[0], 'disposed'))

    def test_makes_room_for_the_questions_before_leaving_the_garage(self):
        self.start()
        self.game.player = game_stubs.Account()
        for leave, asked in (('logoffClick', 'log off'), ('quitClick', 'quit')):
            menu = self.game.garage_menu()
            menu._populate()
            self.assertEqual(len(self.game.windows()), 1)
            getattr(menu, leave)()
            self.assertEqual((self.game.windows(), menu.asked), ([], asked))
            menu._dispose()

    def test_steps_aside_for_the_games_settings_and_comes_back_with_new_values(self):
        menu = self.menu()
        options = self.game.settings_window()
        options._populate()
        self.assertEqual(self.game.windows(), [])
        self.game.core.applySettings({'mouseSniperSens': 0.9})
        options._dispose()
        self.assertEqual(json.loads(self.model().values[0])['sights'][1]['value'], 0.9)
        menu._doLeaveArena()
        self.assertEqual((self.game.windows(), menu.asked), ([], True))

    def test_the_games_settings_in_the_garage_open_nothing(self):
        self.start()
        options = self.game.settings_window()
        options._populate()
        options._dispose()
        self.assertEqual((self.game.windows(), self.game.log.exceptions), ([], 0))

    def test_change_sets_the_game_and_reaches_the_garage_page(self):
        self.menu()
        self.model().onSet({'name': 'sniper', 'value': 0.43})
        self.model().onSet({'name': 'arcade', 'value': 99})
        self.model().onSet({'name': 'nothing', 'value': 1})
        self.assertEqual(self.game.core.applied, [{'mouseSniperSens': 0.43}, {'mouseArcadeSens': 10.0}])
        self.assertEqual((self.game.api.shown['sniper'], self.game.log.exceptions), (0.43, 0))

    def test_zoom_steps_chosen_in_battle_work_at_once_and_reach_the_garage_page(self):
        self.menu()
        camera, twin = self.game.sniper(), self.game.sniper()
        sight = type('Sight', (), {})
        self.game.player.inputHandler.ctrls = {'arcade': None, 'sniper': sight(), 'twinGun': sight(), 'arty': sight()}
        self.game.player.inputHandler.ctrls['sniper'].camera = camera
        self.game.player.inputHandler.ctrls['twinGun'].camera = twin
        self.game.player.inputHandler.ctrls['arty'].camera = object()
        shown = json.loads(self.model().values[0])['zoom']
        self.assertEqual((shown['on'], shown['steps'], shown['most']), (False, GAME_ZOOMS, 20))
        self.model().onZoom({'on': True, 'steps': '2, 4, 8, 16, 25, 30, 60'})
        for used in (camera, twin):
            self.assertEqual(self.scrolled(used), [2, 4, 8, 16, 25, 30, 60])
            self.assertEqual(used.shake(), 0.2)
        self.model().onZoom({'on': True, 'steps': '2, 4, 8, 16, 25, 60'})
        self.look_at(camera, 4)
        self.assertEqual(camera.shake(), 0.5)
        self.assertEqual((self.config()['custom_zoom'], self.config()['zoom_steps']), (True, [2, 4, 8, 16, 25, 60]))
        self.assertEqual(self.game.api.shown['zoomSteps'], '2, 4, 8, 16, 25, 60')
        self.model().onZoom({'on': False, 'steps': '2, 4, 8, 16, 25, 60'})
        self.assertEqual((self.scrolled(camera), camera.shake(), self.game.log.exceptions), (GAME_ZOOMS, 0.2, 0))

    def test_escape_closes_the_menu_only_after_the_game_has_seen_the_key(self):
        menu = self.menu()
        self.game.press('ESC')
        self.assertFalse(hasattr(menu, 'disposed'))
        self.game.clock.run(0.1)
        self.assertEqual((menu.disposed, self.game.windows(), self.game.log.exceptions), (True, [], 0))
        del menu.disposed
        self.game.press('ESC')
        self.game.clock.run(3)
        self.assertEqual((hasattr(menu, 'disposed'), self.game.log.errors), (False, []))

    def test_escape_is_left_to_the_games_settings_and_to_a_menu_that_closed_itself(self):
        menu = self.menu()
        self.game.settings_window()._populate()
        self.game.press('ESC')
        self.game.clock.run(0.1)
        self.assertFalse(hasattr(menu, 'disposed'))
        self.game.settings_window()._dispose()
        self.game.press('ESC')
        menu.onWindowClose()
        del menu.disposed
        self.game.clock.run(0.1)
        self.assertFalse(hasattr(menu, 'disposed'))

    def test_page_places_the_window_and_it_stays(self):
        self.menu()
        self.model().onPlace({'x': 1454.0, 'y': 443.0})
        self.game.clock.run(5)
        self.assertEqual([window.place for window in self.game.windows()], [(1454, 443)])

    def test_window_that_never_gets_ready_is_removed(self):
        self.menu()
        self.game.clock.run(3)
        self.assertEqual((self.game.windows(), len(self.game.log.errors)), ([], 1))

    def test_window_whose_page_fails_is_removed_at_once(self):
        self.menu()
        self.model().onJsLog({'level': 'error', 'msg': 'the window failed'})
        self.game.clock.run(0.1)
        self.assertEqual((self.game.windows(), self.game.log.exceptions), ([], 0))

    def test_stays_away_when_switched_off_or_without_gameface(self):
        self.menu(config={'enabled': False})
        self.assertEqual(self.game.windows(), [])
        self.mod.fini()
        shutil.rmtree('mods')
        self.menu(gameface=False)
        self.assertEqual((self.game.windows(), len(self.game.log.errors)), ([], 1))

    def test_fini_gives_the_menu_back(self):
        self.menu()
        self.mod.fini()
        self.assertEqual(self.game.windows(), [])
        for owner, name, original in self.game.untouched:
            self.assertIs(owner.__dict__[name], original)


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

    def test_steps_switched_on_after_the_game_read_its_own_work_in_the_next_battle(self):
        self.start()
        self.game.sniper()
        self.game.api.apply(customZoom=True, zoomSteps='2, 4, 16, 25, 50')
        self.assertEqual(self.scrolled(self.game.sniper()), [2, 4, 16, 25, 50])
        self.game.api.apply(zoomSteps='3, 60')
        self.assertEqual(self.scrolled(self.game.sniper()), [3, 60])
        self.game.api.apply(customZoom=False)
        camera = self.game.sniper()
        self.assertEqual(camera._cfg['zoom'], 25)
        self.assertEqual(camera.shake(), 0.2)
        self.assertEqual(self.scrolled(camera), GAME_ZOOMS)

    def test_high_steps_get_past_the_games_narrowest_view(self):
        self.start({'custom_zoom': True, 'zoom_steps': [2, 50, 100]})
        game = game_stubs.FovExtended.clampFov
        self.assertEqual([self.game.view.clampFov(1.05 / step) for step in (50, 100, 1000)], [1.05 / 50, 1.05 / 100, 0.005])
        self.assertEqual((self.game.view.clampFov(9), game(1.05 / 100)), (3.12, 0.017))
        self.game.clock.run(1)
        self.assertEqual(self.game.log.exceptions, 0)
        self.game.api.apply(customZoom=False)
        self.assertEqual(self.game.view.clampFov(1.05 / 100), 0.017)
        self.mod.fini()
        self.assertIs(self.game.view.__dict__['clampFov'], game_stubs.FovExtended.__dict__['clampFov'])

    def look(self, step, shown=None):
        view = self.game.view.clampFov(1.05 / step)
        game_stubs.FovExtended.projection.fov = view if shown is None else shown
        self.game.clock.run(0.3)

    def test_an_engine_limit_is_learned_and_steps_above_it_become_the_real_one(self):
        self.start({'custom_zoom': True, 'zoom_steps': [2, 50, 90, 100]})
        self.game.battle()
        sight = type('Sight', (), {})()
        sight.camera = self.game.sniper()
        self.game.player.inputHandler.ctrls = {'sniper': sight}
        self.look(50)
        self.look(100)
        self.assertEqual(self.config().get('narrowest_view', 0.005), 0.005)
        self.game.view.clampFov(0.0111)
        self.look(90, shown=0.0131)
        self.assertEqual((self.config()['narrowest_view'], self.scrolled(sight.camera)), (0.0131, [2, 50, 80]))
        self.assertEqual(self.config()['zoom_steps'], [2, 50, 90, 100])
        self.game.menu()._populate()
        shown = json.loads(self.game.windows()[0].content.getViewModel().values[0])['zoom']
        self.assertEqual((shown['highest'], shown['view'], shown['steps'], shown['top']), (80, 95, [2, 50, 90, 100], 100))
        self.assertEqual(self.game.log.exceptions, 0)

    def test_leaving_the_sight_at_once_teaches_nothing(self):
        self.start({'custom_zoom': True, 'zoom_steps': [2, 80, 100]})
        self.game.view.clampFov(1.05 / 100)
        self.look(80)
        self.game.view.clampFov(1.05 / 90)
        self.look(1)
        self.assertEqual(self.config().get('narrowest_view', 0.005), 0.005)

    def test_every_later_camera_has_a_shake_value_for_each_step(self):
        self.start({'custom_zoom': True, 'zoom_steps': [2, 4, 8, 16, 25, 40, 60]})
        self.game.sniper()
        camera = self.game.sniper()
        while camera.scroll() != 60:
            camera.shake()
        self.assertEqual(camera.shake(), 0.2)

    def test_every_step_has_a_shake_value_even_past_the_games_five(self):
        self.start({'custom_zoom': True, 'zoom_steps': [1, 2, 3, 4, 8, 16, 25, 50, 100]})
        camera = self.game.sniper()
        self.look_at(camera, 1)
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

    def test_own_steps_equal_to_the_games_work_without_its_x16_and_x25_option(self):
        self.start({'custom_zoom': True})
        camera = self.game.sniper()
        camera.increased = False
        self.assertEqual(self.scrolled(camera), GAME_ZOOMS)
        self.game.api.apply(customZoom=False)
        camera = self.game.sniper()
        camera.increased = False
        self.assertEqual(self.scrolled(camera), GAME_ZOOMS[:3])

    def choose(self, on, steps):
        importlib.import_module('gui.mods.maksforge_mouse_and_zoom.settings_window').set_zoom(on, steps)
        zoom = importlib.import_module('gui.mods.maksforge_mouse_and_zoom.zoom')
        zoom.apply_to_running_battle()

    def test_sight_in_use_moves_to_the_nearest_new_step_and_can_be_left(self):
        self.start()
        camera = self.game.sniper()
        self.fight_with(sniper=camera)
        self.look_at(camera, 2)
        self.choose(True, '4, 10')
        self.assertEqual((camera._cfg['zoom'], camera.shown, camera.shake()), (4, 4, 0.5))
        camera.scroll(-1)
        self.assertTrue(camera.left)

    def test_sight_in_use_keeps_a_step_that_is_still_there(self):
        self.start()
        camera, other = self.game.sniper(), self.game.sniper()
        self.fight_with(sniper=camera, twinGun=other)
        self.look_at(camera, 8)
        self.choose(True, '4, 8, 10')
        self.assertEqual((camera._cfg['zoom'], camera.shown, camera.scroll()), (8, 8, 10))

    def test_going_back_to_the_games_steps_respects_its_x16_and_x25_option(self):
        for in_use in (True, False):
            self.start({'custom_zoom': True, 'zoom_steps': [2, 25, 50]})
            camera = self.game.sniper()
            camera.increased = False
            self.fight_with(sniper=camera)
            self.look_at(camera, 50)
            if not in_use:
                self.game.sniper.shared['active'] = None
            self.choose(False, '2, 25, 50')
            self.assertEqual((camera._cfg['zoom'], camera.shown), (8, 8 if in_use else 50))
            self.mod.fini()
            shutil.rmtree('mods')

    def test_switching_off_own_steps_equal_to_the_games_respects_its_option_too(self):
        self.start({'custom_zoom': True})
        camera = self.game.sniper()
        camera.increased = False
        self.fight_with(sniper=camera)
        camera._cfg['zoom'] = 25
        self.choose(False, '2, 4, 8, 16, 25')
        self.assertEqual(camera._cfg['zoom'], 8)

    def test_remembered_zoom_is_left_to_the_game_while_own_steps_are_off(self):
        self.start()
        self.game.sniper.increased = False
        self.assertEqual(self.game.sniper(16.0)._cfg['zoom'], 16)

    def test_a_failing_hook_leaves_the_games_own_behaviour(self):
        self.start({'custom_zoom': True, 'zoom_steps': [2, 50, 100]})
        camera = self.game.sniper()
        camera.increased = False
        zoom = importlib.import_module('gui.mods.maksforge_mouse_and_zoom.zoom')
        original, highest = zoom._original, zoom.highest
        zoom._original = zoom.highest = None
        try:
            self.assertEqual(self.game.view.clampFov(1.05 / 100), 0.017)
            self.assertEqual(self.scrolled(camera), [2, 50, 100])
        finally:
            zoom._original, zoom.highest = original, highest
        self.assertGreater(self.game.log.exceptions, 1)

    def test_unusable_narrowest_view_in_the_config_counts_as_the_default(self):
        for value in (0, -1, None, '0.005', float('inf'), float('nan'), 5, [1], False):
            self.start({'custom_zoom': True, 'zoom_steps': [2, 100], 'narrowest_view': value})
            self.assertEqual(self.scrolled(self.game.sniper()), [2, 100])
            self.assertEqual((self.game.view.clampFov(0.0001), self.game.log.exceptions), (0.005, 0))
            self.game.battle()
            self.game.menu()._populate()
            self.assertEqual(len(self.game.windows()), 1)
            self.mod.fini()
            shutil.rmtree('mods')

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
        self.assertEqual(self.config(), {'enabled': True, 'custom_zoom': False, 'zoom_steps': GAME_ZOOMS, 'narrowest_view': 0.005})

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
        for name in ('_readConfigs', '_SniperCamera__getZooms'):
            self.assertIs(self.game.sniper.__dict__[name], game_stubs.SniperCamera.__dict__[name])
        self.assertEqual((self.game.garage.handlers, self.game.core.onSettingsApplied.handlers), ([], []))

    def test_fini_after_the_garage_leaves_the_page_api(self):
        self.start()
        self.mod.fini()
        self.assertEqual((self.game.api.onWindowOpened.handlers, self.game.api.live, self.game.log.exceptions), ([], [], 0))
        self.assertEqual((self.game.keys.onKeyDown.handlers, self.game.clock.waiting), ([], {}))


if __name__ == '__main__':
    unittest.main()
