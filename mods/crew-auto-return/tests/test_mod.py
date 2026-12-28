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

CONFIG_DIR = os.path.join('mods', 'configs', 'maksforge.crew_auto_return')
CONFIG_PATH = os.path.join(CONFIG_DIR, 'config.json')
TANKS_PATH = os.path.join(CONFIG_DIR, 'tanks.json')


class ModTest(unittest.TestCase):

    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp)

    def start(self, tanks=(), enabled=None, **game):
        """Starts the client; the mod's files from an earlier start stay."""
        self.game = game_stubs.Game(tanks, **game)
        if enabled is not None:
            self.write(CONFIG_PATH, json.dumps({'enabled': enabled}))
        self.mod = importlib.import_module('gui.mods.mod_maksforge_crew_auto_return')
        self.mod.init()

    def play(self, tanks=(), **kwargs):
        self.start(tanks, **kwargs)
        self.game.enter_garage()

    def write(self, path, text):
        if not os.path.isdir(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)
        with open(path, 'w') as f:
            f.write(text)

    def switch(self, enabled):
        self.game.api.callback('maksforge.crew_auto_return', {'enabled': enabled})
        self.game.run_timers()


class TurnOnTest(ModTest):

    def test_turns_on_every_tank_that_is_off_and_says_so_once(self):
        tanks = [Tank(1), Tank(2, on=True), Tank(3)]
        self.play(tanks)
        self.assertEqual(sorted(self.game.requests), [(1, True), (3, True)])
        self.assertTrue(all(tank.on for tank in tanks))
        self.assertEqual(self.game.messages, ['Crew Auto Return: turned on for 2 tanks.'])
        self.game.sync()
        self.assertEqual((len(self.game.requests), len(self.game.messages), self.game.log.exceptions), (2, 1, 0))

    def test_new_tank_gets_it_after_its_first_battle(self):
        new = Tank(1, 'Kolczatka', fought=False)
        self.play([new])
        self.assertEqual(self.game.requests, [])
        new.lastCrew = [1, 2]
        self.game.enter_garage()
        self.assertEqual(self.game.requests, [(1, True)])
        self.assertEqual(self.game.messages, ['Crew Auto Return: turned on for Kolczatka.'])

    def test_leaves_out_tanks_the_game_would_refuse(self):
        self.play([Tank(1, isCrewLocked=True), Tank(2, isLocked=True), Tank(3, rentalIsOver=True),
                   Tank(4, isOnlyForEventBattles=True), Tank(5, isOnlyForBattleRoyaleBattles=True),
                   Tank(6, activeInNationGroup=False)])
        self.assertEqual(self.game.requests, [])

    def test_tank_back_from_battle_is_done_on_the_next_sync(self):
        tank = Tank(1, isLocked=True)
        self.play([tank])
        tank.isLocked = False
        self.game.sync()
        self.assertEqual(self.game.requests, [(1, True)])

    def test_does_nothing_outside_the_garage(self):
        self.start([Tank(1)])
        self.game.in_garage = False
        self.game.sync()
        self.assertEqual(self.game.requests, [])


class PlayerHasTheLastWordTest(ModTest):

    def test_tank_the_player_turned_off_stays_off_after_a_restart_too(self):
        tank = Tank(1)
        self.play([tank])
        tank.on = False
        self.game.sync()
        self.play([tank])
        self.assertEqual((self.game.requests, tank.on), ([], False))

    def test_also_when_it_was_on_before_the_mod(self):
        tank = Tank(1, on=True)
        self.play([tank])
        tank.on = False
        self.game.sync()
        self.assertEqual((self.game.requests, tank.on), ([], False))

    def test_old_data_right_after_the_answer_is_not_the_player(self):
        tank = Tank(1)
        self.start([tank])
        self.game.hold_data = True
        self.game.enter_garage()
        self.game.sync()
        self.game.deliver_data()
        self.game.run_timers()
        self.assertEqual(self.game.requests, [(1, True)])
        self.switch(False)
        self.game.deliver_data()
        self.assertEqual((self.game.requests, tank.on), ([(1, True), (1, False)], False))

    def test_sold_tank_is_forgotten_and_a_new_one_starts_afresh(self):
        tank, other = Tank(1), Tank(2)
        self.play([tank, other])
        self.game.tanks = [other]
        self.game.sync()
        self.game.tanks = [Tank(1), other]
        self.game.sync()
        self.assertEqual(self.game.requests.count((1, True)), 2)

    def test_accounts_are_kept_apart(self):
        tank = Tank(1)
        self.play([tank])
        tank.on = False
        self.game.sync()
        self.game.player.databaseID = 501
        self.game.enter_garage()
        self.assertEqual(self.game.requests, [(1, True), (1, True)])
        with open(TANKS_PATH) as f:
            self.assertEqual(json.load(f), {'500': {'1': 'off, by the player'}, '501': {'1': 'on, by the mod'}})


class TurnOffTest(ModTest):

    def test_switching_the_mod_off_undoes_only_its_own_work(self):
        mine, players = Tank(1, 'Kolczatka'), Tank(2, on=True)
        self.play([mine, players])
        self.switch(False)
        self.assertEqual((mine.on, players.on), (False, True))
        self.assertEqual(self.game.messages[-1], 'Crew Auto Return: turned off for Kolczatka.')
        with open(CONFIG_PATH) as f:
            self.assertEqual(json.load(f), {'enabled': False})
        self.switch(True)
        self.assertTrue(mine.on)

    def test_switching_it_off_in_the_file_works_too(self):
        tank = Tank(1)
        self.play([tank])
        self.play([tank], enabled=False)
        self.assertEqual((self.game.requests, tank.on), ([(1, False)], False))

    def test_switched_off_from_the_start_it_changes_nothing(self):
        self.play([Tank(1), Tank(2, on=True)], enabled=False)
        self.assertEqual((self.game.requests, self.game.messages), ([], []))


class TroubleTest(ModTest):

    def test_refused_tank_is_skipped_until_the_next_visit(self):
        self.start([Tank(1), Tank(2)])
        self.game.refuse = {1}
        self.game.enter_garage()
        self.game.sync()
        self.assertEqual(sorted(self.game.requests), [(1, True), (2, True)])
        self.game.refuse = set()
        self.game.enter_garage()
        self.assertEqual(self.game.requests.count((1, True)), 2)

    def test_stops_asking_after_three_refusals(self):
        self.start([Tank(number) for number in range(1, 9)])
        self.game.refuse = set(range(1, 9))
        self.game.enter_garage()
        self.assertEqual((len(self.game.requests), self.game.messages), (3, []))

    def test_tanks_always_refused_do_not_hold_up_the_rest(self):
        tanks = [Tank(number) for number in range(1, 9)]
        self.start(tanks)
        self.game.refuse = {1, 2, 3}
        for _ in range(3):
            self.game.enter_garage()
        self.assertEqual([tank.intCD for tank in tanks if tank.on], [4, 5, 6, 7, 8])

    def test_refused_tanks_take_turns(self):
        tanks = [Tank(number) for number in range(1, 5)]
        self.start(tanks)
        self.game.refuse = {1, 2, 3, 4}
        self.game.enter_garage()
        self.game.enter_garage()
        self.game.refuse = {1, 2, 3}
        self.game.enter_garage()
        self.game.enter_garage()
        self.assertTrue(tanks[3].on)

    def test_unreadable_memory_changes_nothing_and_is_kept(self):
        self.write(TANKS_PATH, '{not json')
        self.play([Tank(1)])
        self.game.sync()
        self.assertEqual((self.game.requests, self.game.log.exceptions), ([], 1))
        with open(TANKS_PATH) as f:
            self.assertEqual(f.read(), '{not json')

    def test_nothing_is_asked_when_it_cannot_be_remembered(self):
        os.makedirs(TANKS_PATH + '.new')
        self.play([Tank(1)])
        self.game.sync()
        self.assertEqual((self.game.requests, self.game.log.exceptions), ([], 1))
        os.rmdir(TANKS_PATH + '.new')
        self.game.enter_garage()
        self.assertEqual(self.game.requests, [(1, True)])

    def test_broken_config_falls_back_to_defaults(self):
        self.write(CONFIG_PATH, '{not json')
        self.play([Tank(1)])
        self.assertEqual((self.game.requests, self.game.log.exceptions), ([(1, True)], 1))

    def test_fini_unsubscribes(self):
        self.start()
        self.mod.fini()
        self.assertEqual((self.game.synced.handlers, self.game.show_garage.handlers), ([], []))


class CutOffTest(ModTest):
    """A battle or the end of the client cuts off a request, which the server may have applied or not."""

    def start_asking(self, tank, value):
        self.start([tank], enabled=True)
        if value:
            self.game.hold_answers = True
            self.game.enter_garage()
        else:
            self.game.enter_garage()
            self.game.hold_answers = True
            self.switch(False)
        self.assertEqual(self.game.requests[-1], (tank.intCD, value))

    def cut_off(self, tank, value, applied):
        self.start_asking(tank, value)
        self.game.enter_battle(applied)
        self.assertEqual(tank.on, value == applied)
        self.game.hold_answers = False
        self.game.enter_garage()

    def test_turning_on_is_still_the_mods_work(self):
        for applied in (True, False):
            tank = Tank(int(applied))
            self.cut_off(tank, True, applied)
            self.assertTrue(tank.on)
            self.assertEqual(len(self.game.requests), 1 if applied else 2)
            self.switch(False)
            self.assertFalse(tank.on)
            self.switch(True)
            self.assertTrue(tank.on)

    def test_turning_off_is_still_the_mods_work(self):
        for applied in (True, False):
            tank = Tank(int(applied))
            self.cut_off(tank, False, applied)
            self.assertFalse(tank.on)
            self.assertEqual(len(self.game.requests), 2 if applied else 3)
            self.switch(True)
            self.assertTrue(tank.on)
            self.switch(False)
            self.assertFalse(tank.on)

    def test_client_that_died_while_asking(self):
        for applied in (True, False):
            tank = Tank(int(applied))
            self.start_asking(tank, True)
            tank.on = applied
            self.play([tank])
            self.assertTrue(tank.on)
            self.switch(False)
            self.assertFalse(tank.on)

    def test_mod_switched_while_a_request_is_pending(self):
        for value in (True, False):
            tank = Tank(int(value))
            self.start_asking(tank, value)
            self.switch(not value)
            self.game.hold_answers = False
            self.game.answer()
            self.game.run_timers()
            self.assertEqual(tank.on, not value)
            self.switch(value)
            self.assertEqual(tank.on, value)

    def test_mod_switched_during_the_battle_that_cut_the_request_off(self):
        for value in (True, False):
            for applied in (True, False):
                tank = Tank(2 * value + applied)
                self.start_asking(tank, value)
                self.game.enter_battle(applied)
                self.switch(not value)
                self.game.hold_answers = False
                self.game.enter_garage()
                self.assertEqual(tank.on, not value)
                self.switch(value)
                self.assertEqual(tank.on, value)


class SavingTest(ModTest):

    def setUp(self):
        super(SavingTest, self).setUp()
        self.rename = os.rename
        os.rename = self.rename_as_on_windows

    def tearDown(self):
        os.rename = self.rename
        super(SavingTest, self).tearDown()

    def rename_as_on_windows(self, source, target):
        if os.path.exists(target):
            raise OSError('the file exists')
        self.rename(source, target)

    def test_leaves_only_the_two_files(self):
        self.play([Tank(1), Tank(2)])
        self.switch(False)
        self.assertEqual(sorted(os.listdir(CONFIG_DIR)), ['config.json', 'tanks.json'])
        self.assertEqual(self.game.log.exceptions, 0)

    def test_client_that_died_while_saving_loses_nothing(self):
        tank = Tank(1)
        self.play([tank])
        self.rename(TANKS_PATH, TANKS_PATH + '.old')
        self.write(TANKS_PATH + '.new', '{"500"')
        self.play([tank])
        self.switch(False)
        self.assertFalse(tank.on)
        self.assertEqual(sorted(os.listdir(CONFIG_DIR)), ['config.json', 'tanks.json'])

    def test_old_file_left_beside_the_new_one_is_ignored(self):
        tank = Tank(1)
        self.play([tank])
        self.write(TANKS_PATH + '.old', '{}')
        self.play([tank])
        self.switch(False)
        self.assertFalse(tank.on)
        self.assertEqual(sorted(os.listdir(CONFIG_DIR)), ['config.json', 'tanks.json'])


class SettingsPageTest(ModTest):

    def test_works_with_either_page_and_without_one(self):
        for number, page in enumerate(('aslain', 'izeberg', None)):
            tank = Tank(number)
            self.play([tank], page=page)
            self.assertEqual((tank.on, self.game.api.callback is not None), (True, page is not None))
            self.assertEqual(self.game.log.exceptions, 0)

    def test_file_wins_over_what_the_page_saved(self):
        self.play([Tank(1)], enabled=False, saved_page={'enabled': True})
        self.assertEqual((self.game.api.shown, self.game.requests), ({'enabled': False}, []))


if __name__ == '__main__':
    unittest.main()
