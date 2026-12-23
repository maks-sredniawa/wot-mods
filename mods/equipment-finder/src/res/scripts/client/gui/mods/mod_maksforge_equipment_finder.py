from debug_utils import LOG_CURRENT_EXCEPTION


def init():
    try:
        from gui.mods.maksforge_equipment_finder import config, screen
        settings = config.load()
        if settings['enabled']:
            screen.install(settings)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_equipment_finder import screen
        screen.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
