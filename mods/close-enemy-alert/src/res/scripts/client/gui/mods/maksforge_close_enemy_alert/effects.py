from gui.Scaleform.daapi.view.battle.shared.minimap import settings as minimap

# The full class name keeps XVM from swapping in its own circles, which would draw every XVM range around the enemy.
RINGS = 'net.wg.gui.battle.views.minimap.components.entries.personal.ViewRangeCirclesMinimapEntry'
MAP_WIDTH = 1000
MINIMAP_PIXELS = (210, 260, 310, 390, 490, 610)
WHITE = 0xFFFFFF
AMBER = 0xFFB020
OPAQUE = 100

_CIRCLES = minimap.VIEW_RANGE_CIRCLES_AS3_DESCR
CIRCLES = (
    (_CIRCLES.AS_ADD_MAX_DRAW_CIRCLE, _CIRCLES.AS_DEL_MAX_DRAW_CIRCLE),
    (_CIRCLES.AS_ADD_MAX_VIEW_CIRCLE, _CIRCLES.AS_DEL_MAX_VIEW_CIRCLE),
    (_CIRCLES.AS_ADD_MIN_SPOTTING_CIRCLE, _CIRCLES.AS_DEL_MIN_SPOTTING_CIRCLE),
)


class SonarRings(object):
    """White rings that close in on the enemy, with a still amber ring around its icon. Radii are in 1/1000 of the map."""

    PERIOD = 0.8
    TRAVEL = 0.66
    OUTER = 112
    INNER = 34
    STILL = 30
    STILL_PIXELS = 11

    def __init__(self, plugin, entry):
        self._plugin = plugin
        self._entry = entry
        self._matrix = entry.getMatrix()
        size = minimap.clampMinimapSizeIndex(int(plugin.settingsCore.getSetting('minimapSize')))
        self._pixel = MAP_WIDTH / float(MINIMAP_PIXELS[size])
        self._still = self._add_rings()
        self._moving = self._add_rings()
        self._moving_shown = False
        self._draw(self._still, AMBER, max(self.STILL, self.STILL_PIXELS * self._pixel), 2)

    def update(self, elapsed):
        self._follow()
        progress = elapsed % self.PERIOD / self.TRAVEL
        if self._moving_shown:
            for _, remove in CIRCLES:
                self._plugin._invoke(self._moving, remove)
        self._moving_shown = progress <= 1
        if self._moving_shown:
            self._draw(self._moving, WHITE, self.OUTER - (self.OUTER - self.INNER) * progress, 3)

    def stop(self):
        for rings in (self._still, self._moving):
            if rings:
                self._plugin._delEntry(rings)

    def _add_rings(self):
        rings = self._plugin._addEntry(RINGS, minimap.CONTAINER_NAME.ICONS, matrix=self._matrix, active=True)
        self._plugin._invoke(rings, _CIRCLES.AS_INIT_ARENA_SIZE, MAP_WIDTH, MAP_WIDTH)
        return rings

    def _follow(self):
        matrix = self._entry.getMatrix()
        if matrix is not self._matrix:
            self._matrix = matrix
            self._plugin._setMatrix(self._still, matrix)
            self._plugin._setMatrix(self._moving, matrix)

    def _draw(self, rings, colour, radius, lines):
        for line, (add, _) in enumerate(CIRCLES[:lines]):
            self._plugin._invoke(rings, add, colour, OPAQUE, radius + line * self._pixel)


class ColourBlink(object):
    """The enemy icon switches between its own colour and the game's team-killer blue."""

    HALF_PERIOD = 0.2
    BLUE = 'teamKiller'

    def __init__(self, plugin, entry):
        self._plugin = plugin
        self._entry = entry
        self._blue = False

    def update(self, elapsed):
        self._show(int(elapsed / self.HALF_PERIOD) % 2 == 0)

    def stop(self):
        self._show(False)

    def _show(self, blue):
        if blue != self._blue:
            self._blue = blue
            self._plugin._invoke(self._entry.getID(), 'setGUILabel', self.BLUE if blue else self._entry.getGUILabel())


EFFECTS = {'sonar': SonarRings, 'blink': ColourBlink}
