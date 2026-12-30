#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Generate the per-algorithm animated previews (GIF) shown by the help dialog.
#
# Copyright (C) 2026 Seong (HaYanJongSeong)
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
"""Render one animated GIF per curve algorithm into curveselector/animations/.

Each animation shows the clicks one after another (red dots) and then the
curve drawn progressively by the actual curve engine (curveselector/spline.py).
The script is deterministic: fixed points, fixed frame counts, no randomness.

Usage: python3 tools/make_animations.py
Requires Pillow and numpy (numpy is already used by the curve engine).
"""
import importlib.util
import math
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLINE_PATH = os.path.join(ROOT, "curveselector", "spline.py")
OUTPUT_DIR = os.path.join(ROOT, "curveselector", "animations")

spec = importlib.util.spec_from_file_location("curveselector_spline", SPLINE_PATH)
spline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(spline)

# GIF geometry (logical pixels) and supersampling factor for smooth edges
WIDTH, HEIGHT = 300, 160
SUPERSAMPLE = 2
FRAME_DELAY_MS = 70
DRAW_FRAMES = 32
HOLD_FRAMES = 8
TENSION = 0.5

BACKGROUND = (246, 247, 249)
CURVE_COLOR = (37, 99, 235)
CURVE_HEAD = (29, 78, 216)
POINT_COLOR = (220, 38, 38)
POINT_RING = (255, 255, 255)
CLICK_HALO = (254, 202, 202)
COMPARE_COLOR = (150, 150, 150)
DASH_LENGTH = 7
DASH_GAP = 4

# Clicked points for each algorithm (logical 300x160 coordinates, kept inside
# the frame). Bezier and 3-point arc use 5 clicks so the 3-point rhythm
# (start / through / end, then end / through / end) is visible.
POINTS = {
    "catmull-rom": [(20, 120), (80, 40), (150, 110), (220, 50), (280, 100)],
    "bezier": [(24, 122), (86, 34), (150, 112), (214, 40), (276, 106)],
    "nurbs": [(24, 124), (84, 30), (150, 122), (216, 32), (276, 108)],
    "akima": [(20, 120), (100, 30), (110, 120), (120, 30), (280, 110)],
    "arc3": [(26, 124), (88, 36), (152, 114), (216, 44), (274, 104)],
    "chaikin": [(24, 126), (82, 30), (150, 122), (220, 32), (276, 102)],
    "tcb": [(22, 118), (82, 34), (150, 114), (218, 40), (278, 96)],
    "pchip": [(22, 110), (74, 36), (120, 106), (176, 34), (226, 108), (278, 58)],
    "natural": [(22, 126), (92, 36), (158, 118), (232, 38), (280, 106)],
    "bspline": [(26, 124), (88, 34), (152, 118), (214, 38), (274, 102)],
    "clothoid": [(22, 116), (86, 48), (150, 108), (214, 52), (278, 98)],
}

# Order of the help dialog blocks
KEYS = (
    "catmull-rom", "bezier", "nurbs", "akima", "arc3", "chaikin",
    "tcb", "pchip", "natural", "bspline", "clothoid",
)


def trace_curve(algorithm, points):
    """Polyline (list of (x, y)) produced by spline.segments() for `points`."""
    nodes = [spline.Node(x, y) for x, y in points]
    segments = spline.segments(nodes, TENSION, 90, closed=False, algorithm=algorithm)
    joined = spline.join(segments)
    if len(joined) < 2:
        joined = [(float(x), float(y)) for x, y in points]
    return joined


def partial_polyline(points, fraction):
    """First `fraction` of a polyline, cut by arc length (starts at points[0])."""
    fraction = max(0.0, min(1.0, fraction))
    if fraction <= 0.0 or len(points) < 2:
        return [points[0]]
    lengths = [math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
               for i in range(len(points) - 1)]
    total = sum(lengths)
    if total <= 0.0:
        return [points[0], points[-1]]
    target = total * fraction
    out = [points[0]]
    walked = 0.0
    for i, length in enumerate(lengths):
        if walked + length <= target:
            out.append(points[i + 1])
            walked += length
            continue
        remaining = target - walked
        t = remaining / length if length > 0 else 0.0
        ax, ay = points[i]
        bx, by = points[i + 1]
        out.append((ax + (bx - ax) * t, ay + (by - ay) * t))
        break
    if len(out) < 2:
        out.append(points[0])
    return out


def draw_points(draw, points, visible_count, halo_index=None):
    """Red click dots for the first `visible_count` points; optional click halo."""
    for index in range(visible_count):
        x, y = points[index]
        x *= SUPERSAMPLE
        y *= SUPERSAMPLE
        if index == halo_index:
            r = 11 * SUPERSAMPLE
            draw.ellipse((x - r, y - r, x + r, y + r), fill=CLICK_HALO)
        r = 6.4 * SUPERSAMPLE
        draw.ellipse((x - r, y - r, x + r, y + r), fill=POINT_RING)
        r = 4.4 * SUPERSAMPLE
        draw.ellipse((x - r, y - r, x + r, y + r), fill=POINT_COLOR)


def draw_curve(draw, curve, fraction):
    part = partial_polyline(curve, fraction)
    if len(part) < 2:
        return
    scaled = [(x * SUPERSAMPLE, y * SUPERSAMPLE) for x, y in part]
    draw.line(scaled, fill=CURVE_COLOR, width=int(round(3.2 * SUPERSAMPLE)), joint="curve")
    hx, hy = scaled[-1]
    r = 3.4 * SUPERSAMPLE
    draw.ellipse((hx - r, hy - r, hx + r, hy + r), fill=CURVE_HEAD)


def draw_dashed_polyline(draw, points, color, width, dash_length, gap_length):
    """Dashed polyline in draw coordinates using a constant arc-length pattern."""
    pattern = dash_length + gap_length
    walked = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        length = math.hypot(x1 - x0, y1 - y0)
        if length <= 0.0:
            continue
        position = 0.0
        while position < length:
            phase = walked % pattern
            if phase < dash_length:
                step = min(dash_length - phase, length - position)
                start = position / length
                end = (position + step) / length
                draw.line(((x0 + (x1 - x0) * start, y0 + (y1 - y0) * start),
                           (x0 + (x1 - x0) * end, y0 + (y1 - y0) * end)),
                          fill=color, width=width)
            else:
                step = min(pattern - phase, length - position)
            position += step
            walked += step


def draw_overlay(draw, curve):
    scaled = [(x * SUPERSAMPLE, y * SUPERSAMPLE) for x, y in curve]
    draw_dashed_polyline(draw, scaled, COMPARE_COLOR,
                         int(round(1 * SUPERSAMPLE)),
                         DASH_LENGTH * SUPERSAMPLE,
                         DASH_GAP * SUPERSAMPLE)


def render_frames(points, curve, overlay=None):
    """Logical-size RGB frames: clicks appear, then the curve is drawn."""
    frames = []
    for index in range(len(points)):
        # clicking: one frame with the halo, one settled frame
        for halo in (index, None):
            image = Image.new("RGB", (WIDTH * SUPERSAMPLE, HEIGHT * SUPERSAMPLE), BACKGROUND)
            draw = ImageDraw.Draw(image)
            draw_points(draw, points, index + 1, halo_index=halo)
            frames.append(image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
    for step in range(1, DRAW_FRAMES + 1):
        fraction = step / float(DRAW_FRAMES)
        image = Image.new("RGB", (WIDTH * SUPERSAMPLE, HEIGHT * SUPERSAMPLE), BACKGROUND)
        draw = ImageDraw.Draw(image)
        if overlay is not None:
            draw_overlay(draw, overlay)
        draw_curve(draw, curve, fraction)
        draw_points(draw, points, len(points))
        frames.append(image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
    for _ in range(HOLD_FRAMES):
        image = Image.new("RGB", (WIDTH * SUPERSAMPLE, HEIGHT * SUPERSAMPLE), BACKGROUND)
        draw = ImageDraw.Draw(image)
        if overlay is not None:
            draw_overlay(draw, overlay)
        draw_curve(draw, curve, 1.0)
        draw_points(draw, points, len(points))
        frames.append(image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))
    return frames


def save_gif(frames, path):
    """Write a looped GIF sharing one palette built from the final frame."""
    master = frames[-1].quantize(colors=64, method=Image.Quantize.MEDIANCUT,
                                 dither=Image.Dither.NONE)
    palette_frames = [frame.quantize(palette=master, dither=Image.Dither.NONE)
                      for frame in frames]
    palette_frames[0].save(path, save_all=True, append_images=palette_frames[1:],
                           duration=FRAME_DELAY_MS, loop=0, disposal=2, optimize=False)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for key in KEYS:
        points = POINTS[key]
        curve = trace_curve(key, points)
        xs = [p[0] for p in curve]
        ys = [p[1] for p in curve]
        if min(xs) < 4 or max(xs) > WIDTH - 4 or min(ys) < 4 or max(ys) > HEIGHT - 4:
            print("WARNING: %s curve leaves the frame: x %.1f..%.1f, y %.1f..%.1f"
                  % (key, min(xs), max(xs), min(ys), max(ys)))
        overlay = trace_curve("catmull-rom", points) if key == "akima" else None
        frames = render_frames(points, curve, overlay=overlay)
        path = os.path.join(OUTPUT_DIR, key + ".gif")
        save_gif(frames, path)
        size_kb = os.path.getsize(path) / 1024.0
        print("%-12s %3d frames  %3d points  %6.1f KB  x %.1f..%.1f y %.1f..%.1f"
              % (key, len(frames), len(points), size_kb,
                 min(xs), max(xs), min(ys), max(ys)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
