from CurrentVehicle import g_currentVehicle
from gui.shared.utils.requesters import REQ_CRITERIA
from helpers import dependency
from skeletons.gui.shared import IItemsCache


def items_cache():
    return dependency.instance(IItemsCache)


def by_device(only_when_depot_is_empty):
    """Device id -> sorted names of the other tanks that carry it, without the devices of the tank being equipped."""
    items = items_cache().items
    current = g_currentVehicle.item
    found, on_current = {}, set()
    for tank in items.getVehicles(REQ_CRITERIA.INVENTORY).values():
        devices = [device.intCD for device in tank.optDevices.setupLayouts.getUniqueItems()]
        if current is not None and tank.intCD == current.intCD:
            on_current.update(devices)
            continue
        for device in devices:
            found.setdefault(device, []).append(tank.shortUserName)
    return dict((device, sorted(names)) for device, names in found.items() if device not in on_current
                and not (only_when_depot_is_empty and items.getItemByCD(device).inventoryCount))
