from debug_utils import LOG_CURRENT_EXCEPTION


def init():
    try:
        from gui.mods.maksforge_mouse_and_zoom import battle_window, config, settings_window, zoom
        settings = config.load()
        zoom.install(settings)
        settings_window.install(settings)
        battle_window.install(settings, settings_window.FIELDS, settings_window.set_zoom)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_mouse_and_zoom import battle_window, settings_window, zoom
        battle_window.uninstall()
        settings_window.uninstall()
        zoom.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
