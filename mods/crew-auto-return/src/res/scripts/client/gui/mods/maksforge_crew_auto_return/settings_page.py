LINKAGE = 'maksforge.crew_auto_return'


def register(enabled, on_switch):
    try:
        g_modsSettingsApi, templates = _page_api()
    except ImportError:
        return

    def callback(linkage, values):
        if linkage == LINKAGE and 'enabled' in values:
            on_switch(bool(values['enabled']))

    shown = g_modsSettingsApi.setModTemplate(LINKAGE, _template(templates, enabled), callback) or {}
    # The page keeps what it saved last time, but config.json has the last word.
    if shown.get('enabled', enabled) != enabled:
        g_modsSettingsApi.updateModSettings(LINKAGE, dict(shown, enabled=enabled))


def _page_api():
    try:
        from gui.aslainMenu import g_modsSettingsApi, templates
    except ImportError:
        from gui.modsSettingsApi import g_modsSettingsApi, templates
    return g_modsSettingsApi, templates


def _template(templates, enabled):
    return {
        'modDisplayName': 'Crew Auto Return',
        'enabled': enabled,
        'column1': [
            templates.createLabel('On: every tank gets Auto Return after its first battle.'),
            templates.createLabel('Off: the tanks this mod switched on are switched off again.'),
        ],
        'column2': [],
    }
