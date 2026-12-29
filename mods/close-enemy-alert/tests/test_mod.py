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


DEFAULTS = {'enabled': True, 'distance': 150, 'effect': 'sonar', 'duration': 4}
BLUE, OWN = (70, 'setGUILabel', 'teamKiller'), (70, 'setGUILabel', 'enemy')


class ModTest(unittest.TestCase):

    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)
        self.expected_exceptions = 0
        self.log, self.game, self.plugin_class = game_stubs.install()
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
        self.assertEqual(len(plugin.rings), 2 if playing else 0)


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
        self.assertEqual(plugin.added, 2)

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
        self.assertEqual(plugin.added, 4)

    def test_plays_again_only_after_a_tenth_past_the_distance(self):
        plugin, enemy = self.battle(x=150)
        self.seconds(5)
        for x, added in ((164, 2), (150, 2), (166, 2), (150, 4)):
            enemy.position.x = x
            self.game.tick()
            self.assertEqual(plugin.added, added)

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

    def test_rings_close_in_around_a_still_one(self):
        plugin, _ = self.battle(x=100)
        self.game.tick()
        still, moving = sorted(plugin.rings)
        ring = lambda entry: [call[4] for call in plugin.calls if call[0] == entry and call[1] == 'add1']
        self.seconds(0.6)
        self.assertEqual(ring(still), [30])
        self.assertEqual(ring(moving)[0], 112)
        self.assertEqual(ring(moving), sorted(ring(moving), reverse=True))
        self.assertGreaterEqual(ring(moving)[-1], 34)

    def test_every_moved_circle_was_removed_first(self):
        plugin, _ = self.battle(x=100)
        self.seconds(4)
        moving = sorted(plugin.rings)[1]
        for number in '123':
            names = [call[1] for call in plugin.calls if call[0] == moving and call[1][-1] == number]
            self.assertNotIn(('add' + number, 'add' + number), list(zip(names, names[1:])))

    def test_rings_follow_the_enemy_when_the_game_replaces_its_position_source(self):
        plugin, enemy = self.battle(x=100)
        self.game.tick()
        enemy.matrix = object()
        self.game.tick()
        self.assertEqual(list(plugin.rings.values()), [enemy.matrix] * 2)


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

    def test_disabled_does_nothing(self):
        self.battle(x=100, config='{"enabled": false}')
        self.assertEqual(self.game.callbacks, {})

    def test_unusable_values_fall_back_to_the_defaults(self):
        for value in ('"far"', 'null', 'true', '0', '-5', '[]'):
            self.write_config('{"distance": %s, "duration": %s, "effect": %s, "typo": 1}' % (value, value, value))
            self.assertEqual(self.load(), DEFAULTS)

    def test_broken_config_falls_back_to_defaults(self):
        self.expected_exceptions = 1
        self.write_config('{not json')
        self.assertEqual(self.load(), DEFAULTS)


if __name__ == '__main__':
    unittest.main()
