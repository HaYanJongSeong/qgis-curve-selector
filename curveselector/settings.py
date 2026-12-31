# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Persistent settings of the plugin.
#
# Copyright (C) 2026 Sébastien Poudroux / Kheper 3D (original Catmull-Digitize)
# Modified for CurveSelector.
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
from qgis.core import QgsSettings
from qgis.gui import QgsColorButton
from qgis.PyQt.QtGui import QColor

from .spline import ALGORITHMS as CURVE_ALGORITHMS
from .spline import DEFAULT_ALGORITHM

ALGORITHM_LABELS = {
    "catmull-rom": "Catmull-Rom",
    "bezier": "Bézier",
    "nurbs": "NURBS",
    "akima": "Akima",
    "arc3": "3점 원호 (3-point arc)",
    "chaikin": "Chaikin",
    "tcb": "TCB",
    "pchip": "단조 3차 (Monotone)",
    "natural": "자연 3차 (Natural cubic)",
    "bspline": "B-스플라인 (B-spline)",
    "clothoid": "클로소이드 (Clothoid)",
}
# UI combo entries in the canonical engine order.
ALGORITHMS = [(key, ALGORITHM_LABELS[key]) for key in CURVE_ALGORITHMS]


def loadAlgorithm():
    """Curve algorithm saved for the toolbar selector (key from ALGORITHMS)."""
    value = QgsSettings().value("curveselector/curveAlgorithm", DEFAULT_ALGORITHM, type=str)
    return value if value in ALGORITHM_LABELS else DEFAULT_ALGORITHM


def saveAlgorithm(value):
    if value in ALGORITHM_LABELS:
        QgsSettings().setValue("curveselector/curveAlgorithm", value)


SETTINGS = [
    ("curveselector/nodes", "NodeSpinBox", int, 10),
    ("curveselector/lineWidth", "LineWidthSpinBox", int, 1),
    ("curveselector/curveTension", "TightnessSpinBox", float, 0.5),
    ("curveselector/pointSpacing", "SpacingSpinBox", float, 10.0),
    ("curveselector/vertexSpacing", "VertexSpacingSpinBox", float, 0.0),
    ("curveselector/fillColor", "FillColorButton", QColor, QColor(255, 0, 0, 30)),
    ("curveselector/lineColor", "LineColorButton", QColor, QColor(255, 0, 0, 200))
]


def widgetValue(widget):
    """Current value of a settings widget (colour button or spin box)."""
    if isinstance(widget, QgsColorButton):
        return widget.color()
    return widget.value()


def setWidgetValue(widget, value):
    """Set the value of a settings widget (colour button or spin box)."""
    if isinstance(widget, QgsColorButton):
        widget.setColor(value)
    else:
        widget.setValue(value)


def loadValues(dialog):
    """Load every SETTINGS widget of `dialog` from QgsSettings."""
    settings = QgsSettings()
    for key, widgetName, type_, default in SETTINGS:
        setWidgetValue(getattr(dialog, widgetName), settings.value(key, default, type=type_))


def saveSettings(dialog):
    """Save every SETTINGS widget of `dialog` to QgsSettings."""
    settings = QgsSettings()
    for key, widgetName, _, _ in SETTINGS:
        settings.setValue(key, widgetValue(getattr(dialog, widgetName)))
