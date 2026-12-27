import json
import time
import weakref

import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION

from gui.mods.maksforge_battle_profit.config import MAX_AGE_SECONDS

# A pop-up cut short by leaving the garage comes back, unless it was up long enough to read.
READ_SECONDS = 3.0
# The first check comes after the wait for the messages about what was paid (results.PAID_MESSAGES_SECONDS).
NOTICE_CHECK_SECONDS = 5.0
NOTICE_RECHECK_SECONDS = 1.0
PAGE_ANSWER_SECONDS = 2.0
MAX_NOTICE_HOLD_SECONDS = 120.0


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
        self._rendered_at = None
        self._held = {}
        self._leaving = False

    def start(self):
        self._loaded = True
        self._render()

    def stop(self):
        self.visit += 1
        self._loaded = False
        self._leaving = False
        del self._queue[:]
        self._held.clear()

    def leave(self):
        """The battle screen is about to close: the notices still held come now or never."""
        self._leaving = True
        held = sorted(self._held.values(), key=lambda entry: entry[1])
        self._held.clear()
        for release, _ in held:
            try:
                release()
            except Exception:
                LOG_CURRENT_EXCEPTION()

    def hold_notice(self, battle_id, release):
        """Keeps the game's own notice back; it comes after all when the pop-up of that battle does not appear."""
        if self._leaving:
            release()
            return
        held = (release, time.time())
        self._held[str(battle_id)] = held
        BigWorld.callback(NOTICE_CHECK_SECONDS, lambda: self._check_notice(str(battle_id), held))

    def on_shown(self, battle_id):
        super(BattlePopups, self).on_shown(battle_id)
        self._held.pop(battle_id, None)

    def _check_notice(self, battle_id, held):
        try:
            if self._held.get(battle_id) is not held:
                return
            release, since = held
            if time.time() - since < MAX_NOTICE_HOLD_SECONDS and self._may_still_appear(battle_id):
                BigWorld.callback(NOTICE_RECHECK_SECONDS, lambda: self._check_notice(battle_id, held))
                return
            del self._held[battle_id]
            release()
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def _may_still_appear(self, battle_id):
        if not self._loaded:
            return True
        if not self._views or battle_id not in [str(entry[0]) for entry in self._queue]:
            return False
        return self._shown_at is not None or time.time() - self._rendered_at < PAGE_ANSWER_SECONDS

    def _render(self):
        self._rendered_at = time.time()
        super(BattlePopups, self)._render()

    def _content(self):
        return super(BattlePopups, self)._content() if self._loaded else ''
