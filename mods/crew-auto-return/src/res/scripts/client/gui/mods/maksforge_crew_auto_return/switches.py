BY_MOD = 'on, by the mod'
BY_PLAYER = 'on, by the player'
LEFT_OFF = 'off, by the player'


class Switches(object):
    """Remembers who set each tank's Auto Return, so the mod never overrules the player."""

    def __init__(self, known):
        self.known = dict(known)
        self._asked = {}

    def observe(self, tanks):
        """Learns from the switches as the game shows them. Returns whether anything new was learned."""
        before = dict(self.known)
        owned = set(tank.intCD for tank in tanks)
        for gone in set(self.known) - owned:
            del self.known[gone]
        for tank in tanks:
            if tank.lastCrew is None or self._is_stale(tank):
                continue
            state = self.known.get(tank.intCD)
            if tank.isAutoReturn and state not in (BY_MOD, BY_PLAYER):
                self.known[tank.intCD] = BY_PLAYER
            elif not tank.isAutoReturn and state in (BY_MOD, BY_PLAYER):
                self.known[tank.intCD] = LEFT_OFF
        return self.known != before

    def wanted(self, tanks, enabled):
        """The tanks whose switch the mod should change now."""
        return [tank for tank in tanks if tank.intCD not in self._asked and _can_change(tank) and (
            (enabled and not tank.isAutoReturn and tank.intCD not in self.known) or
            (not enabled and tank.isAutoReturn and self.known.get(tank.intCD) == BY_MOD))]

    def changed(self, tank_id, is_on):
        self._asked[tank_id] = is_on
        if is_on:
            self.known[tank_id] = BY_MOD
        else:
            self.known.pop(tank_id, None)

    def _is_stale(self, tank):
        """The game's own data follows a moment after the server's answer; until then the old value means nothing."""
        if tank.intCD not in self._asked:
            return False
        if self._asked[tank.intCD] != tank.isAutoReturn:
            return True
        del self._asked[tank.intCD]
        return False


def _can_change(tank):
    return tank.lastCrew is not None and not (
        tank.isCrewLocked or tank.isLocked or tank.rentalIsOver or tank.isOnlyForEventBattles
        or tank.isOnlyForBattleRoyaleBattles)
