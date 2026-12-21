from debug_utils import LOG_CURRENT_EXCEPTION


def init():
    try:
        from gui.mods.maksforge_battle_profit import config, results, toast
        settings = config.load()
        if settings['enabled'] and toast.install(config.seconds(settings), results.on_garage_opened):
            results.install(toast.show, toast.update)
    except Exception:
        LOG_CURRENT_EXCEPTION()


def fini():
    try:
        from gui.mods.maksforge_battle_profit import results
        results.uninstall()
    except Exception:
        LOG_CURRENT_EXCEPTION()
