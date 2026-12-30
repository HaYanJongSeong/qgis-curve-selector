# Credits / 출처

## 원저작자 (Original author)

- **Catmull-Digitize 1.1** — Copyright (C) 2026 **Sébastien Poudroux (Kheper 3D)**.
- Contact: sebastien.poudroux@kheper3d.com
- License: **GNU General Public License v2 or later** (GPL-2.0-or-later).

## 포크 (Fork)

- **CurveSelector** — modifications Copyright (C) 2026 **Seong (HaYanJongSeong)**.
- Repository: https://github.com/HaYanJongSeong/qgis-curve-selector
- License: **GNU General Public License v2 or later** (GPL-2.0-or-later), same as the original.
- The original `LICENSE` file (GPL-2.0) is kept unchanged.

Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong).

## 포크 변경 요약 (Changes in this fork)

- Renamed the plugin from Catmull-Digitize to CurveSelector (new `curveselector/...` QGIS settings group).
- Added selectable curve algorithms: Catmull-Rom (centripetal, default), Bézier (click-only 3-point arcs),
  NURBS (QGIS-style control points), Akima, 3-point arc, Chaikin, TCB, Monotone (PCHIP),
  Natural cubic, B-spline and Clothoid (Euler spiral).
- Topological editing and topological reshape area transfer; reshape lines starting/ending inside a polygon;
  polygonal cleanup of GeometryCollection results.
- Avoid-intersection blockers cached per operation; reshape avoid-intersection checks restricted to the gained area.
- Regular vertex density (maximum distance between vertices), points along a curve (point layers),
  live preview, shortcut editor, bilingual Korean/English interface and metadata.
- Offline curve-engine tests (`tests/test_curves.py`, 35 tests).

## 아이콘과 로고 (Icons and logo)

All icons and PNG graphics under `curveselector/icons/` are **new, original CurveSelector designs**
(teal/blue palette with a Bézier curve motif), created for this fork. They are **not** copies of the
Catmull-Digitize / Kheper 3D icon set, and no original Catmull-Digitize icon artwork is redistributed.

- File names are kept unchanged so the code and the `.ui` file keep working.
- `logoKheper3D.svg` keeps its file name for compatibility, but its content is the **CurveSelector logo**,
  not the Kheper 3D logo.
- `info.png`, `shortcut_icon.png` and `shortcut_icon_small.png` are generated from the same original design.
- `curveselector/help/source/_static/img/plugin_icon.svg` is a copy of the new `plugin_icon.svg`.

## 저작권 고지 유지 (Attribution)

The original copyright and GPL notice are kept in every source file header, in `curveselector/metadata.txt`
(description / about), in both README files and in this CREDITS file.
