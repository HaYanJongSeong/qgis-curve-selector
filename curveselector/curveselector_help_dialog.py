# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Help dialog: animated preview, bilingual description and source of every
# curve algorithm.
#
# Copyright (C) 2026 Seong (HaYanJongSeong)
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
import os

from qgis.PyQt.QtCore import Qt, QCoreApplication
from qgis.PyQt.QtGui import QMovie
from qgis.PyQt.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                                 QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

ANIMATIONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "animations")
PREVIEW_WIDTH = 300
PREVIEW_HEIGHT = 160

# key, title, description (Korean + English), source (Korean + English)
ALGORITHM_HELP = (
    (
        "catmull-rom",
        "Catmull-Rom",
        "클릭한 모든 점을 지나는 구심 Catmull-Rom 스플라인. "
        "(Centripetal Catmull-Rom spline through every clicked point.)",
        "출처: Catmull & Rom 1974; centripetal: Barry & Goldman 1988 / Yuksel et al. 2011 "
        "(Source: Catmull & Rom 1974; centripetal: Barry & Goldman 1988 / Yuksel et al. 2011)",
    ),
    (
        "bezier",
        "Bézier",
        "클릭 3점(시작·통과점·끝)을 지나는 2차 Bézier 호. 첫 호는 3클릭, 다음 호부터 2클릭. "
        "(Quadratic Bézier arc through 3 clicks: start / through / end; first arc 3 clicks, "
        "then 2 per arc.)",
        "출처: P. Bézier / P. de Casteljau; 3-point formula C = 2*through - (start+end)/2 "
        "(Source: P. Bézier / P. de Casteljau; 3-point formula C = 2*through - (start+end)/2)",
    ),
    (
        "nurbs",
        "NURBS",
        "QGIS 'Digitize with NURBS Curve' 와 같은 방식: 클릭점이 제어점, 3차, 균일 clamped knot. "
        "(Same as QGIS Digitize with NURBS Curve: clicked points are control points, degree 3, "
        "clamped uniform knots.)",
        "출처: de Boor / Cox–de Boor; QGIS(QGIS, GPL-2.0-or-later) 동작 기준, 독자 구현 "
        "(Source: de Boor / Cox–de Boor; behavior matched to QGIS (GPL-2.0-or-later), "
        "independent implementation)",
    ),
    (
        "akima",
        "Akima",
        "양옆 2점씩 5개 기울기의 가중평균으로 접선을 정하는 국소 3차 보간. "
        "(Local cubic Hermite using weighted average of 5 surrounding slopes.)",
        "출처: H. Akima, J. ACM 1970 (Source: H. Akima, J. ACM 1970)",
    ),
    (
        "arc3",
        "3점 원호 (3-point arc)",
        "시작·통과·끝 3점의 외접원 호(일직선이면 선분). QGIS 'Digitize with Curve'와 같은 클릭 리듬. "
        "(Circular arc through 3 points; QGIS Digitize with Curve rhythm.)",
        "출처: QGIS Digitize with Curve 동작(QGIS, GPL-2.0-or-later), 독자 구현 "
        "(Source: QGIS Digitize with Curve behavior (QGIS, GPL-2.0-or-later), "
        "independent implementation)",
    ),
    (
        "chaikin",
        "Chaikin",
        "꼭짓점을 1/4·3/4 지점 두 점으로 반복 치환하는 코너 깎기 세분화(근사). "
        "(Corner-cutting subdivision; approximating, endpoints kept.)",
        "출처: G. Chaikin 1974 (Source: G. Chaikin 1974)",
    ),
    (
        "tcb",
        "TCB (Kochanek–Bartels)",
        "Catmull-Rom을 tension·bias·continuity로 일반화한 TCB 스플라인. "
        "(Kochanek–Bartels (TCB) spline; tension from the setting.)",
        "출처: Kochanek & Bartels, SIGGRAPH 1984 "
        "(Source: Kochanek & Bartels, SIGGRAPH 1984)",
    ),
    (
        "pchip",
        "단조 3차 (PCHIP / Monotone)",
        "극값에서 접선을 눕혀 오버슈트를 막는 단조 3차 보간. "
        "(Monotone cubic interpolation, no overshoot.)",
        "출처: Fritsch & Carlson 1980; Fritsch & Butland 1984 "
        "(Source: Fritsch & Carlson 1980; Fritsch & Butland 1984)",
    ),
    (
        "natural",
        "자연 3차 (Natural cubic)",
        "양끝 2차도함수 0 경계의 전역 C2 3차 스플라인. "
        "(Natural cubic spline, C2 everywhere.)",
        "출처: Schoenberg 계열 전통 3차 스플라인 "
        "(Source: classical cubic spline of the Schoenberg family)",
    ),
    (
        "bspline",
        "B-스플라인 (B-spline)",
        "균일 3차 B-spline(가중치·knot 없음, 끝점 고정). "
        "(Uniform cubic B-spline; approximating, endpoints pinned.)",
        "출처: Cox–de Boor (Source: Cox–de Boor)",
    ),
    (
        "clothoid",
        "클로소이드 (Clothoid)",
        "곡률이 호 길이에 비례하는 완화곡선(오일러 나선). "
        "(Euler spiral / clothoid, curvature linear in arc length.)",
        "출처: Euler/Cornu; 도로 선형 설계 완화곡선 "
        "(Source: Euler/Cornu; road alignment transition curves)",
    ),
)


class CurveAlgorithmHelpDialog(QDialog):
    """Scrollable help: one block per curve algorithm (GIF preview + text + source)."""

    def __init__(self, parent=None):
        super(CurveAlgorithmHelpDialog, self).__init__(parent)
        self.setObjectName("CurveSelectorAlgorithmHelpDialog")
        self.setWindowTitle(self.tr("곡선 알고리즘 안내 (Curve algorithms)"))
        self.setModal(False)
        self.setSizeGripEnabled(True)
        self.resize(390, 720)
        self.movies = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        scroll = QScrollArea(self)
        scroll.setObjectName("CurveSelectorHelpScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget(scroll)
        content.setObjectName("CurveSelectorHelpContent")
        blocks = QVBoxLayout(content)
        blocks.setContentsMargins(6, 6, 6, 6)
        blocks.setSpacing(18)

        for index, (key, title, description, source) in enumerate(ALGORITHM_HELP):
            if index:
                separator = QFrame(content)
                separator.setFrameShape(QFrame.Shape.HLine)
                separator.setFrameShadow(QFrame.Shadow.Sunken)
                blocks.addWidget(separator)
            blocks.addWidget(self._buildBlock(content, key, title, description, source))
        blocks.addStretch(1)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.closeButton = QPushButton(self.tr("닫기 (Close)"), self)
        self.closeButton.setObjectName("CurveSelectorHelpCloseButton")
        self.closeButton.setDefault(True)
        self.closeButton.clicked.connect(self.close)
        buttons.addWidget(self.closeButton)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------ helpers
    def tr(self, message):
        return QCoreApplication.translate("CurveSelector", message)

    def _buildBlock(self, parent, key, title, description, source):
        block = QWidget(parent)
        block.setObjectName("CurveAlgorithmBlock_" + key)
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        heading = QLabel("<b>{0}</b>".format(title), block)
        heading.setObjectName("CurveAlgorithmTitle_" + key)
        font = heading.font()
        font.setPointSizeF(font.pointSizeF() * 1.15)
        heading.setFont(font)
        layout.addWidget(heading)

        preview = QLabel(block)
        preview.setObjectName("CurveAlgorithmPreview_" + key)
        preview.setFixedSize(PREVIEW_WIDTH, PREVIEW_HEIGHT)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        path = os.path.join(ANIMATIONS_DIR, key + ".gif")
        if os.path.exists(path):
            movie = QMovie(path)
            movie.setCacheMode(QMovie.CacheMode.CacheAll)
            preview.setMovie(movie)
            self.movies.append(movie)
            movie.start()
        else:
            preview.setText(self.tr("미리보기를 찾을 수 없습니다 (Preview not found)"))
        layout.addWidget(preview)

        text = QLabel(description, block)
        text.setObjectName("CurveAlgorithmDescription_" + key)
        text.setWordWrap(True)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(text)

        source_label = QLabel(source, block)
        source_label.setObjectName("CurveAlgorithmSource_" + key)
        source_label.setWordWrap(True)
        source_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        source_label.setStyleSheet("color: #6b6b6b;")
        source_font = source_label.font()
        source_font.setPointSizeF(source_font.pointSizeF() * 0.9)
        source_label.setFont(source_font)
        layout.addWidget(source_label)
        return block

    # ------------------------------------------------------------------ events
    def showEvent(self, event):
        for movie in self.movies:
            if movie.state() == QMovie.MovieState.Paused:
                movie.setPaused(False)
        super(CurveAlgorithmHelpDialog, self).showEvent(event)

    def hideEvent(self, event):
        for movie in self.movies:
            if movie.state() == QMovie.MovieState.Running:
                movie.setPaused(True)
        super(CurveAlgorithmHelpDialog, self).hideEvent(event)

    def closeEvent(self, event):
        for movie in self.movies:
            movie.stop()
        super(CurveAlgorithmHelpDialog, self).closeEvent(event)
