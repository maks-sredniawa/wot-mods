from debug_utils import LOG_CURRENT_EXCEPTION

_settings = {}


def init():
    try:
        from gui.mods.maksforge_crew_auto_return import config, garage
        _settings.update(config.load())
        garage.install(_settings['enabled'])
        _register_page()
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_crew_auto_return import garage
        garage.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
    _settings.clear()


def _register_page():
    try:
        from gui.mods.maksforge_crew_auto_return import settings_page
        settings_page.register(_settings['enabled'], _on_switch)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def _on_switch(enabled):
    if not _settings or enabled == _settings['enabled']:
        return
    try:
        from gui.mods.maksforge_crew_auto_return import config, garage
        _settings['enabled'] = enabled
        config.save(_settings)
        garage.switch(enabled)
    except Exception:
        LOG_CURRENT_EXCEPTION()
