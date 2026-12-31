# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Location of the local user documentation.
#
# Copyright (C) 2026 Sébastien Poudroux / Kheper 3D
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
"""Where to find the user documentation (built with Sphinx in help/)."""
import os

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QLocale, QUrl

_HELP_DIR = os.path.join(os.path.dirname(__file__), "help", "build", "html")


def qgis_language():
    """Two-letter code of the QGIS interface language (e.g. "fr")."""
    locale = ""
    try:
        locale = QgsApplication.locale() or ""
    except (AttributeError, RuntimeError):
        # QGIS application not initialised (scripts, tests): fall back on the settings below
        locale = ""
    if len(locale) < 2 or locale.upper() == "C":
        # QGIS sets its locale at startup; read the settings if it was not done (scripts, tests)
        settings = QgsSettings()
        if settings.value("locale/overrideFlag", False, type=bool):
            locale = settings.value("locale/userLocale", "", type=str) or ""
        if len(locale) < 2:
            locale = QLocale().name()
    return locale[:2].lower()


def doc_language():
    """Documentation language following the QGIS language (French or English)."""
    return "fr" if qgis_language() == "fr" else "en"


def doc_url():
    """QUrl of the local documentation copy in the QGIS language, or None if it is not installed."""
    path = os.path.join(_HELP_DIR, doc_language(), "index.html")
    return QUrl.fromLocalFile(path) if os.path.exists(path) else None
