"""Puts the player's own zoom steps into the game's sniper camera."""
import math
import re

from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

LOG_PREFIX = '[maksforge.mouse_and_zoom]'
MIN_ZOOM = 1.0
MAX_ZOOM = 100.0
MAX_STEPS = 20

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
        return checked(settings['zoom_steps']) if settings['enabled'] and settings['custom_zoom'] else None

    read_base, read_all, get_zooms = [SniperCamera.__dict__[name] for name in (
        '_readBaseCfg', '_readConfigs', '_SniperCamera__getZooms')]

    def read_base_cfg(camera, section):
        read_base(camera, section)
        camera._maksforgeGameZooms = None
        try:
            steps = wanted()
            if steps:
                camera._maksforgeGameZooms = camera._baseCfg['zooms']
                camera._baseCfg['zooms'] = steps
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def read_configs(camera, section):
        read_all(camera, section)
        try:
            game_zooms = getattr(camera, '_maksforgeGameZooms', None)
            if game_zooms:
                steps = camera._baseCfg['zooms']
                camera._cfg['zoom'] = min(steps, key=lambda step: abs(step - camera._cfg['zoom']))
                shake = camera._SniperCamera__dynamicCfg
                shake['zoomExposure'] = exposures(steps, game_zooms, shake['zoomExposure'])
                LOG_NOTE(LOG_PREFIX, 'zoom steps: ' + written(steps))
        except Exception:
            LOG_CURRENT_EXCEPTION()

    def get_all_zooms(camera):
        if getattr(camera, '_maksforgeGameZooms', None):
            return camera._cfg['zooms']
        return get_zooms(camera)

    _original.update(camera=SniperCamera, methods={
        '_readBaseCfg': read_base, '_readConfigs': read_all, '_SniperCamera__getZooms': get_zooms})
    SniperCamera._readBaseCfg = read_base_cfg
    SniperCamera._readConfigs = read_configs
    SniperCamera._SniperCamera__getZooms = get_all_zooms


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
