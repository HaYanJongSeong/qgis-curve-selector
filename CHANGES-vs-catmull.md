# CurveSelector — changes vs catmull-digitize (fork commit de937ec)

Base: `/var/home/Miriam/ShareDrive/Hermes/.hermes/work/catmull-digitize` (commit `de937ec`),
itself a fork of Seboon/catmull-digitize 1.1 with local patches.

New working directory: `/var/home/Miriam/ShareDrive/Hermes/.hermes/work/curveselector/`.
Plugin package folder: `curveselector/` (zip root folder `curveselector/`).
All source identifiers are ASCII; comments/UI strings may be Korean/French/English.

## 1. Renames and labels

- Files:
  - `catmull_digitize.py` → `curveselector.py`
  - `catmull_digitize_settings_dialog.py` → `curveselector_settings_dialog.py`
  - `catmull_digitize_settings_dialog_base.ui` → `curveselector_settings_dialog_base.ui`
  - `i18n/CatmullDigitize_fr.ts` → `i18n/CurveSelector_fr.ts`
    (stale binary `CatmullDigitize_fr.qm` removed: it was compiled with the old
    `CatmullDigitize` translation context; rebuild it with lrelease when translations change)
  - `make_release.py` moved to the workdir root and adapted to the `curveselector/` package folder
- Classes: `CatmullDigitize` → `CurveSelector`, `CatmullDigitizeTool` → `CurveSelectorTool`,
  `CatmullDigitizeSettingsDialog` → `CurveSelectorSettingsDialog`
- Labels/messages: `"Catmull-Digitize - ..."` → `"CurveSelector - ..."` (all menu/toolbar actions),
  dialog title `CurveSelector Settings`, About title, message bar titles, edit command names,
  action object names (`CurveSelector/digitize`, …), toolbar `CurveSelector`, help action,
  `tr()` translation context `CurveSelector`
- `__init__.py`: `classFactory(iface)` imports `.curveselector.CurveSelector`
- `metadata.txt`: `name=CurveSelector`, `version=1.0.0`, updated description/about/tags/changelog,
  original author `Sébastien Poudroux (Kheper 3D) - modified for CurveSelector`, original email kept,
  upstream homepage/repository/tracker kept for attribution
- Settings group: new `curveselector/...` keys (`curveselector/curveAlgorithm`,
  `curveselector/nodes`, `curveselector/curveTension`, `curveselector/pointSpacing`,
  `curveselector/vertexSpacing`, `curveselector/lineWidth`, `curveselector/lineColor`,
  `curveselector/fillColor`, `curveselector/modifierShortcuts/...`), separate from
  `CatmullDigitize/...`; legacy `FreeFormDigitize` migration helper removed
- `doc.py`: `ONLINE_DOC_URL = ""` (no invented fork URL; local docs are looked up in
  `help/build/html` if built, otherwise the About tab shows "Documentation not available")

## 2. Fork patches kept (all still present)

1. Topological editing: `_topologicalPoints`, `_nodeTopologicalPoints`,
   calls from `_digitize` / `_addRing` / `_fillRing` / `_reshape`, and cross-layer
   propagation in `_split`.
2. `_avoidBlockers` cache + `_avoidIntersections(..., blockers)`.
3. `_transferReshapedArea`: topological reshape area transfer to the same-layer boundary
   neighbour (overlap area → shared boundary length → area; `take` subtracts from neighbour;
   `give` only with container filter).
4. `_lineEndsInside` + `_loopUnion`: in→in reshape fallback closing the drawn line into a ring
   and unioning it.

## 3. Curve algorithms (spline.py)

Public contract preserved: `Node`, `catmullRomSpline`, `segments(nodes, tension, samples,
closed=False, max_spacing=None, algorithm="catmull-rom")`, `interpolate_run(...)` (algorithm
appended at the end), `join`, `sample_along`. Default algorithm is Catmull-Rom, so existing
callers/tests with the old signature return the identical result. Output is still a list of
numpy arrays (one per consecutive node pair; `join` returns `(x, y)` tuples converted to
`QgsPointXY` by `currentGeometry`). Cusp breaks, traced segments, phantom end control points,
`samples` count and `max_spacing` regular-density resampling are honoured for all algorithms.

### Catmull-Rom (`catmull-rom`, default)
Original centripetal Catmull-Rom (Barry–Goldman) unchanged:
knot `t_{i+1} = t_i + |P_{i+1} - P_i|^α`, α = tension (0 uniform, 0.5 centripetal, 1 chordal),
segment between P1/P2 sampled on `[t1, t2]`; coincident points fall back to linear.

### Bézier (`bezier`)
Cubic Bézier chain through the clicked nodes. Per segment P1→P2 with neighbours P0, P3:
knots as above, Catmull-Rom tangent vectors re-parametrized on u∈[0,1]:
`T1 = (P2 - P0) * (t2 - t1) / (t2 - t0)`,
`T2 = (P3 - P1) * (t2 - t1) / (t3 - t1)`;
Bézier control points `C1 = P1 + T1/3`, `C2 = P2 - T2/3`,
`B(u) = (1-u)^3 P1 + 3(1-u)^2 u C1 + 3(1-u)u^2 C2 + u^3 P2`.
Open runs use the same 1% phantom end points as Catmull-Rom; closed runs wrap the neighbours
(P_{i-1}, P_i, P_{i+1}, P_{i+2}). Endpoints are forced exactly to P1/P2; 2-node runs stay straight;
per-segment results are LRU-cached and support `max_spacing` resampling.

### NURBS (`nurbs`)
Interpolating rational B-spline with weights = 1 (reduces to a B-spline), uniform knot vectors,
de Boor sampling.

- Open run (n ≥ 3): degree p = min(3, n-1); clamped uniform knot vector
  `[0×(p+1), j/(n-p) for j=1..n-p-1, 1×(p+1)]`; parameters `t_i = i/(n-1)`; collocation matrix
  `A[i,j] = N_{j,p}(t_i)` (Cox–de Boor recursion); control points `C = A^{-1} P` (least-squares
  fallback if singular); each span `t_i..t_{i+1}` sampled by de Boor and endpoints pinned to the
  clicked nodes.
- Closed ring (n ≥ 3): periodic uniform cubic B-spline (knot spacing 1, degree 3), cyclic
  collocation row built from the uniform basis at integer parameters (control indices mod n),
  solved for control points, then sampled per span with periodic de Boor.
- 2-node runs stay straight; cusp/trace breaks split the shape into runs exactly like before;
  `max_spacing` works per span; solutions are LRU-cached by point coordinates.
- Tension (α) is not used by NURBS (uniform knot vector).

## 4. UI / settings

- `settings.py`: `SETTINGS` gains
  `("curveselector/curveAlgorithm", "CurveAlgorithmCombo", str, "catmull-rom")`;
  `widgetValue` / `setWidgetValue` handle colour buttons, combo boxes (`currentData`/`findData`)
  and spin boxes; load/save/restore updated.
- `curveselector_settings_dialog.py`: `CurveAlgorithmCombo` added at the top of the
  *Interpolation settings* group box with entries Catmull-Rom / Bézier / NURBS (item data
  `catmull-rom` / `bezier` / `nurbs`), new `algorithmChange(str)` signal, tooltips updated;
  snapshot/restore/default/load/save handle the combo; About box credits original author +
  "modified for CurveSelector".
- `curveselector.py`: `CurveSelectorTool.algorithm()` reads the combo when the dialog is alive,
  otherwise `QgsSettings().value("curveselector/curveAlgorithm", "catmull-rom")`;
  `_segments()` passes `algorithm=` to `segments()`;
  `dlg.algorithmChange` connects to `updateCurve()` for live preview.
- All existing actions/shortcuts (`D` digitize freely, `H` add ring, `F` fill ring, `R` reshape,
  `O` split, `N` points along curve, `P` settings, Ctrl cusp, Backspace, Esc, V) are unchanged;
  no extra menu/action was added. Choosing the algorithm in settings changes sampling for every
  method (digitize/add ring/fill ring/reshape/split/points along curve) identically.

## 5. Added files (outside the plugin package)

- `tests/test_curves.py` — 23 offline unittest cases (pure Python + numpy, no QGIS):
  default compatibility, node passing/endpoints, samples/max_spacing, cusp breaks, trace,
  closed rings/areas, duplicate points, Bézier tangent continuity and control points,
  NURBS open/closed interpolation and 3-point closed ring, join/sample_along.
- `CHANGES-vs-catmull.md` (this file)

## 6. Verification

- `python3 -m py_compile make_release.py tests/test_curves.py curveselector/*.py` → OK
- `python3 tests/test_curves.py` → `Ran 23 tests ... OK` (0 failures)
- `python3 make_release.py --no-doc` →
  `/var/home/Miriam/ShareDrive/Hermes/.hermes/work/curveselector/dist/CurveSelector-1.0.0.zip`
  (~956 KB, 123 entries, zip root folder `curveselector/` containing `__init__.py`,
  `metadata.txt`, `curveselector.py`, `spline.py`, settings dialog/ui, `settings.py`,
  `shortcut_utils.py`, `doc.py`, `icons/`, `i18n/CurveSelector_fr.ts`, `help/source/`,
  `LICENSE`, `README.md`).
- No new external dependency: numpy was already used by the original spline.py (QGIS bundles it).

## 7. Notes / limitations

- NURBS open/closed interpolation solves a global system per run: in live preview, appending a
  node can slightly move all sampled vertices of that run (final geometry is exact);
  Catmull-Rom and Bézier are local per segment and cached as before.
- NURBS ignores the tension (α) spin box.
- `metadata.txt` homepage/repository/tracker still point to upstream Seboon/catmull-digitize for
  attribution; update them if a dedicated CurveSelector repository is created.
- Not deployed to the Windows QGIS (local file work only, per task constraints); the original
  `catmull-digitize` directory was only read and copied, never modified.
