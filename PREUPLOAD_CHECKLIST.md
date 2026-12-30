# QGIS repository pre-upload checklist — CurveSelector

## 1.0.0 release (2026-12-30)

- Build: `python3 make_release.py --no-doc` → `dist/CurveSelector-1.0.0.zip`, single `curveselector/` top-level folder, metadata version 1.0.0.
- Metadata: homepage / repository / tracker point at https://github.com/HaYanJongSeong/qgis-curve-selector (tracker `/issues`); license GPL-2.0-or-later; icon `icons/plugin_icon.svg`; author credits Sébastien Poudroux (Kheper 3D) and the CurveSelector fork by Seong.
- Description: English first, then Korean (Korean text passed the humanize-korean light path: shim route_hint=light, change rate 1.1%, structural gate run — P1 WARN only on ending-comma density of a short text, no meaning change).
- Tests: `python3 tests/test_curves.py` → 23 tests OK (no QGIS needed). Geometry logic also checked in QGIS 4.5.0-Master (Debian container, offscreen) and in the live Windows QGIS 4.5 dev build (Seong-work).
- Source in the public GitHub repo matches the ZIP (same tree; no compiled files, no dist/).
- Tag `v1.0.0` and the ZIP asset are published on GitHub before uploading to plugins.qgis.org.
- Upload to plugins.qgis.org as a **new plugin** (CurveSelector): check the security statements, keep every security check enabled, then verify receipt, security scan, Qt6 check and administrator approval separately. Submission is not approval.
- Do not restart the user's QGIS or touch their open project during publication.
