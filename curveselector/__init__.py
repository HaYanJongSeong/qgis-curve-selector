# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Plugin entry point: makes the plugin known to QGIS.
#
# Copyright (C) 2026 Sébastien Poudroux / Kheper 3D
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
"""QGIS plugin entry point."""


def classFactory(iface):
    """Return the CurveSelector plugin class for the QGIS interface `iface`."""
    from .curveselector import CurveSelector
    return CurveSelector(iface)
