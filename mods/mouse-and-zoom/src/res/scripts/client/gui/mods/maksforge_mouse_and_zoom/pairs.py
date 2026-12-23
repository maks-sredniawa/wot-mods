"""Keeps the bar and the typed number of one sensitivity equal while the player moves either of them."""
import time

ECHO_SECONDS = 1.0


class Pairs(object):

    def __init__(self, bar_ends, bar_of, set_control):
        self._names = list(bar_ends)
        self._bar_ends = bar_ends
        self._bar_of = bar_of
        self._set = set_control
        self._seen = {}
        self._sent = {}

    def start(self, values):
        self._seen = dict((control, round(values[control], 2)) for name in self._names for control in (name, self._bar_of(name)))
        self._sent = {}

    def on_change(self, values):
        for name in self._names:
            bar = self._bar_of(name)
            moved = [control for control in (name, bar) if self._is_moved(control, values)]
            for control in (name, bar):
                if control in values:
                    self._seen[control] = round(values[control], 2)
            if moved:
                value = self._seen[moved[0]]
                if moved[0] == name:
                    self._copy(min(value, self._bar_ends[name]), bar)
                else:
                    self._copy(value, name)

    def _is_moved(self, control, values):
        """The page answers late, so a value this class has just set comes back and is not the player's."""
        if control not in values:
            return False
        value = round(values[control], 2)
        return value != self._seen.get(control) and (control, value) not in self._recent()

    def _recent(self):
        now = time.time()
        self._sent = dict((sent, at) for sent, at in self._sent.items() if now - at < ECHO_SECONDS)
        return self._sent

    def _copy(self, value, control):
        self._sent[(control, value)] = time.time()
        self._set(control, value)
