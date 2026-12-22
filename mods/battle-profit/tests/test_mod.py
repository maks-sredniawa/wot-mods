"""Runs the mod against stubbed game modules (Python 2.7 or 3). The battles' credits and costs are from real ones."""
import importlib
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import game_stubs

CONFIG_PATH = os.path.join('mods', 'configs', 'maksforge.battle_profit', 'config.json')
BIG_ARENA_ID = 2374812188556224233


def personal(credits, repair, load, equip, team=1, to_draw=0):
    return {'credits': credits, 'creditsToDraw': to_draw, 'autoRepairCost': repair, 'autoLoadCost': load, 'autoEquipCost': equip, 'team': team}


def battle(winner=1, vehicles=None):
    return {'common': {'winnerTeam': winner},
            'personal': dict(vehicles or {55185: personal(205744, 16300, (10630, 0), (20000, 0, 0))}, avatar={'credits': 205744})}


def message_data(arena_id=1, credits=205744, is_winner=1, tank=55185):
    return {'arenaUniqueID': arena_id, 'credits': credits, 'isWinner': is_winner, 'playerVehicles': {tank: {}}}


def with_later_clock(module, seconds):
    now = module.time.time() + seconds
    module.time = type('Clock', (), {'time': staticmethod(lambda: now)})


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

    def start(self, config=None, gameface=True):
        self.game = game_stubs.Game(gameface)
        if config is not None:
            os.makedirs(os.path.dirname(CONFIG_PATH))
            with open(CONFIG_PATH, 'w') as f:
                f.write(config if isinstance(config, str) else json.dumps(config))
        self.mod = importlib.import_module('gui.mods.mod_maksforge_battle_profit')
        self.mod.init()

    def answer(self, arena_id, results, code=1):
        self.game.engine.account.battleResultsCache.answers[arena_id] = (code, results)

    def receive(self, data, **kwargs):
        self.game.messages(7, game_stubs.Message(data, **kwargs))

    def content(self, view):
        text = view.viewModel.getContent()
        return json.loads(text) if text else None

    def show_for(self, view, seconds):
        view.viewModel.onShown({'id': self.content(view)['id']})
        with_later_clock(importlib.import_module('gui.mods.maksforge_battle_profit.popups'), seconds)

    def finish(self, view):
        view.viewModel.onDone({'id': self.content(view)['id']})


class ProfitTest(ModTest):

    def test_profit_is_what_is_left_after_repair_ammo_and_consumables(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data())
        self.assertEqual(self.content(view), {
            'id': '1', 'place': 'garage', 'seconds': 6, 'tank': 'Kolczatka', 'outcome': 'Victory',
            'earned': 205744, 'costs': 46930, 'profit': 158814,
            'split': {'repair': 16300, 'ammunition': 10630, 'consumables': 20000}})
        self.assertEqual(self.game.log.exceptions, 0)

    def test_costs_above_the_income_are_a_loss(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle(winner=2, vehicles={67601: personal(30000, 21500, (4036, 0), (20000, 0, 0))}))
        self.receive(message_data())
        self.assertEqual((self.content(view)['profit'], self.content(view)['outcome']), (-15536, 'Defeat'))

    def test_gold_and_bonds_spent_are_not_credits(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle(vehicles={67601: personal(1000, 0, (100, 50), (200, 7, 9))}))
        self.receive(message_data())
        self.assertEqual(self.content(view)['costs'], 300)

    def test_two_real_battles_add_up_to_the_change_in_the_players_balance(self):
        self.start()
        profit = importlib.import_module('gui.mods.maksforge_battle_profit.profit')
        battles = ({55185: personal(166084, 11110, (10143, 0), (20000, 0, 0))},
                   {67601: personal(97253, 21400, (9081, 0), (20000, 0, 0))})
        total = sum(profit.from_results(battle(vehicles=v), str)['profit'] for v in battles)
        self.assertEqual(total, 171603)

    def test_credits_the_game_takes_back_are_not_earned(self):
        self.start()
        view = self.game.open_garage()
        self.receive(dict(message_data(credits=1000), creditsToDraw=200))
        self.game.engine.advance(1.6)
        self.assertEqual(self.content(view)['earned'], 800)
        self.answer(1, battle(vehicles={67601: personal(1000, 100, (0, 0), (0, 0, 0), to_draw=200)}))
        self.game.engine.advance(2)
        self.assertEqual((self.content(view)['earned'], self.content(view)['profit']), (800, 700))

    def test_no_winner_is_a_draw(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle(winner=0))
        self.receive(message_data())
        self.assertEqual(self.content(view)['outcome'], 'Draw')

    def test_several_tanks_are_added_up(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle(vehicles={67601: personal(1000, 100, (0, 0), (0, 0, 0)), 55185: personal(500, 50, (0, 0), (0, 0, 0))}))
        self.receive(message_data())
        self.assertEqual((self.content(view)['tank'], self.content(view)['profit']), ('2 tanks', 1350))
        self.assertEqual(self.content(view)['split'], {'repair': 150, 'ammunition': 0, 'consumables': 0})


class WaitingForCostsTest(ModTest):

    def test_earned_credits_are_never_shown_as_profit(self):
        self.start()
        view = self.game.open_garage()
        self.receive(message_data(is_winner=-1))
        self.assertIsNone(self.content(view))
        self.game.engine.advance(1.6)
        content = self.content(view)
        self.assertEqual((content['earned'], content['costs'], content['profit'], content['outcome']), (205744, None, None, 'Defeat'))

    def test_the_same_pop_up_gets_the_profit_when_the_costs_arrive(self):
        self.start()
        view = self.game.open_garage()
        self.receive(message_data())
        self.game.engine.advance(1.6)
        self.answer(1, battle())
        self.game.engine.advance(2)
        self.assertEqual((self.content(view)['id'], self.content(view)['profit']), ('1', 158814))
        self.finish(view)
        self.assertIsNone(self.content(view))

    def test_costs_that_come_after_the_pop_up_closed_open_it_again(self):
        self.start()
        view = self.game.open_garage()
        self.receive(message_data())
        self.game.engine.advance(1.6)
        self.finish(view)
        self.answer(1, battle())
        self.game.engine.advance(2)
        self.assertEqual(self.content(view)['profit'], 158814)

    def test_the_game_gets_its_results_screen_first(self):
        self.start()
        cache = self.game.engine.account.battleResultsCache
        cache.latency = 3
        self.answer(1, battle())
        self.receive(message_data())
        view = self.game.open_garage(results_processed=False)
        game_answers = []
        cache.get(1, lambda code, results: game_answers.append(code))
        self.game.engine.advance(3)
        self.assertEqual((game_answers, cache.asked), ([1], [1]))
        self.game.results_processed()
        self.game.engine.advance(3)
        self.assertEqual(self.content(view)['profit'], 158814)

    def test_without_the_games_signal_it_asks_after_a_while(self):
        self.start()
        self.answer(1, battle())
        self.receive(message_data())
        view = self.game.open_garage(results_processed=False)
        self.game.engine.advance(9)
        self.assertIsNone(self.content(view))
        self.game.engine.advance(1)
        self.assertEqual(self.content(view)['profit'], 158814)

    def test_the_wait_starts_again_after_every_battle(self):
        self.start()
        garage = self.game.open_garage()
        garage.destroy()
        self.game.enter_battle()
        self.game.engine.current = self.game.engine.account
        self.receive(message_data())
        self.assertEqual(self.game.engine.account.battleResultsCache.asked, [])

    def test_a_battle_whose_results_screen_opened_shows_in_the_next_garage(self):
        self.start()
        self.answer(1, battle())
        self.receive(message_data())
        self.game.open_garage(results_processed=False).destroy()
        self.game.results_processed()
        self.game.engine.advance(60)
        self.assertEqual(self.content(self.game.open_garage(results_processed=False))['profit'], 158814)

    def test_it_stops_asking_after_a_while(self):
        self.start()
        self.game.open_garage()
        self.receive(message_data())
        self.game.engine.advance(600)
        self.assertEqual(len(self.game.engine.account.battleResultsCache.asked), 15)

    def test_a_battle_that_ends_during_the_next_one_shows_in_the_garage(self):
        self.start()
        self.game.enter_battle()
        self.answer(1, battle())
        self.receive(message_data())
        self.game.engine.advance(300)
        view = self.game.open_garage()
        self.assertEqual(self.content(view)['profit'], 158814)
        self.assertEqual(self.game.log.exceptions, 0)


class PopUpTest(ModTest):

    def test_battles_show_one_after_another(self):
        self.start()
        self.game.enter_battle()
        for arena_id in (9, 3):
            self.answer(arena_id, battle())
            self.receive(message_data(arena_id))
        view = self.game.open_garage()
        self.assertEqual(self.content(view)['id'], '9')
        self.finish(view)
        self.assertEqual(self.content(view)['id'], '3')

    def test_the_battle_id_survives_javascript(self):
        self.start()
        view = self.game.open_garage()
        self.answer(BIG_ARENA_ID, battle())
        self.receive(message_data(BIG_ARENA_ID))
        self.assertEqual(self.content(view)['id'], '2374812188556224233')

    def test_the_same_message_twice_is_one_pop_up(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data())
        self.receive(message_data())
        self.finish(view)
        self.assertIsNone(self.content(view))

    def test_old_messages_sent_again_after_a_restart_are_ignored(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data(), sentTime=time.time() - 3600)
        self.assertIsNone(self.content(view))

    def test_other_messages_are_ignored(self):
        self.start()
        self.game.open_garage()
        self.receive(message_data(), type=5)
        self.receive(None)
        self.assertEqual(self.game.engine.account.battleResultsCache.asked, [])

    def test_leaving_the_garage_at_once_shows_it_again_later(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data())
        self.show_for(view, 1)
        view.destroy()
        popups = importlib.import_module('gui.mods.maksforge_battle_profit.popups')
        with_later_clock(popups, 60)
        self.assertEqual(self.content(self.game.open_garage())['id'], '1')

    def test_battles_from_long_ago_are_dropped(self):
        self.start()
        self.game.open_garage().destroy()
        self.answer(1, battle())
        self.receive(message_data())
        with_later_clock(importlib.import_module('gui.mods.maksforge_battle_profit.popups'), 3600)
        self.assertIsNone(self.content(self.game.open_garage()))

    def test_a_pop_up_already_read_does_not_come_back(self):
        self.start()
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data())
        self.show_for(view, 4)
        view.destroy()
        self.assertIsNone(self.content(self.game.open_garage()))


class DuringTheNextBattleTest(ModTest):

    def pay(self, tank, kind, credits, result=0):
        self.receive({'vehTypeCD': tank, 'typeID': kind, 'result': result, 'cost': (-credits, 0)},
                     type=game_stubs.MAINTENANCE_TYPE)

    def load_battle(self):
        screen = self.game.enter_battle()
        self.game.battle_loaded()
        return screen

    def play(self, arena_id, costs_from=None):
        self.answer(arena_id, costs_from or battle())
        self.receive(message_data(arena_id))

    def test_the_reported_payments_give_the_profit(self):
        self.start()
        popup = self.load_battle().popup
        self.pay(55185, 1, 16300)
        self.receive(message_data())
        self.pay(55185, 2, 10630)
        self.pay(55185, 3, 20000)
        self.pay(55185, 4, 999)
        self.pay(67601, 1, 5000)
        self.assertIsNone(self.content(popup))
        self.game.engine.advance(3)
        self.assertEqual(self.content(popup), {
            'id': '1', 'place': 'battle', 'seconds': 4, 'tank': 'Kolczatka', 'outcome': 'Victory',
            'earned': 205744, 'costs': 46930, 'profit': 158814, 'about': True})
        self.assertEqual(self.game.log.exceptions, 0)

    def end_during_the_next_battle(self, arena_id, reported, earned):
        screen = self.load_battle()
        self.pay(55185, 1, 43950)
        self.answer(arena_id, battle(vehicles={55185: personal(earned, 43950, (0, 0), (0, 0, 0))}))
        self.receive(message_data(arena_id, credits=reported))
        self.game.engine.advance(3)
        content = self.content(screen.popup)
        screen.close()
        self.game.battle_left()
        self.game.open_garage().destroy()
        self.game.engine.advance(20)
        return content

    def test_the_bonus_missing_from_the_message_is_learned_from_the_last_battle(self):
        self.start()
        self.end_during_the_next_battle(1, 10192, 13707)
        content = self.end_during_the_next_battle(2, 34725, 46699)
        self.assertLess(abs(content['earned'] - 46699), 5)
        self.assertGreater(content['profit'], 0)
        self.assertTrue(content['about'])
        self.assertEqual(self.game.log.exceptions, 0)

    def test_without_a_missing_bonus_the_profit_is_exact(self):
        self.start()
        self.end_during_the_next_battle(1, 50000, 50000)
        content = self.end_during_the_next_battle(2, 60000, 60000)
        self.assertEqual((content['profit'], content['about']), (16050, False))

    def test_the_bonus_outlives_a_restart(self):
        self.start()
        self.end_during_the_next_battle(1, 10000, 15000)
        self.mod.fini()
        self.start()
        self.assertEqual(self.end_during_the_next_battle(2, 20000, 30000)['earned'], 30000)

    def test_payments_that_failed_do_not_count(self):
        self.start()
        popup = self.load_battle().popup
        self.pay(55185, 1, 16300)
        self.pay(55185, 2, 10630, result=1)
        self.receive(message_data())
        self.game.engine.advance(3)
        self.assertEqual(self.content(popup)['costs'], 16300)

    def test_without_reports_the_tanks_usual_costs_give_an_estimate(self):
        self.start()
        self.game.open_garage().destroy()
        self.play(1)
        self.play(2, battle(vehicles={55185: personal(205744, 0, (0, 0), (0, 0, 0))}))
        popup = self.load_battle().popup
        self.receive(message_data(3))
        self.game.engine.advance(3)
        content = self.content(popup)
        self.assertEqual((content['costs'], content['about']), (23465, True))

    def test_usual_costs_outlive_a_restart(self):
        self.start()
        self.game.open_garage()
        self.play(1)
        self.mod.fini()
        self.start()
        popup = self.load_battle().popup
        self.receive(message_data(2))
        self.game.engine.advance(3)
        self.assertEqual((self.content(popup)['costs'], self.content(popup)['about']), (46930, True))

    def test_a_tank_with_no_known_costs_shows_no_profit(self):
        self.start()
        popup = self.load_battle().popup
        self.receive(message_data())
        self.game.engine.advance(3)
        content = self.content(popup)
        self.assertEqual((content['earned'], content['profit'], content['about']), (205744, None, False))

    def test_it_waits_for_the_loading_screen(self):
        self.start()
        popup = self.game.enter_battle().popup
        self.receive(message_data())
        self.game.engine.advance(30)
        self.assertIsNone(self.content(popup))
        self.game.battle_loaded()
        self.assertEqual(self.content(popup)['earned'], 205744)

    def test_the_garage_still_shows_the_exact_profit(self):
        self.start()
        screen = self.load_battle()
        self.play(1)
        self.game.engine.advance(3)
        self.finish(screen.popup)
        screen.close()
        self.game.battle_left()
        self.assertEqual(self.content(self.game.open_garage())['profit'], 158814)

    def test_what_was_not_shown_does_not_come_up_in_a_later_battle(self):
        self.start()
        screen = self.game.enter_battle()
        self.receive(message_data())
        self.game.engine.advance(3)
        screen.close()
        self.game.battle_left()
        self.assertIsNone(self.content(self.load_battle().popup))

    def test_it_can_be_switched_off(self):
        self.start({'battle_popup': False})
        screen = self.game.enter_battle()
        self.game.battle_loaded()
        self.receive(message_data())
        self.game.engine.advance(3)
        self.assertIsNone(screen.popup)
        self.assertEqual(self.game.log.exceptions, 0)

    def test_the_games_own_notice_shows_only_where_the_pop_up_cannot(self):
        self.start()
        self.game.notifier.resultsNotificationReceived('no pop-up here')
        screen = self.load_battle()
        self.game.notifier.resultsNotificationReceived('hidden')
        screen.close()
        self.game.notifier.resultsNotificationReceived('no pop-up again')
        self.assertEqual(self.game.notices, ['no pop-up here', 'no pop-up again'])

    def test_the_games_own_notice_can_stay(self):
        for config in ({'hide_game_notice': False}, {'battle_popup': False}):
            shutil.rmtree('mods', ignore_errors=True)
            self.start(config)
            self.load_battle()
            self.game.notifier.resultsNotificationReceived('kept')
            self.assertEqual(self.game.notices, ['kept'])

    def test_an_unreadable_history_is_ignored(self):
        self.start()
        self.mod.fini()
        with open(os.path.join(os.path.dirname(CONFIG_PATH), 'costs.json'), 'w') as f:
            f.write('nonsense')
        self.start()
        popup = self.load_battle().popup
        self.receive(message_data())
        self.game.engine.advance(3)
        self.assertIsNone(self.content(popup)['profit'])


class ResultsScreenTest(ModTest):

    def test_it_gets_the_profit_of_the_battle_on_screen(self):
        self.start()
        self.game.shown_results[1] = battle()
        view = self.game.results_screen().open()
        content = self.content(view)
        self.assertEqual((content['earned'], content['costs'], content['profit']), (205744, 46930, 158814))

    def see_results(self, arena_id=1):
        self.game.shown_results[arena_id] = battle()
        screen = self.game.results_screen()
        screen.arenaUniqueID = arena_id
        view = screen.open()
        view.viewModel.onShown({})
        return screen

    def test_a_battle_seen_there_does_not_pop_up_in_the_garage(self):
        self.start()
        self.answer(1, battle())
        self.receive(message_data())
        self.game.open_garage().destroy()
        self.see_results().close()
        self.assertIsNone(self.content(self.game.open_garage()))
        self.assertEqual(self.game.log.exceptions, 0)

    def test_nor_when_its_costs_come_in_later(self):
        self.start()
        self.receive(message_data())
        view = self.game.open_garage()
        self.see_results()
        self.answer(1, battle())
        self.game.engine.advance(10)
        self.assertIsNone(self.content(view))
        self.assertIn('profit 158814', self.game.log.notes[-1])

    def test_it_takes_away_the_pop_up_already_showing_but_no_other(self):
        self.start()
        view = self.game.open_garage()
        for arena_id in (1, 2):
            self.answer(arena_id, battle())
            self.receive(message_data(arena_id))
        self.see_results(1)
        self.assertEqual(self.content(view)['id'], '2')
        self.see_results(3)
        self.assertEqual(self.content(view)['id'], '2')

    def test_a_results_screen_that_did_not_show_the_profit_leaves_the_pop_up(self):
        self.start()
        self.game.shown_results[1] = battle()
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data())
        self.game.results_screen().open()
        self.assertEqual(self.content(view)['profit'], 158814)

    def test_the_game_keeps_its_own_screen_when_the_battle_is_unreadable(self):
        self.start()
        screen = self.game.results_screen()
        self.assertEqual(screen._getChildComponents(), {5: None})
        self.assertEqual(self.game.log.exceptions, 1)

    def test_it_can_be_switched_off(self):
        self.start({'results_screen': False})
        self.game.shown_results[1] = battle()
        self.assertIsNone(self.game.results_screen().open())


class StartTest(ModTest):

    def test_first_start_writes_default_config(self):
        self.start()
        with open(CONFIG_PATH) as f:
            self.assertEqual(json.load(f), {
                'enabled': True, 'seconds': 6, 'battle_popup': True, 'battle_seconds': 4,
                'hide_game_notice': True, 'results_screen': True})

    def test_seconds_come_from_the_config(self):
        self.start({'seconds': 10, 'typo': 1})
        view = self.game.open_garage()
        self.answer(1, battle())
        self.receive(message_data())
        self.assertEqual(self.content(view)['seconds'], 10)

    def test_unusable_seconds_fall_back_to_the_default(self):
        for value in ('8', 0, -1, 61, True, None):
            shutil.rmtree('mods', ignore_errors=True)
            self.start({'seconds': value})
            view = self.game.open_garage()
            self.answer(1, battle())
            self.receive(message_data())
            self.assertEqual(self.content(view)['seconds'], 6)

    def test_disabled_does_nothing(self):
        self.start({'enabled': False})
        self.assertEqual((self.game.presenters, self.game.messages.handlers), ({}, []))

    def test_broken_config_falls_back_to_defaults(self):
        self.start('{not json')
        self.assertEqual((len(self.game.messages.handlers), self.game.log.exceptions), (1, 1))

    def test_without_openwg_gameface_it_stays_off_and_says_why(self):
        self.start(gameface=False)
        self.assertEqual(self.game.messages.handlers, [])
        self.assertIn('OpenWG Gameface is not installed', self.game.log.errors[0])

    def test_fini_unsubscribes(self):
        self.start()
        self.mod.fini()
        self.assertEqual((self.game.messages.handlers, self.game.lobby_left.handlers, self.game.bus.listeners), ([], [], []))


if __name__ == '__main__':
    unittest.main()
