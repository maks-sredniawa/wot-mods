from debug_utils import LOG_CURRENT_EXCEPTION


def init():
    try:
        from gui.mods.maksforge_mouse_and_zoom import config, settings_window, zoom
        settings = config.load()
        zoom.install(settings)
        settings_window.install(settings)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_mouse_and_zoom import settings_window, zoom
        settings_window.uninstall()
        zoom.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
