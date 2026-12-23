"""Puts the player's own zoom steps into the game's sniper camera."""
import math
import re

import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import config

LOG_PREFIX = '[maksforge.mouse_and_zoom]'
MIN_ZOOM = 1.0
MAX_ZOOM = 100.0
MAX_STEPS = 20
GAME_NARROWEST_VIEW = 0.017
TOLERANCE = 1.02
WIDEST_LIMIT = round(GAME_NARROWEST_VIEW * TOLERANCE, 5)

_original = {}


def parse(text):
    """The zoom steps written in a text such as '2, 4, 8, 16, 25', sorted; None when it holds no usable list."""
    words = [word for word in re.split(r'[\s,;]+', text.strip().lower().replace('x', ' ')) if word]
    try:
        return checked([float(word) for word in words])
    except ValueError:
        return None


def checked(steps):
    try:
        values = sorted(set(round(float(step), 1) for step in steps))
    except (TypeError, ValueError):
        return None
    if not 1 <= len(values) <= MAX_STEPS or not all(MIN_ZOOM <= value <= MAX_ZOOM for value in values):
        return None
    return values


def written(steps):
    return ', '.join('%g' % step for step in steps)


def install(settings):
    if _original:
        return
    from AvatarInputHandler.DynamicCameras.SniperCamera import SniperCamera

    def wanted():
        steps = checked(settings['zoom_steps']) if settings['enabled'] and settings['custom_zoom'] else None
        return steps and sorted(set(min(step, highest(settings)) for step in steps))

    read_configs, get_zooms = SniperCamera.__dict__['_readConfigs'], SniperCamera.__dict__['_SniperCamera__getZooms']

    def read_then_replace(camera, section):
        read_configs(camera, section)
        try:
            _replace(camera, wanted())
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def get_all_zooms(camera):
        try:
            if _original.get('own_steps'):
                return camera._cfg['zooms']
        except Exception:
            LOG_CURRENT_EXCEPTION()
        return get_zooms(camera)

    _widen_limit(settings, wanted)
    _original.update(camera=SniperCamera, wanted=wanted, methods={'_readConfigs': read_configs, '_SniperCamera__getZooms': get_zooms})
    SniperCamera._readConfigs = read_then_replace
    SniperCamera._SniperCamera__getZooms = get_all_zooms


def _replace(camera, own_steps):
    """All sniper cameras share one configuration, which the game reads once per client start."""
    config = camera._cfg
    game_zooms = _original.setdefault('zooms', list(camera._baseCfg['zooms']))
    shake = camera._SniperCamera__dynamicCfg
    game_shake = _original.setdefault('shake', list(shake['zoomExposure']))
    steps = own_steps or game_zooms
    switched = _original.get('own_steps', False) != bool(own_steps)
    _original['own_steps'] = bool(own_steps)
    if switched or config['zooms'] != steps:
        camera._baseCfg['zooms'] = config['zooms'] = list(steps)
        config['zoom'] = _nearest(camera, config['zoom'])
        LOG_NOTE(LOG_PREFIX, 'zoom steps: ' + written(steps))
    if steps != game_zooms:
        shake['zoomExposure'] = exposures(steps, game_zooms, game_shake)
    else:
        shake['zoomExposure'] = list(game_shake)


def _nearest(camera, zoom):
    return min(camera._SniperCamera__getZooms(), key=lambda step: abs(step - zoom))


def narrowest_view(settings):
    value = settings['narrowest_view']
    usable = isinstance(value, (int, float)) and 0 < value <= WIDEST_LIMIT
    return value if usable else config.DEFAULTS['narrowest_view']


def highest(settings):
    """The highest zoom that still magnifies: the player's field of view divided by the narrowest view there is."""
    from AvatarInputHandler.cameras import FovExtended
    return max(MIN_ZOOM, math.floor(min(MAX_ZOOM, FovExtended.instance().actualDefaultVerticalFov / narrowest_view(settings))))


def field_of_view():
    from AvatarInputHandler.cameras import FovExtended
    return int(round(FovExtended.instance().horizontalFov))


def _widen_limit(settings, wanted):
    """The game never narrows its view below 0.017 radians, which is about x60, so a higher step would not magnify more."""
    from AvatarInputHandler.cameras import FovExtended
    game_limit = FovExtended.__dict__['clampFov']
    asked = {'now': None, 'checked': set()}

    def check(view):
        if asked['now'] != view:
            return
        shown = BigWorld.projection().fov
        asked['checked'].add(view)
        LOG_NOTE(LOG_PREFIX, 'narrow view: asked %.5f, the game shows %.5f' % (view, shown))
        if view * TOLERANCE < shown <= WIDEST_LIMIT:
            settings['narrowest_view'] = round(shown, 5)
            config.save(settings)
            apply_to_running_battle()

    def clamp(view):
        try:
            if view < GAME_NARROWEST_VIEW and wanted():
                return past_the_limit(view)
            asked['now'] = None
        except Exception:
            LOG_CURRENT_EXCEPTION()
        return game_limit.__get__(None, FovExtended)(view)

    def past_the_limit(view):
        view = max(narrowest_view(settings), view)
        asked['now'] = view
        if view not in asked['checked']:
            BigWorld.callback(0.2, lambda: _safely(check, view))
        return view

    FovExtended.clampFov = staticmethod(clamp)
    _original['limit'] = (FovExtended, game_limit)


def _safely(action, *args):
    try:
        action(*args)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def apply_to_running_battle():
    sights = getattr(getattr(BigWorld.player(), 'inputHandler', None), 'ctrls', None) or {}
    for sight in sights.values():
        camera = getattr(sight, 'camera', None)
        if _original and isinstance(camera, _original['camera']):
            _replace(camera, _original['wanted']())
            if camera.camera is BigWorld.camera():
                camera._SniperCamera__zoom = _nearest(camera, camera._SniperCamera__zoom)
                camera._SniperCamera__updateZoom()


def uninstall():
    if _original:
        owner, game_limit = _original['limit']
        owner.clampFov = game_limit
        for name, method in _original['methods'].items():
            setattr(_original['camera'], name, method)
        _original.clear()


def exposures(steps, game_zooms, game_exposures):
    """One camera shake value per step: the game keeps exactly one for each of its own and fails without it."""
    known = sorted(zip(game_zooms, game_exposures))
    return [_between(step, known) for step in steps]


def _between(step, known):
    if step <= known[0][0]:
        return known[0][1]
    for (low, low_value), (high, high_value) in zip(known, known[1:]):
        if step <= high:
            share = math.log(step / low) / math.log(high / low)
            return low_value + (high_value - low_value) * share
    return known[-1][1]
