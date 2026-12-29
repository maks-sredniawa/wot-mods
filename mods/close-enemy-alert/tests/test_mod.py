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


BRIGHT, NORMAL = 'highlight', 'unhighlight'


class ModTest(unittest.TestCase):

    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)
        self.log, self.game, self.plugin_class = game_stubs.install()
        self.mod = importlib.import_module('gui.mods.mod_maksforge_close_enemy_alert')

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp)
        self.assertEqual(self.log.exceptions, self.expected_exceptions)

    expected_exceptions = 0

    def write_config(self, text):
        os.makedirs(os.path.dirname(CONFIG_PATH))
        with open(CONFIG_PATH, 'w') as f:
            f.write(text)

    def battle(self, **entry):
        self.mod.init()
        plugin = self.plugin_class()
        plugin.start()
        plugin._entries[7] = game_stubs.Entry(70, **entry)
        return plugin, plugin._entries[7]

    def ticks(self, plugin, count=1):
        del plugin.calls[:]
        for _ in range(count):
            self.game.tick()
        return plugin.calls

    def test_first_start_writes_default_config(self):
        self.mod.init()
        with open(CONFIG_PATH) as f:
            self.assertEqual(json.load(f), {'enabled': True, 'distance': 150})

    def test_close_enemy_turns_bright_once_its_icon_is_drawn(self):
        plugin, _ = self.battle(x=150)
        self.assertEqual(self.ticks(plugin), [])
        self.assertEqual(self.ticks(plugin), [(70, BRIGHT)])

    def test_far_enemy_and_close_ally_stay_normal(self):
        plugin, _ = self.battle(x=151)
        plugin._entries[8] = game_stubs.Entry(80, x=10, enemy=False)
        self.assertEqual(self.ticks(plugin, 3), [])

    def test_height_does_not_count(self):
        plugin, enemy = self.battle(x=140)
        enemy.position.y = 100
        self.assertEqual(self.ticks(plugin, 2), [(70, BRIGHT)])

    def test_enemy_that_drives_up_turns_bright(self):
        plugin, enemy = self.battle(x=400)
        self.ticks(plugin, 2)
        enemy.position.x = 100
        self.assertEqual(self.ticks(plugin), [(70, BRIGHT)])

    def test_highlight_the_game_switched_off_comes_back(self):
        plugin, _ = self.battle(x=100)
        self.ticks(plugin, 2)
        self.assertEqual(self.ticks(plugin), [(70, BRIGHT)])

    def test_stays_bright_until_a_tenth_past_the_distance(self):
        plugin, enemy = self.battle(x=150)
        self.ticks(plugin, 2)
        enemy.position.x = 164
        self.assertEqual(self.ticks(plugin), [(70, BRIGHT)])
        enemy.position.x = 166
        self.assertEqual(self.ticks(plugin), [(70, NORMAL)])
        enemy.position.x = 164
        self.assertEqual(self.ticks(plugin), [])

    def test_lost_enemy_goes_back_to_normal(self):
        plugin, enemy = self.battle(x=100)
        self.ticks(plugin, 2)
        enemy.spotted = False
        self.assertEqual(self.ticks(plugin, 2), [(70, NORMAL)])

    def test_destroyed_enemy_is_left_alone(self):
        plugin, enemy = self.battle(x=100)
        self.ticks(plugin, 2)
        enemy.alive = False
        self.assertEqual(self.ticks(plugin, 2), [])

    def test_enemy_removed_from_the_minimap_is_left_alone(self):
        plugin, _ = self.battle(x=100)
        self.ticks(plugin, 2)
        del plugin._entries[7]
        self.assertEqual(self.ticks(plugin), [])

    def test_own_death_ends_it(self):
        plugin, _ = self.battle(x=100)
        self.ticks(plugin, 2)
        self.game.own_alive = False
        self.assertEqual(self.ticks(plugin, 2), [(70, NORMAL)])

    def test_own_position_is_not_requested_without_a_spotted_enemy(self):
        plugin, enemy = self.battle(x=100)
        enemy.spotted = False
        self.ticks(plugin, 3)
        self.assertEqual(self.game.own_position_requests, 0)
        enemy.spotted = True
        self.ticks(plugin, 2)
        self.assertEqual(self.game.own_position_requests, 1)

    def test_stop_cancels_the_checks(self):
        plugin, _ = self.battle(x=100)
        plugin.stop()
        self.assertEqual(self.game.callbacks, {})
        self.assertEqual(plugin.calls, ['start', 'stop'])

    def test_distance_from_config(self):
        self.write_config('{"distance": 50.5}')
        plugin, enemy = self.battle(x=60)
        self.assertEqual(self.ticks(plugin, 2), [])
        enemy.position.x = 50
        self.assertEqual(self.ticks(plugin), [(70, BRIGHT)])

    def test_unusable_distance_falls_back_to_the_default(self):
        config = importlib.import_module('gui.mods.maksforge_close_enemy_alert.config')
        for value in ('far', None, True, 0, -5):
            self.assertEqual(config.distance({'distance': value}), 150)

    def test_disabled_in_config_does_nothing(self):
        self.write_config('{"enabled": false}')
        plugin, _ = self.battle(x=100)
        self.assertEqual(self.game.callbacks, {})
        self.assertEqual(self.log.notes, [])

    def test_unknown_config_keys_are_ignored(self):
        self.write_config('{"typo": 1}')
        config = importlib.import_module('gui.mods.maksforge_close_enemy_alert.config')
        self.assertEqual(config.load(), {'enabled': True, 'distance': 150})

    def test_broken_config_falls_back_to_defaults(self):
        self.expected_exceptions = 1
        self.write_config('{not json')
        plugin, _ = self.battle(x=100)
        self.assertEqual(self.ticks(plugin, 2), [(70, BRIGHT)])


if __name__ == '__main__':
    unittest.main()
