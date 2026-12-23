from debug_utils import LOG_CURRENT_EXCEPTION


def init():
    try:
        from gui.mods.maksforge_mouse_and_zoom import menu_window, config, settings_window, zoom
        settings = config.load()
        zoom.install(settings)
        settings_window.install(settings)
        menu_window.install(settings, settings_window.FIELDS, settings_window.set_zoom)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_mouse_and_zoom import menu_window, settings_window, zoom
        menu_window.uninstall()
        settings_window.uninstall()
        zoom.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
