"""Puts the player's own zoom steps into the game's sniper camera."""
import math
import re

import BigWorld
from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

LOG_PREFIX = '[maksforge.mouse_and_zoom]'
MIN_ZOOM = 1.0
MAX_ZOOM = 50.0
MAX_STEPS = 20
GAME_NARROWEST_VIEW = 0.017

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
        return steps and sorted(set(min(step, highest()) for step in steps))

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


def highest():
    """The highest zoom that still magnifies: the player's field of view divided by the narrowest view the game shows."""
    from AvatarInputHandler.cameras import FovExtended
    return max(MIN_ZOOM, math.floor(min(MAX_ZOOM, FovExtended.instance().actualDefaultVerticalFov / GAME_NARROWEST_VIEW)))


def field_of_view():
    from AvatarInputHandler.cameras import FovExtended
    return int(round(FovExtended.instance().horizontalFov))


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
