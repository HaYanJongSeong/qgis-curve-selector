# Changelog

## 1.0.0 — 2026-12-30

First CurveSelector release, forked from Catmull-Digitize 1.1.

### Added

- Curve algorithm selection in the settings dialog: **Catmull-Rom** (default), **Bézier** (cubic Bézier chain through the nodes, control points from Catmull-Rom tangents), **NURBS** (interpolating B-spline, de Boor sampling; periodic knots for closed rings).
- The selected algorithm is used by every tool (digitize, add ring, fill ring, reshape, split, points along curve); shortcuts stay the same (D/H/F/R/O/N, P settings).

### Changed (from Catmull-Digitize 1.1)

- Renamed to CurveSelector (plugin package `curveselector`, settings group `curveselector/*`).
- Topological editing: new vertices are added to every editable spatial layer (`addTopologicalPoints`); split topology points cross layers.
- Topological reshape transfer: cut-off area is merged into the same-layer neighbour that overlaps/abuts it the most (largest overlap area → shared boundary length → feature area); gained area is subtracted from that neighbour. Container/overlay polygons are ignored when giving area.
- Reshape accepts lines that start and end inside the polygon: the line is closed into a ring and unioned.
- Boolean/makeValid results are reduced to their polygonal part (`_polygonal`), so a GeometryCollection never reaches a MultiPolygon column.
- Avoid-intersection features are fetched once per operation (`_avoidBlockers`) and reused with a bbox pre-filter.
- Topological points use the clicked nodes, not the sampled spline vertices (performance on large layers).

### Tests

- 23 offline tests in `tests/test_curves.py` (node passing, endpoints, cusp/trace splits, closed ring area, max spacing, Bézier tangent continuity, NURBS open/closed, default compatibility).
