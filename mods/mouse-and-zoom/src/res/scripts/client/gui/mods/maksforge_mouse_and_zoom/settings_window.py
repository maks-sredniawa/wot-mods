from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import config, sensitivity, zoom

LINKAGE = 'maksforge.mouse_and_zoom'
BAR = 'Bar'
STEP = 0.01
MIN_SENSITIVITY = 0.01
# The same ends as the game's own sliders, which could not show more.
FIELDS = (
    ('arcade', 'Arcade sight', 1.5, 'The normal view from behind the tank.'),
    ('sniper', 'Sniper sight', 1.5, 'The zoomed-in view through the gun sight.'),
    ('strategic', 'Artillery sight', 3.0, "Artillery's view from above."),
    ('trajectory', 'Trajectory view', 3.0, "Artillery's view along the shell's path."),
    ('freecam', 'Free camera', 3.0, 'The free camera after your tank is destroyed.'),
)

_state = {'settings': None, 'registered': False, 'pushing': False, 'on_screen': {}}


def install(settings):
    from PlayerEvents import g_playerEvents
    if _state['settings'] is not None:
        return
    _state['settings'] = settings
    # The sensitivities belong to the account, so they can be read only once it is in the garage.
    g_playerEvents.onAccountShowGUI += _on_garage
    sensitivity.settings_core().onSettingsApplied += _on_game_settings


def uninstall():
    from PlayerEvents import g_playerEvents
    if _state['settings'] is None:
        return
    g_playerEvents.onAccountShowGUI -= _on_garage
    sensitivity.settings_core().onSettingsApplied -= _on_game_settings
    if _state['registered']:
        from gui.modsSettingsApi import g_modsSettingsApi
        g_modsSettingsApi.onWindowOpened -= _on_opened
    _state.update(settings=None, registered=False)


def _on_garage(*_):
    try:
        if _state['registered']:
            _push()
        else:
            _register()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _on_game_settings(diff):
    try:
        if _state['registered'] and any(key in diff for _, key in sensitivity.KEYS):
            _push()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _values():
    settings = _state['settings']
    numbers = sensitivity.current()
    bars = dict((name + BAR, value) for name, value in numbers.items())
    return dict(numbers, enabled=bool(settings['enabled']), customZoom=bool(settings['custom_zoom']),
                zoomSteps=zoom.written(zoom.checked(settings['zoom_steps']) or config.DEFAULTS['zoom_steps']), **bars)


def _push():
    from gui.modsSettingsApi import g_modsSettingsApi
    _state['pushing'] = True
    try:
        g_modsSettingsApi.updateModSettings(LINKAGE, _values())
    finally:
        _state['pushing'] = False


def _register():
    try:
        from gui.modsSettingsApi import g_modsSettingsApi, templates
    except ImportError:
        LOG_ERROR(zoom.LOG_PREFIX, 'the mod settings page (izeberg.modssettingsapi) is not installed, only config.json works')
        return
    values = _values()
    shown = g_modsSettingsApi.setModTemplate(LINKAGE, _template(templates, values), _on_page) or {}
    _state['registered'] = True
    g_modsSettingsApi.onWindowOpened += _on_opened
    _on_opened()
    # The API shows what it saved last time, but the game's own settings and config.json have the last word.
    if any(shown.get(name) != value for name, value in values.items()):
        _push()


def _on_opened(*_):
    try:
        _state['on_screen'] = _values()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _moved(values):
    """The sensitivities the player changed. An open page never redraws, so the one of number and bar left alone is stale."""
    before, moved = _state['on_screen'], {}
    for name, _, highest, _ in FIELDS:
        for control in (name + BAR, name):
            if control in values and round(values[control], 2) != before.get(control):
                moved[name] = min(highest, max(MIN_SENSITIVITY, round(values[control], 2)))
    _state['on_screen'] = dict(before, **dict((name + end, round(values[name + end], 2)) for name, _, _, _ in FIELDS
                                              for end in ('', BAR) if name + end in values))
    return moved


def _on_page(linkage, values):
    if linkage != LINKAGE or _state['pushing'] or _state['settings'] is None:
        return
    try:
        changed = sensitivity.store(_moved(values))
        if changed:
            LOG_NOTE(zoom.LOG_PREFIX, 'sensitivity: ' + ', '.join('%s %.2f' % pair for pair in sorted(changed.items())))
        _store_zoom(values)
        if any(values.get(name) != value for name, value in _values().items()):
            _push()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _store_zoom(values):
    settings = _state['settings']
    wanted = {'enabled': bool(values.get('enabled', settings['enabled'])),
              'custom_zoom': bool(values.get('customZoom', settings['custom_zoom'])),
              'zoom_steps': zoom.parse(values.get('zoomSteps', '')) or settings['zoom_steps']}
    if any(settings[key] != value for key, value in wanted.items()):
        settings.update(wanted)
        config.save(settings)


def _tooltip(header, body):
    return '{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def _sensitivity(templates, values, fields):
    controls = []
    for name, label, highest, body in fields:
        controls.append(templates.createSlider(
            label, name + BAR, values[name + BAR], MIN_SENSITIVITY, highest, STEP,
            tooltip=_tooltip(label, body + " The same setting as the slider in the game's controls.")))
        controls.append(templates.createNumericStepper(
            label + ', exact number', name, values[name], MIN_SENSITIVITY, highest, STEP, manual=True,
            tooltip=_tooltip(label, 'Type the number instead of moving the bar. If you change both, the number counts. '
                                    'The two match again when you open this page the next time.')))
    return controls


def _template(templates, values):
    return {
        'modDisplayName': 'Mouse and Zoom',
        'enabled': values['enabled'],
        'column1': [templates.createLabel('Mouse sensitivity')] + _sensitivity(templates, values, FIELDS[:2]) + [
            templates.createLabel('Sniper zoom'),
            templates.createCheckbox(
                'Use my own zoom steps', 'customZoom', values['customZoom'],
                tooltip=_tooltip('Use my own zoom steps', "Replaces the game's x2, x4, x8, x16 and x25. Works from the next battle.")),
            templates.createInput(
                'Zoom steps', 'zoomSteps', values['zoomSteps'], width=200,
                tooltip=_tooltip('Zoom steps', 'Up to %d numbers from %g to %g with commas between them, for example 2, 4, 10, 25. '
                                 'A list that cannot be read is changed back.' % (zoom.MAX_STEPS, zoom.MIN_ZOOM, zoom.MAX_ZOOM))),
        ],
        'column2': [templates.createLabel('Mouse sensitivity, other views')] + _sensitivity(templates, values, FIELDS[2:]),
    }
