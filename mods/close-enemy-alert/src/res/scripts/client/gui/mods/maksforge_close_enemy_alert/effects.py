from gui.Scaleform.daapi.view.battle.shared.minimap import settings as minimap

# The full class name keeps XVM from swapping in its own circles, which would draw every XVM range around the enemy.
RINGS = 'net.wg.gui.battle.views.minimap.components.entries.personal.ViewRangeCirclesMinimapEntry'
MAP_WIDTH = 1000
MINIMAP_PIXELS = (210, 260, 310, 390, 490, 610)
WHITE = 0xFFFFFF
AMBER = 0xFFB020
OPAQUE = 100

_CIRCLES = minimap.VIEW_RANGE_CIRCLES_AS3_DESCR
ADD_CIRCLE = (_CIRCLES.AS_ADD_MAX_DRAW_CIRCLE, _CIRCLES.AS_ADD_MAX_VIEW_CIRCLE,
              _CIRCLES.AS_ADD_MIN_SPOTTING_CIRCLE, _CIRCLES.AS_ADD_DYN_CIRCLE)

# The game draws hard lines one pixel wide. Lines half a pixel apart, dimmer at the edges, make one smooth line.
LINE_STEP = 0.5
THIN_LINE = (0.4, 1, 1, 0.4)
THICK_LINE = (0.25, 0.6, 1, 1, 1, 1, 0.6, 0.25)


class Ring(object):

    def __init__(self, plugin, matrix, colour, line, pixel):
        self._plugin = plugin
        self._circles = [(_dimmed(colour, light), (number - (len(line) - 1) / 2.0) * LINE_STEP * pixel)
                         for number, light in enumerate(line)]
        self._entries = [self._add_entry(matrix) for _ in range(0, len(line), len(ADD_CIRCLE))]

    def draw(self, radius):
        self.clear()
        for number, (colour, offset) in enumerate(self._circles):
            entry = self._entries[number // len(ADD_CIRCLE)]
            self._plugin._invoke(entry, ADD_CIRCLE[number % len(ADD_CIRCLE)], colour, OPAQUE, radius + offset)

    def clear(self):
        for entry in self._entries:
            self._plugin._invoke(entry, _CIRCLES.AS_REMOVE_ALL_CIRCLES)

    def follow(self, matrix):
        for entry in self._entries:
            self._plugin._setMatrix(entry, matrix)

    def remove(self):
        for entry in self._entries:
            if entry:
                self._plugin._delEntry(entry)

    def _add_entry(self, matrix):
        entry = self._plugin._addEntry(RINGS, minimap.CONTAINER_NAME.ICONS, matrix=matrix, active=True)
        self._plugin._invoke(entry, _CIRCLES.AS_INIT_ARENA_SIZE, MAP_WIDTH, MAP_WIDTH)
        return entry


def _dimmed(colour, light):
    return sum(int((colour >> shift & 0xFF) * light) << shift for shift in (16, 8, 0))


class SonarRings(object):
    """White rings that close in on the enemy, with a still amber ring around its icon. Radii are in 1/1000 of the map."""

    PERIOD = 0.8
    TRAVEL = 0.66
    OUTER = 50
    INNER = 34
    STILL = 30
    STILL_PIXELS = 11

    def __init__(self, plugin, entry, settings):
        self._entry = entry
        self._matrix = entry.getMatrix()
        self._outer = max(self.INNER, self.OUTER * settings['ringSize'] / 100.0)
        size = minimap.clampMinimapSizeIndex(int(plugin.settingsCore.getSetting('minimapSize')))
        pixel = MAP_WIDTH / float(MINIMAP_PIXELS[size])
        self._still = Ring(plugin, self._matrix, AMBER, THIN_LINE, pixel)
        self._moving = Ring(plugin, self._matrix, WHITE, THICK_LINE, pixel)
        self._still.draw(max(self.STILL, self.STILL_PIXELS * pixel))

    def update(self, elapsed):
        self._follow()
        progress = elapsed % self.PERIOD / self.TRAVEL
        if progress <= 1:
            self._moving.draw(self._outer - (self._outer - self.INNER) * progress)
        else:
            self._moving.clear()

    def stop(self):
        self._still.remove()
        self._moving.remove()

    def _follow(self):
        matrix = self._entry.getMatrix()
        if matrix is not self._matrix:
            self._matrix = matrix
            self._still.follow(matrix)
            self._moving.follow(matrix)


class ColourBlink(object):
    """The enemy icon switches between its own colour and the game's team-killer blue."""

    HALF_PERIOD = 0.2
    BLUE = 'teamKiller'

    def __init__(self, plugin, entry, settings):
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
