# Changelog

## 1.1.4 — 2026-12-31

### Changed

- Plugin metadata author is now **Seong (HaYanJongSeong)**; the original Catmull-Digitize author (Sébastien Poudroux / Kheper 3D) is credited as the original source in the About tab, metadata description and CREDITS.md (contact e-mail removed from CREDITS).

## 1.1.3 — 2026-12-31

### Fixed

- Polygon capture (Fill Ring / Add Ring): the closing segment (last node → first node) is now drawn as a **curve** (closed spline), and the dotted preview shows the curved closing segment too.
- `_split` exception path no longer leaves an open edit command on the layer.

### Changed

- About tab: e-mail link removed; credits now read "Seong (HaYanJongSeong) — CurveSelector (fork of Catmull-Digitize)" with original Catmull-Digitize attribution; website link points to the project GitHub repository; copyright label uses the theme text colour (readable in dark themes).
- User guide (Sphinx documentation, en/fr) is now built and included in the package — the "user guide" link in About works.
- Code review cleanups: feature operations moved to `operations.py` (Mixin), smaller helpers for reshape/split/relaxSizes/pchip endpoints, algorithm list single source, dead code and AI-slop comments removed, explicit `QgsMessageLog` error logging, ruff quality gate added (0 findings).
- Tests: 59 unit tests (added tool wiring/closed-preview/operations failure-path tests).

## 1.1.2 — 2026-12-30

### Security

- Fixed Bandit B110 (try/except/pass) findings: disconnect, cleanup and topological-editing exceptions now log instead of silently passing (Bandit: 0 issues).

### Changed

- Ponytail review cleanup: removed dead legacy NURBS interpolation helpers and unused compatibility aliases/constants (~200 lines, no behavior change).
- Archify code-analysis: 14 findings, 3 warnings — large file `curveselector.py` (1707 lines), `_transferReshapedArea` cyclomatic complexity 41, `make_release.py main` complexity 25.

## 1.1.1 — 2026-12-30

- metadata: removed deprecated supportsQt6 flag (QGIS 4 compatibility determined by qgisMaximumVersion=4.99); repository resubmission.

## 1.1 — 2026-12-30

### Added

- Eight curve algorithms beside Catmull-Rom, Bézier (3-point arc) and NURBS: **Akima**, **3-point arc**, **Chaikin**, **TCB**, **Monotone/PCHIP**, **Natural cubic**, **B-spline**, **Clothoid** — 11 algorithms total.
- Toolbar **Curve selector** and help dialog with per-algorithm GIF previews, descriptions and sources ("?" button).
- Bilingual Korean (English) UI, new original icons, `CREDITS.md` with algorithm sources.

### Changed

- Reshape: avoid-intersections checks only the per-gained area and real area overlaps (31 s → sub-second); topological transfer merges the cut-off area into the polygon containing both reshape endpoints.
- Clicked segments become solid immediately; dotted preview only from the last node to the cursor.
- Maximum vertex spacing (regular vertex density) is honoured by Bézier / 3-point arc segments.

### Metadata

- `metadata.txt` version 1.1 (the 1.0.0 entry is kept unchanged below).

### Tests

- 37 offline tests in `tests/test_curves.py` (all OK).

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
