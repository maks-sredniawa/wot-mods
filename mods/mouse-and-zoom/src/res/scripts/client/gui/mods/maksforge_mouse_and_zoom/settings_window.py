from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import config, sensitivity, zoom

LINKAGE = 'maksforge.mouse_and_zoom'
MIN_SENSITIVITY = 0.01
MAX_SENSITIVITY = 5.0
STEP = 0.01
FIELDS = (
    ('arcade', 'Arcade sight', 'The normal view from behind the tank.'),
    ('sniper', 'Sniper sight', 'The zoomed-in view through the gun sight.'),
    ('strategic', 'Artillery sight', "Artillery's view from above."),
    ('trajectory', 'Trajectory view', "Artillery's view along the shell's path."),
    ('freecam', 'Free camera', 'The free camera after your tank is destroyed.'),
)

_state = {'settings': None, 'registered': False, 'pushing': False}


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
    return dict(sensitivity.current(), enabled=bool(settings['enabled']), customZoom=bool(settings['custom_zoom']),
                zoomSteps=zoom.written(zoom.checked(settings['zoom_steps']) or config.DEFAULTS['zoom_steps']))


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
    # The API shows what it saved last time, but the game's own settings and config.json have the last word.
    if any(shown.get(name) != value for name, value in values.items()):
        _push()


def _on_page(linkage, values):
    if linkage != LINKAGE or _state['pushing'] or _state['settings'] is None:
        return
    try:
        changed = sensitivity.store(values)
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


def _template(templates, values):
    return {
        'modDisplayName': 'Mouse and Zoom',
        'enabled': values['enabled'],
        'column1': [templates.createLabel('Mouse sensitivity')] + [
            templates.createNumericStepper(
                label, name, values[name], MIN_SENSITIVITY, MAX_SENSITIVITY, STEP, manual=True,
                tooltip=_tooltip(label, body + " The same setting as the slider in the game's controls."))
            for name, label, body in FIELDS],
        'column2': [
            templates.createLabel('Sniper zoom'),
            templates.createCheckbox(
                'Use my own zoom steps', 'customZoom', values['customZoom'],
                tooltip=_tooltip('Use my own zoom steps', "Replaces the game's x2, x4, x8, x16 and x25. Works from the next battle.")),
            templates.createInput(
                'Zoom steps', 'zoomSteps', values['zoomSteps'], width=200,
                tooltip=_tooltip('Zoom steps', 'Up to %d numbers from %g to %g with commas between them, for example 2, 4, 10, 25. '
                                 'A list that cannot be read is changed back.' % (zoom.MAX_STEPS, zoom.MIN_ZOOM, zoom.MAX_ZOOM))),
        ],
    }
