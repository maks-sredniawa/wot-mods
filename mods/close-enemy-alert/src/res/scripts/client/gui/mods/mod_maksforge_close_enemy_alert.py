from debug_utils import LOG_CURRENT_EXCEPTION, LOG_NOTE

LOG_PREFIX = '[maksforge.close_enemy_alert]'


def init():
    try:
        from gui.mods.maksforge_close_enemy_alert import config
        settings = config.load()
        if not settings['enabled']:
            return
        from gui.Scaleform.daapi.view.battle.shared.minimap.plugins import ArenaVehiclesPlugin
        from gui.mods.maksforge_close_enemy_alert import alert
        distance = config.distance(settings)
        alert.patch(ArenaVehiclesPlugin, distance)
        LOG_NOTE(LOG_PREFIX, 'spotted enemies within %s m are bright on the minimap' % distance)
    except Exception:
        LOG_CURRENT_EXCEPTION()
