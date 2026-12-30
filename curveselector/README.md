# CurveSelector

Fork of Catmull-Digitize (Sébastien Poudroux / Kheper 3D) with a selectable curve
algorithm. QGIS plugin to digitize lines and polygons mixing **smooth curves and
straight lines with a single tool**.

Curves pass through every clicked point; hold <kbd>Ctrl</kbd> while clicking to
place a cusp node (sharp corner). Three curve algorithms are available in the
settings dialog (*Settings...*, shortcut `P`):

- **Catmull-Rom**: centripetal Catmull-Rom spline (original engine, default)
- **Bézier**: click-only 3-point arc style: 3 consecutive clicks are start / a point the curve passes through / end (quadratic Bézier through them); after the first arc each new arc reuses the end point and needs 2 more clicks — same click rhythm as QGIS "Digitize with Curve", drawn as Bézier. An incomplete tail is joined straight.
- **NURBS**: QGIS-style NURBS: clicked points are control points, degree 3, clamped uniform knot vector, de Boor sampling (closed rings append the first control point)

## Features

- curved and straight segments in the same shape, with a live preview while drawing
- smooth closing of polygons (requires snapping and self-snapping)
- snapping and tracing support, "avoid intersections" respected
- topological editing and topological reshape transfer (kept from the fork)
- add ring, fill ring, reshape and split features with the same curves
- points at a regular spacing along a curve (point layers)
- regular vertex density (maximum distance between vertices), adjustable tension
- customizable keyboard shortcuts, line style and colours
- French and English interface and user guide sources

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
# -> dist/CurveSelector-1.0.0.zip
```

## License

Copyright (C) 2026 Sébastien Poudroux / Kheper 3D.
Modified for CurveSelector. Released under the GNU General Public License v2 or
later, see [LICENSE](LICENSE).
