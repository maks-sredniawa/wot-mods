import json
import time
import weakref

from debug_utils import LOG_CURRENT_EXCEPTION

from gui.mods.maksforge_battle_profit.config import MAX_AGE_SECONDS

# A pop-up cut short by leaving the garage comes back, unless it was up long enough to read.
READ_SECONDS = 3.0


class Popups(object):
    """The pop-ups of one place, shown one after another by the views the game opens there."""

    def __init__(self, place, seconds):
        self._place = place
        self._seconds = seconds
        self._queue = []
        self._views = weakref.WeakSet()
        self._shown_at = None

    def show(self, battle_id, summary):
        self._queue.append((battle_id, summary, time.time()))
        if len(self._queue) == 1:
            self._render()

    def update(self, battle_id, summary):
        for index, (queued_id, _, queued_at) in enumerate(self._queue):
            if queued_id == battle_id:
                self._queue[index] = (battle_id, summary, queued_at)
                if index == 0:
                    self._render()
                return
        self.show(battle_id, summary)

    def attach(self, view):
        self._views.add(view)
        self._queue[:] = [entry for entry in self._queue if time.time() - entry[2] < MAX_AGE_SECONDS]
        self._render()

    def is_open(self):
        return bool(self._views)

    def detach(self, view):
        self._views.discard(view)
        if self._views:
            return
        if self._queue and self._shown_at is not None and time.time() - self._shown_at >= READ_SECONDS:
            self._queue.pop(0)
        self._shown_at = None

    def on_shown(self, battle_id):
        if self._queue and str(self._queue[0][0]) == battle_id:
            self._shown_at = time.time()

    def on_done(self, battle_id):
        if self._queue and str(self._queue[0][0]) == battle_id:
            self._queue.pop(0)
            self._render()

    def _content(self):
        if not self._queue:
            return ''
        battle_id, summary, _ = self._queue[0]
        # The id goes as text: an arena id is larger than the whole numbers JavaScript keeps exactly.
        return json.dumps(dict(summary, id=str(battle_id), seconds=self._seconds, place=self._place))

    def _render(self):
        self._shown_at = None
        content = self._content()
        for view in list(self._views):
            try:
                view.show(content)
            except Exception:
                LOG_CURRENT_EXCEPTION()


class GaragePopups(Popups):

    def __init__(self, seconds, on_opened):
        super(GaragePopups, self).__init__('garage', seconds)
        self._on_opened = on_opened
        self._skipped = set()

    def show(self, battle_id, summary):
        if battle_id not in self._skipped:
            super(GaragePopups, self).show(battle_id, summary)

    def skip(self, battle_id):
        self._skipped.add(battle_id)
        first = self._queue[0] if self._queue else None
        self._queue[:] = [entry for entry in self._queue if entry[0] != battle_id]
        if first and first not in self._queue:
            self._render()

    def attach(self, view):
        super(GaragePopups, self).attach(view)
        self._on_opened()


class BattlePopups(Popups):
    """Waits for the loading screen to go, and forgets what was not shown: the garage shows every battle anyway."""

    def __init__(self, seconds):
        super(BattlePopups, self).__init__('battle', seconds)
        self.visit = 0
        self._loaded = False

    def start(self):
        self._loaded = True
        self._render()

    def stop(self):
        self.visit += 1
        self._loaded = False
        del self._queue[:]

    def _content(self):
        return super(BattlePopups, self)._content() if self._loaded else ''
