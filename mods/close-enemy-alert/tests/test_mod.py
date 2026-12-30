"""Loads the mod against stubbed game modules (Python 2.7 or 3)."""
import importlib
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import game_stubs

CONFIG_PATH = os.path.join('mods', 'configs', 'maksforge.close_enemy_alert', 'config.json')


DEFAULTS = {'enabled': True, 'distance': 150, 'effect': 'sonar', 'duration': 4, 'ringSize': 100}
RING_ENTRIES = 3
BLUE, OWN = (70, 'setGUILabel', 'teamKiller'), (70, 'setGUILabel', 'enemy')


class ModTest(unittest.TestCase):
    has_settings_api = False

    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)
        self.expected_exceptions = 0
        self.log, self.game, self.plugin_class = game_stubs.install()
        self.api = game_stubs.install_settings_api() if self.has_settings_api else None
        self.mod = importlib.import_module('gui.mods.mod_maksforge_close_enemy_alert')
        self.mod.init()

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp)
        self.assertEqual(self.log.exceptions, self.expected_exceptions)

    def write_config(self, text):
        with open(CONFIG_PATH, 'w') as f:
            f.write(text)

    def battle(self, x, config=None):
        if config is not None:
            self.write_config(config)
        plugin = self.plugin_class()
        plugin.start()
        plugin._entries[7] = game_stubs.Entry(70, x)
        return plugin, plugin._entries[7]

    def seconds(self, count):
        for _ in range(int(round(count / 0.2))):
            self.game.tick()

    def assertPlaying(self, plugin, playing=True):
        self.assertEqual(len(plugin.rings), RING_ENTRIES if playing else 0)


class TriggerTest(ModTest):

    def test_plays_for_four_seconds_and_not_again_while_the_enemy_stays(self):
        plugin, _ = self.battle(x=150)
        self.game.tick()
        self.assertPlaying(plugin)
        self.seconds(3.8)
        self.assertPlaying(plugin)
        self.seconds(0.4)
        self.assertPlaying(plugin, False)
        self.seconds(10)
        self.assertEqual(plugin.added, RING_ENTRIES)

    def test_far_enemy_and_close_ally_are_not_marked(self):
        plugin, _ = self.battle(x=151)
        plugin._entries[8] = game_stubs.Entry(80, x=10, enemy=False)
        self.seconds(1)
        self.assertPlaying(plugin, False)

    def test_height_does_not_count(self):
        plugin, enemy = self.battle(x=140)
        enemy.position.y = 100
        self.game.tick()
        self.assertPlaying(plugin)

    def test_enemy_that_drives_up_is_marked(self):
        plugin, enemy = self.battle(x=400)
        self.seconds(1)
        enemy.position.x = 100
        self.game.tick()
        self.assertPlaying(plugin)

    def test_each_enemy_has_its_own_time(self):
        plugin, _ = self.battle(x=100)
        self.seconds(3)
        plugin._entries[8] = game_stubs.Entry(80, x=50)
        self.seconds(2)
        self.assertPlaying(plugin)
        self.assertEqual(plugin.added, 2 * RING_ENTRIES)

    def test_plays_again_only_after_a_tenth_past_the_distance(self):
        plugin, enemy = self.battle(x=150)
        self.seconds(5)
        for x, added in ((164, 1), (150, 1), (166, 1), (150, 2)):
            enemy.position.x = x
            self.game.tick()
            self.assertEqual(plugin.added, added * RING_ENTRIES)

    def test_ends_when_the_enemy_is_lost_and_plays_when_it_is_spotted_again(self):
        plugin, enemy = self.battle(x=100)
        self.game.tick()
        enemy.spotted = False
        self.game.tick()
        self.assertPlaying(plugin, False)
        enemy.spotted = True
        self.game.tick()
        self.assertPlaying(plugin)

    def test_ends_when_the_enemy_dies_or_leaves_the_minimap(self):
        for leave in (lambda plugin: setattr(plugin._entries[7], 'alive', False), lambda plugin: plugin._entries.clear()):
            plugin, _ = self.battle(x=100)
            self.game.tick()
            leave(plugin)
            self.game.tick()
            self.assertPlaying(plugin, False)

    def test_own_death_ends_it(self):
        plugin, _ = self.battle(x=100)
        self.game.tick()
        self.game.own_alive = False
        self.game.tick()
        self.assertPlaying(plugin, False)

    def test_end_of_battle_cleans_up(self):
        plugin, _ = self.battle(x=100)
        self.game.tick()
        plugin.stop()
        self.assertEqual(self.game.callbacks, {})
        self.assertPlaying(plugin, False)
        self.assertEqual(plugin.calls[-1], 'stop')

    def test_own_position_is_not_requested_without_a_spotted_enemy(self):
        plugin, enemy = self.battle(x=100)
        enemy.spotted = False
        self.seconds(1)
        self.assertEqual(self.game.own_position_requests, 0)


class SonarTest(ModTest):

    def circles(self, plugin, entry, name='add1'):
        return [call for call in plugin.calls if call[0] == entry and call[1] == name]

    def test_rings_close_in_around_a_still_one(self):
        plugin, _ = self.battle(x=100)
        self.game.tick()
        still, moving, _ = sorted(plugin.rings)
        self.seconds(0.6)
        self.assertEqual(len(self.circles(plugin, still)), 1)
        self.assertAlmostEqual(self.circles(plugin, still)[0][4], 30, delta=3)
        radii = [call[4] for call in self.circles(plugin, moving)]
        self.assertAlmostEqual(radii[0], 65, delta=5)
        self.assertEqual(radii, sorted(radii, reverse=True))
        self.assertGreater(radii[-1], 29)

    def test_ring_size_sets_where_the_rings_start(self):
        for size, start in ((300, 195), (60, 39), (10, 34)):
            plugin, _ = self.battle(x=100, config='{"ringSize": %d}' % size)
            self.seconds(0.6)
            moving = sorted(plugin.rings)[1]
            radii = [call[4] for call in self.circles(plugin, moving)]
            self.assertAlmostEqual(radii[0], start, delta=5)
            plugin.stop()

    def test_a_line_is_bright_in_the_middle_and_dim_at_its_edges(self):
        plugin, _ = self.battle(x=100)
        self.game.tick()
        still = min(plugin.rings)
        drawn = [self.circles(plugin, still, 'add%d' % number)[0] for number in (1, 2, 3, 4)]
        self.assertEqual([call[2] for call in drawn], [0x66460C, 0xFFB020, 0xFFB020, 0x66460C])
        steps = [after[4] - before[4] for before, after in zip(drawn, drawn[1:])]
        for step in steps:
            self.assertAlmostEqual(step, 0.5 * 1000 / 390)

    def test_old_circles_are_cleared_before_new_ones(self):
        plugin, _ = self.battle(x=100)
        self.seconds(4)
        for entry in plugin.rings:
            names = [call[1] for call in plugin.calls if call[0] == entry and call[1] in ('add1', 'clear')]
            self.assertNotIn(('add1', 'add1'), list(zip(names, names[1:])))

    def test_rings_follow_the_enemy_when_the_game_replaces_its_position_source(self):
        plugin, enemy = self.battle(x=100)
        self.game.tick()
        enemy.matrix = object()
        self.game.tick()
        self.assertEqual(list(plugin.rings.values()), [enemy.matrix] * RING_ENTRIES)

    def test_rings_are_attached_to_the_enemy_again_at_every_step(self):
        plugin, _ = self.battle(x=100)
        self.game.tick()
        before = plugin.attached
        self.game.tick()
        self.assertEqual(plugin.attached, before + RING_ENTRIES)


class BlinkTest(ModTest):

    def test_blinks_and_ends_in_its_own_colour(self):
        plugin, _ = self.battle(x=100, config='{"effect": "blink"}')
        self.seconds(6)
        labels = [call for call in plugin.calls if call != 'start']
        self.assertEqual(labels[:4], [BLUE, OWN, BLUE, OWN])
        self.assertEqual(labels[-1], OWN)
        self.assertEqual(plugin.added, 0)

    def test_lost_enemy_gets_its_own_colour_back(self):
        plugin, enemy = self.battle(x=100, config='{"effect": "blink"}')
        self.game.tick()
        enemy.spotted = False
        self.game.tick()
        self.assertEqual(plugin.calls[1:], [BLUE, OWN])


class ConfigTest(ModTest):

    def load(self):
        return importlib.import_module('gui.mods.maksforge_close_enemy_alert.config').load()

    def test_first_start_writes_default_config(self):
        with open(CONFIG_PATH) as f:
            self.assertEqual(json.load(f), DEFAULTS)

    def test_effect_names_match_the_effects(self):
        config = importlib.import_module('gui.mods.maksforge_close_enemy_alert.config')
        effects = importlib.import_module('gui.mods.maksforge_close_enemy_alert.effects')
        self.assertEqual(set(config.EFFECT_NAMES), set(effects.EFFECTS))

    def test_a_change_works_from_the_next_battle(self):
        plugin, _ = self.battle(x=60, config='{"distance": 50.5}')
        self.game.tick()
        self.assertPlaying(plugin, False)
        plugin, _ = self.battle(x=60, config='{"distance": 70, "duration": 1}')
        self.game.tick()
        self.assertPlaying(plugin)
        self.seconds(1.2)
        self.assertPlaying(plugin, False)

    def test_no_settings_page_without_the_settings_mod(self):
        self.assertFalse(any('settings page' in note for note in self.log.notes))

    def test_disabled_does_nothing(self):
        self.battle(x=100, config='{"enabled": false}')
        self.assertEqual(self.game.callbacks, {})

    def test_unusable_values_fall_back_to_the_defaults(self):
        for value in ('"far"', 'null', 'true', '0', '-5', '[]'):
            self.write_config('{"distance": %s, "duration": %s, "effect": %s, "ringSize": %s, "typo": 1}' % ((value,) * 4))
            self.assertEqual(self.load(), DEFAULTS)

    def test_broken_config_falls_back_to_defaults(self):
        self.expected_exceptions = 1
        self.write_config('{not json')
        self.assertEqual(self.load(), DEFAULTS)


class SettingsPageTest(ModTest):
    LINKAGE = 'maksforge.close_enemy_alert'
    has_settings_api = True

    def restart_with(self, config):
        self.write_config(config)
        settings = importlib.import_module('gui.mods.maksforge_close_enemy_alert.config').load()
        importlib.import_module('gui.mods.maksforge_close_enemy_alert.settings_window').register(settings)

    def saved(self):
        with open(CONFIG_PATH) as f:
            return json.load(f)

    def choose(self, **values):
        self.api.updateModSettings(self.LINKAGE, dict(self.api.values, **values))

    def test_page_is_ready_after_the_first_start(self):
        self.assertIn('[maksforge.close_enemy_alert] settings page ready', self.log.notes)
        self.assertEqual(self.api.values, {'distance': 150, 'duration': 4, 'effect': 0, 'enabled': True, 'ringSize': 100})

    def test_page_shows_the_values_of_the_file(self):
        self.restart_with('{"distance": 220, "duration": 3, "effect": "blink", "enabled": false, "ringSize": 180}')
        self.assertEqual(self.api.values, {'distance': 220, 'duration': 3, 'effect': 1, 'enabled': False, 'ringSize': 180})

    def test_file_wins_over_what_the_page_saved_earlier(self):
        self.api.values = dict(self.api.values, distance=300)
        self.restart_with('{}')
        self.assertEqual(self.api.values['distance'], 150)
        self.assertEqual(self.saved(), {})

    def test_chosen_distance_works_from_the_next_battle(self):
        self.choose(distance=300.0)
        self.assertEqual(self.saved(), dict(DEFAULTS, distance=300))
        plugin, _ = self.battle(x=290)
        self.game.tick()
        self.assertPlaying(plugin)

    def test_every_other_choice_is_saved(self):
        self.choose(duration=5, effect=1, enabled=False, ringSize=143)
        self.assertEqual(self.saved(), {'distance': 150, 'duration': 5, 'effect': 'blink', 'enabled': False, 'ringSize': 143})

    def test_a_file_value_the_sliders_cannot_show_stays_until_it_is_moved(self):
        self.restart_with('{"distance": 704, "duration": 2.6}')
        self.assertEqual((self.api.values['distance'], self.api.values['duration']), (500, 3))
        self.choose(effect=1)
        self.assertEqual(self.saved(), {'distance': 704, 'duration': 2.6, 'effect': 'blink', 'enabled': True, 'ringSize': 100})

    def test_another_mods_change_is_ignored(self):
        self.api.callback('someone.else', {'distance': 300})
        self.assertEqual(self.saved(), DEFAULTS)


if __name__ == '__main__':
    unittest.main()
