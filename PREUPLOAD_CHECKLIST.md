# QGIS repository pre-upload checklist — CurveSelector

## 1.1.2 release (2026-12-30)

- Security: Bandit B110 try/except/pass findings replaced by logging (`log(...)` in `curveselector.py`, `logging` debug in the settings dialog); `uvx --quiet bandit -r curveselector` → 0 issues.
- Cleanup (ponytail review): removed dead legacy NURBS interpolation helpers and unused compatibility aliases/constants (~200 lines); no behavior change, all tests pass.
- Archify code-analysis: `.archify/code-analysis/analysis/repo.analysis.html` — 14 findings (3 warnings: `curveselector/curveselector.py` 1707 lines, `_transferReshapedArea` complexity 41, `make_release.py main` complexity 25).
- Metadata: `metadata.txt` version 1.1.2 (`qgisMaximumVersion=4.99`, no `supportsQt6`).
- Tests: `python3 tests/test_curves.py` → all 37 tests OK.
- Build: `rm -f dist/*.zip && python3 make_release.py --no-doc` → `dist/CurveSelector-1.1.2.zip`, metadata version 1.1.2.
- Push/tag/GitHub release/upload are done by the orchestrator.

## 1.1.1 release (2026-12-30)

- Metadata only: removed deprecated `supportsQt6` flag (`qgisMaximumVersion=4.99` already set); `metadata.txt` version 1.1.1. No code changes.
- Tests: `python3 tests/test_curves.py` → all 37 tests OK.
- Build: `rm -f dist/*.zip && python3 make_release.py --no-doc` → `dist/CurveSelector-1.1.1.zip`, metadata version 1.1.1, no `supportsQt6` in zipped metadata.
- Purpose: repository resubmission to clear the deprecated-metadata warning.

## 1.1 release (2026-12-30)

- Tests: `python3 tests/test_curves.py` → 37 tests OK (0 failures, no QGIS needed).
- Build: `rm -f dist/*.zip && python3 make_release.py --no-doc` → `dist/CurveSelector-1.1.zip` (1,308,892 bytes, 1.3 MB, 137 entries), single `curveselector/` top-level folder, metadata version 1.1, includes `curveselector/animations/` with all 11 algorithm GIFs.
- Metadata: `metadata.txt` version 1.1; description/about/changelog updated in Korean (English) with 11 algorithms, help dialog GIF previews, reshape avoid-intersections optimization (per-gained-area + overlap-only, 31 s → sub-second) and topological transfer rule (cut-off area merged into the polygon containing both reshape endpoints).
- Docs: `CHANGELOG.md` top section `## 1.1 — 2026-12-30` above the unchanged 1.0.0 entry; `README.md` has no draft placeholder and release/ZIP references point to 1.1; algorithm sources are in `CREDITS.md`.
- Source in the public GitHub repo matches the ZIP (same tree; no compiled files, no dist/). Push/tag/GitHub release are done by the orchestrator.
- Tag `v1.1` and the ZIP asset are published on GitHub before uploading to plugins.qgis.org.
- Upload to plugins.qgis.org as an update of CurveSelector; keep every security check enabled, then verify receipt, security scan, Qt6 check and administrator approval separately. Submission is not approval.
- Do not restart the user's QGIS or touch their open project during publication.

## 1.0.0 release (2026-12-30)

- Build: `python3 make_release.py --no-doc` → `dist/CurveSelector-1.0.0.zip`, single `curveselector/` top-level folder, metadata version 1.0.0.
- Metadata: homepage / repository / tracker point at https://github.com/HaYanJongSeong/qgis-curve-selector (tracker `/issues`); license GPL-2.0-or-later; icon `icons/plugin_icon.svg`; author credits Sébastien Poudroux (Kheper 3D) and the CurveSelector fork by Seong.
- Description: English first, then Korean (Korean text passed the humanize-korean light path: shim route_hint=light, change rate 1.1%, structural gate run — P1 WARN only on ending-comma density of a short text, no meaning change).
- Tests: `python3 tests/test_curves.py` → 23 tests OK (no QGIS needed). Geometry logic also checked in QGIS 4.5.0-Master (Debian container, offscreen) and in the live Windows QGIS 4.5 dev build (Seong-work).
- Source in the public GitHub repo matches the ZIP (same tree; no compiled files, no dist/).
- Tag `v1.0.0` and the ZIP asset are published on GitHub before uploading to plugins.qgis.org.
- Upload to plugins.qgis.org as a **new plugin** (CurveSelector): check the security statements, keep every security check enabled, then verify receipt, security scan, Qt6 check and administrator approval separately. Submission is not approval.
- Do not restart the user's QGIS or touch their open project during publication.
