"""The one place that creates the application's QSettings (alpha.6 isolated profiles).

Without a profile this is `QSettings("StatExplore", "StatExplore")` -- the same registry keys as every earlier
version. With a profile (`--profile <dir>` or STATEXPLORE_PROFILE_DIR) it is the INI file `<dir>/settings.ini`, and
nothing is read from or written to the registry."""
from __future__ import annotations

from PySide6.QtCore import QSettings

from ..core.profile import settings_file


def app_settings() -> QSettings:
    ini = settings_file()
    if ini is None:
        return QSettings("StatExplore", "StatExplore")
    ini.parent.mkdir(parents=True, exist_ok=True)
    return QSettings(str(ini), QSettings.IniFormat)
