"""Reads and sets the same mouse sensitivities as the sliders in the game's own settings."""
from account_helpers.AccountSettings import AccountSettings
from account_helpers.settings_core.settings_constants import CONTROLS
from helpers import dependency
from skeletons.account_helpers.settings_core import ISettingsCore

LOWEST = 0.01
HIGHEST = 10.0

KEYS = (
    ('arcade', CONTROLS.MOUSE_ARCADE_SENS),
    ('sniper', CONTROLS.MOUSE_SNIPER_SENS),
    ('strategic', CONTROLS.MOUSE_STRATEGIC_SENS),
    ('trajectory', CONTROLS.MOUSE_ASSIST_AIM_SENS),
    ('freecam', CONTROLS.MOUSE_FREECAM_SENS),
)


def settings_core():
    return dependency.instance(ISettingsCore)


def current():
    return dict((name, round(AccountSettings.getSettings(key), 2)) for name, key in KEYS)


def store(values):
    """Sets the values that differ at two decimals, so a finer one from the game's slider stays until it is changed."""
    shown = current()
    changed = dict((key, round(float(values[name]), 2)) for name, key in KEYS
                   if name in values and round(float(values[name]), 2) != shown[name])
    if changed:
        settings_core().applySettings(changed)
    for key, value in changed.items():
        if AccountSettings.getSettings(key) != value:
            AccountSettings.setSettings(key, value)
    return changed
