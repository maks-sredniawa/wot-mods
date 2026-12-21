WIN, DEFEAT, DRAW = 'Victory', 'Defeat', 'Draw'


def from_results(results, tank_name):
    """The credits of one battle as the game's own battle report totals them, or None when they are missing."""
    vehicles = dict((intCD, personal) for intCD, personal in results['personal'].items()
                    if intCD != 'avatar' and personal)
    if not vehicles:
        return None
    earned = sum(personal['credits'] - personal['creditsToDraw'] for personal in vehicles.values())
    costs = sum(_costs(personal) for personal in vehicles.values())
    team = next(iter(vehicles.values()))['team']
    return {
        'tank': _tanks(vehicles, tank_name),
        'outcome': _outcome(results['common']['winnerTeam'], team),
        'earned': earned,
        'costs': costs,
        'profit': earned - costs,
    }


def without_costs(message_data, tank_name):
    """What the battle message alone tells: the earned credits, never a profit."""
    is_winner = message_data.get('isWinner', 0)
    return {
        'tank': _tanks(message_data.get('playerVehicles') or {}, tank_name),
        'outcome': WIN if is_winner > 0 else DEFEAT if is_winner < 0 else DRAW,
        'earned': message_data.get('credits', 0) - message_data.get('creditsToDraw', 0),
        'costs': None,
        'profit': None,
    }


def _costs(personal):
    return personal['autoRepairCost'] + _credits(personal['autoLoadCost']) + _credits(personal['autoEquipCost'])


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
