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


def personal(credits, repair, load, equip, team=1, to_draw=0, xp=0):
    return {'credits': credits, 'creditsToDraw': to_draw, 'autoRepairCost': repair, 'autoLoadCost': load, 'autoEquipCost': equip, 'team': team,
            'xp': xp}


def battle(winner=1, vehicles=None):
    return {'common': {'winnerTeam': winner},
            'personal': dict(vehicles or {55185: personal(205744, 16300, (10630, 0), (20000, 0, 0), xp=1432)}, avatar={'credits': 205744, 'xp': 1432})}


def message_data(arena_id=1, credits=205744, is_winner=1, tank=55185, xp=1432):
    return {'arenaUniqueID': arena_id, 'credits': credits, 'xp': xp, 'isWinner': is_winner, 'playerVehicles': {tank: {}}}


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
            'earned': 205744, 'costs': 46930, 'profit': 158814, 'xp': 1432,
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
        self.answer(1, battle(vehicles={67601: personal(1000, 100, (0, 0), (0, 0, 0), xp=300),
                                         55185: personal(500, 50, (0, 0), (0, 0, 0), xp=200)}))
        self.receive(message_data())
        self.assertEqual((self.content(view)['tank'], self.content(view)['profit']), ('2 tanks', 1350))
        self.assertEqual(self.content(view)['split'], {'repair': 150, 'ammunition': 0, 'consumables': 0})
        self.assertEqual(self.content(view)['xp'], 500)


class WaitingForCostsTest(ModTest):

    def test_earned_credits_are_never_shown_as_profit(self):
        self.start()
        view = self.game.open_garage()
        self.receive(message_data(is_winner=-1))
        self.assertIsNone(self.content(view))
        self.game.engine.advance(1.6)
        content = self.content(view)
        self.assertEqual((content['earned'], content['costs'], content['profit'], content['outcome']), (205744, None, None, 'Defeat'))
        self.assertEqual(content['xp'], 1432)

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
            'id': '1', 'place': 'battle', 'seconds': 5, 'tank': 'Kolczatka', 'outcome': 'Victory',
            'earned': 205744, 'costs': 46930, 'profit': 158814, 'xp': 1432, 'about': False})
        self.assertEqual(self.game.log.exceptions, 0)

    def earned_in_battle(self, credits, rewards, formatter=game_stubs.HolidayOpsFormatter()):
        self.start()
        self.game.formatters[game_stubs.BATTLE_RESULTS_TYPE] = formatter
        popup = self.load_battle().popup
        self.receive(dict(message_data(credits=credits), detailedRewards=rewards))
        self.game.engine.advance(3)
        return self.content(popup)['earned']

    def test_an_event_bonus_is_earned_too(self):
        self.assertEqual(self.earned_in_battle(42776, {'ho_battle': {'credits': 14751, 'xp': 505}}), 57527)
        self.assertEqual(self.game.log.exceptions, 0)

    def test_an_event_bonus_counts_in_the_experience_too(self):
        self.start()
        popup = self.load_battle().popup
        self.receive(dict(message_data(xp=1400), detailedRewards={'ho_battle': {'credits': 14751, 'xp': 505}}))
        self.game.engine.advance(3)
        self.assertEqual(self.content(popup)['xp'], 1905)

    def test_a_mission_reward_already_in_the_message_is_not_added_twice(self):
        rewards = {'ho_battle': {'credits': 11875}, 'daily mission': {'credits': 40000}}
        self.assertEqual(self.earned_in_battle(74438, rewards), 86313)

    def test_outside_events_the_message_counts_as_it_is(self):
        for rewards in ({'daily mission': {'credits': 40000}}, None):
            self.assertEqual(self.earned_in_battle(74438, rewards, game_stubs.BattleResultsFormatter()), 74438)
        self.assertEqual(self.game.log.exceptions, 0)

    def test_no_bonus_value_from_the_game_counts_as_zero(self):
        class NoValueFormatter(game_stubs.BattleResultsFormatter):

            def _getAdditionalBonusValue(self, detailedRewards, bonusName):
                return None

        self.start()
        self.game.formatters[game_stubs.BATTLE_RESULTS_TYPE] = NoValueFormatter()
        screen = self.load_battle()
        self.receive(message_data())
        self.game.engine.advance(3)
        content = self.content(screen.popup)
        self.assertEqual((content['earned'], content['xp']), (205744, 1432))
        self.leave(screen)
        garage = self.game.open_garage()
        self.game.engine.advance(1.6)
        content = self.content(garage)
        self.assertEqual((content['earned'], content['xp'], content['profit']), (205744, 1432, None))
        self.assertEqual(self.game.log.exceptions, 0)

    def test_a_missing_value_in_the_message_counts_as_zero(self):
        for key, shown in (('credits', (0, 1432, 'Victory')), ('creditsToDraw', (205744, 1432, 'Victory')),
                           ('xp', (205744, 0, 'Victory')), ('isWinner', (205744, 1432, 'Draw'))):
            self.start()
            screen = self.load_battle()
            self.receive(dict(message_data(), **{key: None}))
            self.game.engine.advance(3)
            in_battle = self.content(screen.popup)
            self.leave(screen)
            garage = self.game.open_garage()
            self.game.engine.advance(1.6)
            for content in (in_battle, self.content(garage)):
                self.assertEqual((content['earned'], content['xp'], content['outcome']), shown)
            self.assertEqual(self.game.log.exceptions, 0)
            self.mod.fini()

    def test_a_game_without_that_formatter_still_gets_the_pop_up(self):
        self.assertEqual(self.earned_in_battle(1000, {}, None), 1000)
        self.assertEqual(self.game.log.exceptions, 2)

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

    def test_a_message_around_the_end_of_the_loading_screen_shows_in_that_battle(self):
        self.start()
        popup = self.game.enter_battle().popup
        self.receive(message_data())
        self.game.engine.advance(1)
        self.game.battle_loaded()
        self.game.engine.advance(2)
        self.assertEqual(self.content(popup)['earned'], 205744)

    def leave(self, screen):
        screen.close()
        self.game.battle_left()
        self.game.engine.current = None

    def assert_only_the_garage_shows_it(self):
        self.answer(1, battle())
        garage = self.game.open_garage()
        self.assertEqual(self.content(garage)['profit'], 158814)
        self.finish(garage)
        garage.destroy()
        popup = self.load_battle().popup
        self.game.engine.advance(3)
        self.assertIsNone(self.content(popup))
        self.assertEqual(self.game.log.exceptions, 0)

    def test_a_message_just_before_leaving_does_not_come_up_in_a_later_battle(self):
        self.start()
        screen = self.load_battle()
        self.receive(message_data())
        self.game.engine.advance(1)
        self.leave(screen)
        self.game.engine.advance(5)
        self.assert_only_the_garage_shows_it()

    def test_nor_does_one_on_the_way_back_to_the_garage(self):
        self.start()
        self.leave(self.load_battle())
        self.receive(message_data())
        self.game.engine.advance(5)
        self.assert_only_the_garage_shows_it()

    def test_nor_does_one_still_waiting_for_payments_when_that_battle_starts(self):
        self.start()
        screen = self.load_battle()
        self.receive(message_data())
        self.leave(screen)
        self.assert_only_the_garage_shows_it()

    def test_it_can_be_switched_off(self):
        self.start({'battle_popup': False})
        screen = self.game.enter_battle()
        self.game.battle_loaded()
        self.receive(message_data())
        self.game.engine.advance(3)
        self.assertIsNone(screen.popup)
        self.assertEqual(self.game.log.exceptions, 0)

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


class GameNoticeTest(ModTest):

    def start(self, *args):
        super(GameNoticeTest, self).start(*args)
        importlib.import_module('gui.mods.maksforge_battle_profit.popups').time = type(
            'Clock', (), {'time': lambda _: self.game.engine.now})()

    def load_battle(self):
        screen = self.game.enter_battle()
        self.game.battle_loaded()
        return screen

    def leave(self, screen):
        screen.close()
        self.game.battle_left()
        self.game.engine.current = None

    def notice(self, arena_id=1):
        message = game_stubs.Message(message_data(arena_id))
        self.game.messages(7, message)
        self.game.notifier.resultsNotificationReceived(message)
        return message

    def shown_in(self, popup):
        popup.viewModel.onShown({'id': self.content(popup)['id']})

    def test_the_games_own_notice_shows_at_once_where_there_is_no_pop_up(self):
        self.start()
        first = self.notice(1)
        self.assertEqual(self.game.notices, [first])
        self.load_battle().close()
        second = self.notice(2)
        self.assertEqual(self.game.notices, [first, second])

    def test_the_pop_up_on_screen_replaces_the_games_own_notice(self):
        self.start()
        popup = self.load_battle().popup
        self.notice()
        self.game.engine.advance(3)
        self.shown_in(popup)
        self.finish(popup)
        self.game.engine.advance(200)
        self.assertEqual((self.game.notices, self.game.log.exceptions), ([], 0))

    def test_the_games_own_notice_shows_when_the_pop_up_never_appears(self):
        self.start()
        self.load_battle()
        message = self.notice()
        self.game.engine.advance(4)
        self.assertEqual(self.game.notices, [])
        self.game.engine.advance(3)
        self.assertEqual(self.game.notices, [message])
        self.game.engine.advance(200)
        self.assertEqual(self.game.notices, [message])

    def test_one_battle_on_screen_does_not_hide_the_notice_of_another(self):
        self.start()
        popup = self.load_battle().popup
        self.notice(1)
        second = self.notice(2)
        self.game.engine.advance(3)
        self.shown_in(popup)
        self.game.engine.advance(5)
        self.assertEqual(self.game.notices, [])
        self.finish(popup)
        self.game.engine.advance(5)
        self.assertEqual(self.game.notices, [second])

    def test_the_games_own_notice_shows_when_the_pop_up_closes_first(self):
        self.start()
        screen = self.load_battle()
        message = self.notice()
        screen.close()
        self.game.engine.advance(6)
        self.assertEqual(self.game.notices, [message])

    def test_the_games_own_notice_waits_for_the_loading_screen_with_the_pop_up(self):
        self.start()
        popup = self.game.enter_battle().popup
        self.notice()
        self.game.engine.advance(30)
        self.game.battle_loaded()
        self.game.engine.advance(1)
        self.assertEqual(self.game.notices, [])
        self.shown_in(popup)
        self.game.engine.advance(200)
        self.assertEqual(self.game.notices, [])

    def test_the_games_own_notice_is_never_held_for_good(self):
        self.start()
        self.game.enter_battle()
        message = self.notice()
        self.game.engine.advance(130)
        self.assertEqual(self.game.notices, [message])

    def test_a_held_notice_does_not_come_up_in_a_later_battle(self):
        self.start()
        screen = self.load_battle()
        self.notice()
        self.leave(screen)
        self.load_battle()
        self.game.engine.advance(200)
        self.assertEqual((self.game.notices, self.game.log.exceptions), ([], 0))

    def test_leaving_before_the_pop_up_appears_shows_the_games_own_notices(self):
        self.start()
        screen = self.load_battle()
        first = self.notice(1)
        self.game.engine.advance(1)
        second = self.notice(2)
        self.game.leaving_battle()
        self.assertEqual(self.game.notices, [first, second])
        late = self.notice(3)
        self.assertEqual(self.game.notices, [first, second, late])
        self.game.engine.advance(6)
        self.assertEqual(self.game.notices, [first, second, late])
        self.leave(screen)
        self.load_battle()
        self.game.engine.advance(200)
        self.assertEqual((self.game.notices, self.game.log.exceptions), ([first, second, late], 0))

    def test_a_notice_that_fails_while_leaving_does_not_lose_the_next_one(self):
        def fail():
            raise ValueError('the notice failed')

        self.start()
        self.load_battle()
        importlib.import_module('gui.mods.maksforge_battle_profit.results')._popups['battle'].hold_notice(1, fail)
        self.game.engine.advance(1)
        second = self.notice(2)
        self.game.leaving_battle()
        self.assertEqual((self.game.notices, self.game.log.exceptions), ([second], 1))

    def test_leaving_after_the_pop_up_appeared_does_not_bring_the_notice_back(self):
        self.start()
        popup = self.load_battle().popup
        self.notice()
        self.game.engine.advance(3)
        self.shown_in(popup)
        self.game.leaving_battle()
        self.assertEqual(self.game.notices, [])

    def test_notices_are_held_again_in_the_battle_after_that(self):
        self.start()
        screen = self.load_battle()
        self.game.leaving_battle()
        self.leave(screen)
        self.load_battle()
        self.notice()
        self.assertEqual(self.game.notices, [])

    def test_the_same_signal_on_the_way_into_a_battle_changes_nothing(self):
        self.start()
        self.game.leaving_battle()
        self.load_battle()
        self.notice()
        self.assertEqual(self.game.notices, [])

    def test_the_games_own_notice_can_stay(self):
        for config in ({'hide_game_notice': False}, {'battle_popup': False}):
            shutil.rmtree('mods', ignore_errors=True)
            self.start(config)
            self.load_battle()
            message = self.notice()
            self.assertEqual(self.game.notices, [message])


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


class FailingInsideTheGameTest(ModTest):

    def break_down(self, *args):
        raise ValueError('the mod failed')

    def battle_popups(self):
        return importlib.import_module('gui.mods.maksforge_battle_profit.results')._popups['battle']

    def test_a_screen_with_unknown_children_keeps_them(self):
        self.start()
        self.game.shown_results[1] = battle()
        for screen in (self.game.hud, self.game.results_screen):
            for children in (None, [1, 2]):
                screen.children = children
                self.game.log.exceptions = 0
                self.assertIs(screen()._getChildComponents(), children)
                self.assertEqual(self.game.log.exceptions, 1)

    def test_a_screen_the_mod_cannot_add_to_keeps_its_own_children(self):
        self.start()
        self.assertIs(self.game.results_screen()._getChildComponents(), self.game.results_screen.children)
        self.assertEqual(self.game.log.exceptions, 1)

    def test_the_games_own_notice_still_shows(self):
        self.start()
        self.battle_popups().is_open = self.break_down
        message = game_stubs.Message(message_data())
        self.game.notifier.resultsNotificationReceived(message)
        self.assertEqual((self.game.notices, self.game.log.exceptions), ([message], 1))

    def test_moving_between_the_garage_and_a_battle_goes_on(self):
        self.start()
        popups = self.battle_popups()
        popups.start = popups.leave = popups.stop = self.break_down
        for moved in (self.game.battle_loaded, self.game.leaving_battle, self.game.battle_left, self.game.lobby_left):
            self.game.log.exceptions = 0
            moved()
            self.assertEqual(self.game.log.exceptions, 1)

    def test_the_results_screen_still_opens(self):
        self.start()
        self.game.shown_results[1] = battle()
        importlib.import_module('gui.mods.maksforge_battle_profit.views').ResultsView.show = self.break_down
        self.game.results_screen().open()
        self.assertEqual(self.game.log.exceptions, 1)

    def test_the_games_own_failures_are_not_hidden(self):
        self.start()
        self.game.hud.children = property(self.break_down)
        self.assertRaises(ValueError, self.game.hud()._getChildComponents)
        self.assertEqual(self.game.log.exceptions, 0)


class StartTest(ModTest):

    def test_first_start_writes_default_config(self):
        self.start()
        with open(CONFIG_PATH) as f:
            self.assertEqual(json.load(f), {
                'enabled': True, 'seconds': 6, 'battle_popup': True, 'battle_seconds': 5,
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
        self.assertEqual((self.game.messages.handlers, self.game.lobby_left.handlers, self.game.leaving_battle.handlers,
                          self.game.bus.listeners), ([], [], [], []))


if __name__ == '__main__':
    unittest.main()
