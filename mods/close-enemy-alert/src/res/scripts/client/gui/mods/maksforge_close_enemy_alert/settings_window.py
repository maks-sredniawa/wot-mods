from debug_utils import LOG_CURRENT_EXCEPTION

from gui.mods.maksforge_close_enemy_alert import config

LINKAGE = 'maksforge.close_enemy_alert'
DISTANCE = (50, 500, 10)
DURATION = (1, 10, 1)
RING_SIZE = (80, 300, 10)
EFFECT_LABELS = {'sonar': 'Sonar rings', 'blink': 'Colour blink'}


def register(settings):
    try:
        from gui.modsSettingsApi import g_modsSettingsApi, templates
    except ImportError:
        return False
    values = _window_values(settings)
    shown = g_modsSettingsApi.setModTemplate(LINKAGE, _template(templates, values), _on_page) or {}
    # The API keeps its own saved values while the template is unchanged, and config.json has the last word.
    if any(shown.get(name) != value for name, value in values.items()):
        g_modsSettingsApi.updateModSettings(LINKAGE, values)
    return True


def _on_page(linkage, values):
    if linkage != LINKAGE:
        return
    try:
        settings = config.load()
        shown = _window_values(settings)
        chosen = _window_values(_settings_from(dict(shown, **values)))
        changed = [name for name in shown if chosen[name] != shown[name]]
        if changed:
            wanted = _settings_from(chosen)
            settings.update((name, wanted[name]) for name in changed)
            config.save(settings)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _window_values(settings):
    return {
        'enabled': bool(settings['enabled']),
        'distance': _on_slider(settings['distance'], DISTANCE),
        'duration': _on_slider(settings['duration'], DURATION),
        'ringSize': _on_slider(settings['ringSize'], RING_SIZE),
        'effect': config.EFFECT_NAMES.index(settings['effect']),
    }


def _settings_from(values):
    return dict(((name, values[name]) for name in config.DEFAULTS), effect=config.EFFECT_NAMES[int(values['effect'])])


def _on_slider(value, slider):
    lowest, highest, step = slider
    return min(highest, max(lowest, int(round(value / float(step))) * step))


def _tooltip(header, body):
    return '{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def _template(templates, values):
    return {
        'modDisplayName': 'Close Enemy Alert',
        'enabled': values['enabled'],
        'column1': [
            templates.createSlider(
                'Distance', 'distance', values['distance'], *DISTANCE, format='{{value}} m',
                tooltip=_tooltip('Distance', 'How close to your tank an enemy must be to be marked. '
                                             'Works from the next battle.')),
            templates.createSlider(
                'Duration', 'duration', values['duration'], *DURATION, format='{{value}} s',
                tooltip=_tooltip('Duration', 'How long the effect plays. Works from the next battle.')),
        ],
        'column2': [
            templates.createDropdown(
                'Effect', 'effect', [EFFECT_LABELS[name] for name in config.EFFECT_NAMES], values['effect'], width=200,
                tooltip=_tooltip('Effect', 'Sonar rings close in on the enemy. Colour blink switches its icon '
                                           'between its own colour and blue. Works from the next battle.')),
            templates.createSlider(
                'Ring size', 'ringSize', values['ringSize'], *RING_SIZE, format='{{value}}%',
                tooltip=_tooltip('Ring size', 'How big the white rings are when they start to close in. Only for Sonar '
                                              'rings. Works from the next battle.')),
        ],
    }
