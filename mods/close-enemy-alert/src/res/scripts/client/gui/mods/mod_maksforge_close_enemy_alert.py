from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

LOG_PREFIX = '[maksforge.close_enemy_alert]'


def init():
    try:
        from gui.Scaleform.daapi.view.battle.shared.minimap.plugins import ArenaVehiclesPlugin
        from gui.mods.maksforge_close_enemy_alert import alert, config, settings_window
        alert.patch(ArenaVehiclesPlugin)
        settings = config.load()
        LOG_NOTE(LOG_PREFIX, ' '.join('%s=%s' % pair for pair in sorted(settings.items())))
        if settings_window.register(settings):
            LOG_NOTE(LOG_PREFIX, 'settings page ready')
    except Exception:
        LOG_CURRENT_EXCEPTION()
