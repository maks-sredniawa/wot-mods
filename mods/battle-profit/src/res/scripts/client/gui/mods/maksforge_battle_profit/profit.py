WIN, DEFEAT, DRAW = 'Victory', 'Defeat', 'Draw'


def from_results(results, tank_name):
    """The credits and experience of one battle as the game's own battle report totals them, or None when they are missing."""
    vehicles = dict((intCD, personal) for intCD, personal in results['personal'].items()
                    if intCD != 'avatar' and personal)
    if not vehicles:
        return None
    earned = sum(personal['credits'] - personal['creditsToDraw'] for personal in vehicles.values())
    split = {
        'repair': sum(personal['autoRepairCost'] for personal in vehicles.values()),
        'ammunition': sum(_credits(personal['autoLoadCost']) for personal in vehicles.values()),
        'consumables': sum(_credits(personal['autoEquipCost']) for personal in vehicles.values()),
    }
    costs = sum(split.values())
    team = next(iter(vehicles.values()))['team']
    return {
        'tank': _tanks(vehicles, tank_name),
        'outcome': _outcome(results['common']['winnerTeam'], team),
        'earned': earned,
        'costs': costs,
        'split': split,
        'profit': earned - costs,
        'xp': sum(personal['xp'] for personal in vehicles.values()),
    }


def only_tank(vehicles):
    """The one tank of a battle, or None when there were several."""
    tanks = [intCD for intCD in vehicles if intCD != 'avatar']
    return tanks[0] if len(tanks) == 1 else None


def from_message(message_data, tank_name, event_bonus, costs=None):
    """What the battle message tells. It has no costs, so without them there is no profit either.

    An event's bonus (such as Holiday Ops') is not in the message's sums; event_bonus gives it for 'credits' or 'xp'."""
    def value(key):
        return message_data.get(key) or 0

    is_winner = value('isWinner')
    earned = value('credits') - value('creditsToDraw') + event_bonus('credits')
    return {
        'tank': _tanks(message_data.get('playerVehicles') or {}, tank_name),
        'outcome': WIN if is_winner > 0 else DEFEAT if is_winner < 0 else DRAW,
        'earned': earned,
        'costs': costs,
        'profit': None if costs is None else earned - costs,
        'xp': value('xp') + event_bonus('xp'),
    }


def _credits(price):
    return price[0] if price else 0


def _outcome(winner_team, team):
    if not winner_team:
        return DRAW
    return WIN if winner_team == team else DEFEAT


def _tanks(vehicles, tank_name):
    if len(vehicles) == 1:
        return tank_name(next(iter(vehicles)))
    return '%d tanks' % len(vehicles) if vehicles else ''
