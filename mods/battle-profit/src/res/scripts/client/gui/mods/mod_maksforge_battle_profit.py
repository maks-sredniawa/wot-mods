from debug_utils import LOG_CURRENT_EXCEPTION


def init():
    try:
        from gui.mods.maksforge_battle_profit import config, results, screens
        settings = config.load()
        if not settings['enabled']:
            return
        popups = screens.install(settings, results.on_garage_opened)
        if popups:
            results.install(*popups)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_battle_profit import results
        results.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
