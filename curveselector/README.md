# CurveSelector

Fork of Catmull-Digitize (Sébastien Poudroux / Kheper 3D) with a selectable curve
algorithm. QGIS plugin to digitize lines and polygons mixing **smooth curves and
straight lines with a single tool**.

Curves pass through every clicked point; hold <kbd>Ctrl</kbd> while clicking to
place a cusp node (sharp corner). Eleven curve algorithms are available in the
toolbar selector and in the settings dialog (*Settings...*, shortcut `P`).
The **?** button at the end of the toolbar (or next to the algorithm in the
settings dialog) opens the **Curve algorithm help**: an animated GIF preview
of each algorithm being drawn, a Korean (English) description and its source:

- **Catmull-Rom**: centripetal Catmull-Rom spline (original engine, default)
- **Bézier**: click-only 3-point arc style: 3 consecutive clicks are start / a point the curve passes through / end (quadratic Bézier through them); after the first arc each new arc reuses the end point and needs 2 more clicks — same click rhythm as QGIS "Digitize with Curve", drawn as Bézier. An incomplete tail is joined straight.
- **NURBS**: QGIS-style NURBS: clicked points are control points, degree 3, clamped uniform knot vector, de Boor sampling (closed rings append the first control point)
- **Akima**: local Akima cubic spline (weighted 5-slope tangents), passes through the points
- **3-point arc**: QGIS "Digitize with Curve" style circular arc through 3 consecutive points (start / through / end), straight if collinear; 2 clicks per arc after the first arc
- **Chaikin**: Chaikin corner-cutting subdivision (quadratic B-spline limit, approximating), end points fixed
- **TCB**: Kochanek-Bartels (cardinal extension), plugin tension value, bias = continuity = 0, passes through the points
- **Monotone**: Fritsch-Carlson monotone cubic (PCHIP, zero tangent at extrema), passes through the points
- **Natural cubic**: natural cubic spline (C2, zero end second derivatives), passes through the points
- **B-spline**: uniform cubic B-spline (approximating), end points clamped by duplicated control points
- **Clothoid**: Euler spiral (curvature proportional to arc length), linear curvature interpolation with numerical integration

## Features

- curved and straight segments in the same shape, with a live preview while drawing
- smooth closing of polygons (requires snapping and self-snapping)
- snapping and tracing support, "avoid intersections" respected
- topological editing and topological reshape transfer (kept from the fork)
- add ring, fill ring, reshape and split features with the same curves
- points at a regular spacing along a curve (point layers)
- regular vertex density (maximum distance between vertices), adjustable tension
- customizable keyboard shortcuts, line style and colours
- per-algorithm animated GIF previews with Korean (English) descriptions and sources (help dialog)
- bilingual Korean (English) interface labels and tooltips

Compatible with **QGIS 3.30+ and QGIS 4** (Qt5 and Qt6). No new external dependency
(numpy is already provided with QGIS and was used by the original engine).

## Shortcuts

`D` digitize freely, `H` add a ring, `F` fill a ring, `R` reshape, `O` split,
`N` points along the curve, `P` settings. All unchanged from Catmull-Digitize.

## Tests

```bash
python3 tests/test_curves.py
```

## Building the plugin package

```bash
python make_release.py --no-doc
# -> dist/CurveSelector-1.1.zip
```

## License

Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later.
CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong).
Released under the GNU General Public License v2 or later, see [LICENSE](LICENSE) and [CREDITS.md](CREDITS.md).

원본 Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later.
CurveSelector 수정 부분 — Copyright (C) 2026 Seong (HaYanJongSeong). 출처와 변경 요약은 [CREDITS.md](CREDITS.md).
