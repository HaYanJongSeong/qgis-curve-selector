# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Persistent settings of the plugin.
#
# Copyright (C) 2026 Sébastien Poudroux / Kheper 3D (original Catmull-Digitize)
# Contact: sebastien.poudroux@kheper3d.com
# Modified for CurveSelector.
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QComboBox
from qgis.core import QgsSettings
from qgis.gui import QgsColorButton

DEFAULT_ALGORITHM = "catmull-rom"

ALGORITHMS = [
    ("catmull-rom", "Catmull-Rom"),
    ("bezier", "Bézier"),
    ("nurbs", "NURBS"),
    ("akima", "Akima"),
    ("arc3", "3점 원호 (3-point arc)"),
    ("chaikin", "Chaikin"),
    ("tcb", "TCB"),
    ("pchip", "단조 3차 (Monotone)"),
    ("natural", "자연 3차 (Natural cubic)"),
    ("bspline", "B-스플라인 (B-spline)"),
    ("clothoid", "클로소이드 (Clothoid)"),
]


def loadAlgorithm():
    """Curve algorithm saved for the toolbar selector (key from ALGORITHMS)."""
    value = QgsSettings().value("curveselector/curveAlgorithm", DEFAULT_ALGORITHM, type=str)
    return value if any(value == key for key, _ in ALGORITHMS) else DEFAULT_ALGORITHM


def saveAlgorithm(value):
    if any(value == key for key, _ in ALGORITHMS):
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
    """Current value of a settings widget (colour button, combo box or spin box)."""
    if isinstance(widget, QgsColorButton):
        return widget.color()
    if isinstance(widget, QComboBox):
        data = widget.currentData()
        return data if data is not None else widget.currentText()
    return widget.value()


def setWidgetValue(widget, value):
    """Set the value of a settings widget (colour button, combo box or spin box)."""
    if isinstance(widget, QgsColorButton):
        widget.setColor(value)
    elif isinstance(widget, QComboBox):
        index = widget.findData(value)
        if index < 0:
            index = widget.findText(str(value))
        if index >= 0:
            widget.setCurrentIndex(index)
    else:
        widget.setValue(value)


def loadValues(widget):
    for key, widgetName, type_, default in SETTINGS:
        if widgetName == widget.objectName():
            return QgsSettings().value(key, default, type=type_)


def saveSettings(widget):
    for key, widgetName, _, _ in SETTINGS:
        if widgetName == widget.objectName():
            QgsSettings().setValue(key, widgetValue(widget))


def restoreSettings(widget):
    for key, widgetName, _, default in SETTINGS:
        if widgetName == widget.objectName():
            QgsSettings().remove(key)
            setWidgetValue(widget, default)
