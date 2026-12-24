BY_MOD = 'on, by the mod'
BY_PLAYER = 'on, by the player'
LEFT_OFF = 'off, by the player'
TURNING_ON = 'being turned on by the mod'
TURNING_OFF = 'being turned off by the mod'


class Switches(object):
    """Remembers who set each tank's Auto Return, so the mod never overrules the player. One object per garage visit."""

    def __init__(self, known):
        self.known = dict(known)
        self._first_look = True

    def observe(self, tanks):
        """Learns from the switches as the game shows them. Returns whether anything new was learned."""
        before = dict(self.known)
        owned = set(tank.intCD for tank in tanks)
        for gone in set(self.known) - owned:
            del self.known[gone]
        for tank in tanks:
            if tank.lastCrew is not None:
                self._learn(tank)
        self._first_look = False
        return self.known != before

    def wanted(self, tanks, enabled):
        """The tanks whose switch the mod should change now."""
        return [tank for tank in tanks if _can_change(tank) and (
            (enabled and not tank.isAutoReturn and tank.intCD not in self.known) or
            (not enabled and tank.isAutoReturn and self.known.get(tank.intCD) == BY_MOD))]

    def turning(self, tank_id, is_on):
        self.known[tank_id] = TURNING_ON if is_on else TURNING_OFF

    def _learn(self, tank):
        state = self.known.get(tank.intCD)
        if state in (TURNING_ON, TURNING_OFF):
            self._settle(tank, state == TURNING_ON)
        elif tank.isAutoReturn and state not in (BY_MOD, BY_PLAYER):
            self.known[tank.intCD] = BY_PLAYER
        elif not tank.isAutoReturn and state in (BY_MOD, BY_PLAYER):
            self.known[tank.intCD] = LEFT_OFF

    def _settle(self, tank, asked_for):
        """During a visit the old value is late data or a refusal; on the first look the change never happened."""
        if tank.isAutoReturn != asked_for and not self._first_look:
            return
        if tank.isAutoReturn:
            self.known[tank.intCD] = BY_MOD
        else:
            del self.known[tank.intCD]


def _can_change(tank):
    return tank.lastCrew is not None and tank.activeInNationGroup and not (
        tank.isCrewLocked or tank.isLocked or tank.rentalIsOver or tank.isOnlyForEventBattles
        or tank.isOnlyForBattleRoyaleBattles)
