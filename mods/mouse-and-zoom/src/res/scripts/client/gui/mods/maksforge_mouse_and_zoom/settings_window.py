from debug_utils import LOG_CURRENT_EXCEPTION, LOG_ERROR, LOG_NOTE

from gui.mods.maksforge_mouse_and_zoom import battle_keys, battle_text, config, pairs, sensitivity, zoom

LINKAGE = 'maksforge.mouse_and_zoom'
BAR = 'Bar'
STEP = 0.01
MIN_SENSITIVITY = 0.01
# Artillery's bars go past the game's own, which end at 3; the others end with the game's. A typed number may always go on.
FIELDS = (
    ('arcade', 'Arcade sight', 1.5, 'The normal view from behind the tank.'),
    ('sniper', 'Sniper sight', 1.5, 'The zoomed-in view through the gun sight.'),
    ('strategic', 'Artillery sight', sensitivity.HIGHEST, "Artillery's view from above."),
    ('trajectory', 'Trajectory view', sensitivity.HIGHEST, "Artillery's view along the shell's path."),
    ('freecam', 'Free camera', 3.0, 'The free camera after your tank is destroyed.'),
)

KEYS = {1: 'raiseKey', -1: 'lowerKey'}

_state = {'settings': None, 'registered': False, 'pushing': False, 'on_screen': {}, 'pairs': None, 'template': None,
          'keys': {'raiseKey': [], 'lowerKey': []}, 'battle_keys': None}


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
    if _state['battle_keys']:
        _state['battle_keys'].uninstall()
        battle_text.uninstall()
    if _state['registered']:
        g_modsSettingsApi, _ = _page_api()
        g_modsSettingsApi.onWindowOpened -= _on_opened
        if _state['pairs']:
            g_modsSettingsApi.unregisterLiveSettingsChange(LINKAGE, _on_move)
    _state.update(settings=None, registered=False, pairs=None, template=None, battle_keys=None)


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
    bars = dict((name + BAR, min(numbers[name], end)) for name, _, end, _ in FIELDS)
    bars.update(_state['keys'])
    return dict(numbers, enabled=bool(settings['enabled']), customZoom=bool(settings['custom_zoom']),
                zoomSteps=zoom.written(zoom.checked(settings['zoom_steps']) or config.DEFAULTS['zoom_steps']), **bars)


def _push():
    g_modsSettingsApi, _ = _page_api()
    _read_keys(g_modsSettingsApi.getModSettings(LINKAGE, _state['template']))
    _state['pushing'] = True
    try:
        g_modsSettingsApi.updateModSettings(LINKAGE, _values())
    finally:
        _state['pushing'] = False


def _register():
    try:
        g_modsSettingsApi, templates = _page_api()
    except ImportError:
        LOG_ERROR(zoom.LOG_PREFIX, 'the mod settings page (izeberg.modssettingsapi) is not installed, only config.json works')
        return
    values = _values()
    linked = hasattr(g_modsSettingsApi, 'setControlValue') and hasattr(g_modsSettingsApi, 'registerLiveSettingsChange')
    _state['template'] = _template(templates, values, linked)
    shown = g_modsSettingsApi.setModTemplate(LINKAGE, _state['template'], _on_page) or {}
    _read_keys(shown)
    values.update(_state['keys'])
    _state['registered'] = True
    LOG_NOTE(zoom.LOG_PREFIX, 'settings page ready, ' + ('bars and numbers linked' if linked else 'numbers only'))
    g_modsSettingsApi.onWindowOpened += _on_opened
    _state['battle_keys'] = battle_keys.BattleKeys(
        _battle_key, g_modsSettingsApi.checkKeyset, dict((name, label) for name, label, _, _ in FIELDS),
        battle_text.show)
    _state['battle_keys'].install()
    if linked:
        _state['pairs'] = pairs.Pairs(dict((name, end) for name, _, end, _ in FIELDS), _bar_of,
                                      lambda control, value: g_modsSettingsApi.setControlValue(LINKAGE, control, value))
        g_modsSettingsApi.registerLiveSettingsChange(LINKAGE, _on_move)
    _on_opened()
    # The API shows what it saved last time, but the game's own settings and config.json have the last word.
    if any(shown.get(name) != value for name, value in values.items()):
        _push()


def _read_keys(values):
    """The page keeps the chosen keys itself, and may save one without calling back."""
    _state['keys'].update((name, values[name]) for name in KEYS.values() if values and values.get(name) is not None)


def _battle_key(direction):
    if not _state['settings']['enabled']:
        return []
    g_modsSettingsApi, _ = _page_api()
    _read_keys(g_modsSettingsApi.getModSettings(LINKAGE, _state['template']))
    return _state['keys'][KEYS[direction]]


def _on_opened(*_):
    try:
        _state['on_screen'] = _values()
        if _state['pairs']:
            _state['pairs'].start(_state['on_screen'])
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _on_move(*args):
    try:
        values = [arg for arg in args if isinstance(arg, dict)]
        if values and _state['pairs']:
            _state['pairs'].on_change(values[0].get(LINKAGE, values[0]))
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _moved(values):
    """The sensitivities the player changed. An open page never redraws, so the one of number and bar left alone is stale."""
    before, moved = _state['on_screen'], {}
    for name, _, _, _ in FIELDS:
        for control in (name + BAR, name):
            if control in values and round(values[control], 2) != before.get(control):
                moved[name] = min(sensitivity.HIGHEST, max(sensitivity.LOWEST, round(values[control], 2)))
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


def set_zoom(is_on, steps):
    """Takes the zoom choice made in the battle window and shows it on the settings page too."""
    _store_zoom({'customZoom': is_on, 'zoomSteps': steps})
    if _state['registered']:
        _push()


def _store_zoom(values):
    settings = _state['settings']
    wanted = {'enabled': bool(values.get('enabled', settings['enabled'])),
              'custom_zoom': bool(values.get('customZoom', settings['custom_zoom'])),
              'zoom_steps': zoom.parse(values.get('zoomSteps', '')) or settings['zoom_steps']}
    if any(settings[key] != value for key, value in wanted.items()):
        settings.update(wanted)
        config.save(settings)


def _page_api():
    try:
        from gui.aslainMenu import g_modsSettingsApi, templates
    except ImportError:
        from gui.modsSettingsApi import g_modsSettingsApi, templates
    return g_modsSettingsApi, templates


def _bar_of(name):
    return name + BAR


def _tooltip(header, body):
    return '{HEADER}%s{/HEADER}{BODY}%s{/BODY}' % (header, body)


def _sensitivity(templates, values, fields, linked):
    """A bar with its number below it, or only the number on a page that cannot keep the two equal."""
    controls = []
    for name, label, highest, body in fields:
        tooltip = _tooltip(label, body + " The same setting as the slider in the game's controls.")
        if linked:
            controls.append(templates.createSlider(
                label, _bar_of(name), values[_bar_of(name)], MIN_SENSITIVITY, highest, STEP, tooltip=tooltip))
        controls.append(templates.createNumericStepper(
            'or type it' if linked else label, name, values[name], MIN_SENSITIVITY, sensitivity.HIGHEST, STEP, manual=True, tooltip=tooltip))
    return controls


def _key(templates, label, name, keys):
    control = templates.createHotkey(label, name, keys, tooltip=_tooltip(
        label, 'Changes the sight you are using by 0.01. Hold the key to go on. Off until you choose a key: click the box, '
               'then press the key.'))
    control['float'] = 'below'
    return control


def _template(templates, values, linked):
    return {
        'modDisplayName': 'Mouse and Zoom',
        'enabled': values['enabled'],
        'column1': [templates.createLabel('Mouse sensitivity')] + _sensitivity(templates, values, FIELDS[:2], linked) + [
            templates.createLabel('Sniper zoom'),
            templates.createCheckbox(
                'Use my own zoom steps', 'customZoom', values['customZoom'],
                tooltip=_tooltip('Use my own zoom steps', "Replaces the game's x2, x4, x8, x16 and x25. Works from the next battle.")),
            templates.createInput(
                'Zoom steps', 'zoomSteps', values['zoomSteps'], width=200,
                tooltip=_tooltip('Zoom steps', 'Up to %d numbers from %g to %g with commas between them, for example 2, 4, 10, 25. '
                                 'A list that cannot be read is changed back. How high the zoom can really go depends on '
                                 'your field of view: press Esc and look in the Mouse and Zoom window.' % (zoom.MAX_STEPS, zoom.MIN_ZOOM, zoom.MAX_ZOOM))),
        ],
        'column2': [templates.createLabel('Mouse sensitivity, other views')] + _sensitivity(templates, values, FIELDS[2:], linked) + [
            templates.createLabel('Keys in battle (optional)')] + [
            _key(templates, label, name, values[name]) for label, name in (
                ('Raise sensitivity', KEYS[1]), ('Lower sensitivity', KEYS[-1]))],
    }
