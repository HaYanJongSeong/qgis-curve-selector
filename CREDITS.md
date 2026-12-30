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

## 곡선 알고리즘 출처와 참고 (Curve algorithms — sources and references)

CurveSelector가 사용하는 11개 곡선 알고리즘의 원 출처와 구현 성격입니다. 모든 알고리즘은 공개된
수학적 방법(아이디어·수식)이며, CurveSelector의 구현 코드는 해당 출처의 코드를 복사하지 않고
독자적으로 작성했습니다.

| 알고리즘 | 원 출처 / 참고 | 구현 성격 |
|---|---|---|
| Catmull-Rom | Edwin Catmull & Raphael Rom (1974), "A class of local interpolating splines". Centripetal 변형(alpha = 0.5)은 Barry–Goldman (1988), Yuksel et al. (2011) 계열 참고 | 클릭한 점을 지나는 보간 스플라인. 기본값(centripetal) |
| Bézier (3점 호) | Pierre Bézier / Paul de Casteljau의 Bézier 곡선 개념. 시작·통과점·끝 3점을 지나는 2차 Bézier 환산: C = 2·통과점 − (시작+끝)/2 | 클릭한 3점을 지나는 2차 Bézier 호(독자 구현) |
| NURBS (제어점) | Carl de Boor의 de Boor 알고리즘, Cox–de Boor 기저. QGIS "Digitize with NURBS Curve" 동작 참고(QGIS 소스·OGC 문서) | 클릭한 점이 제어점인 차수 3 clamped 균일 NURBS. QGIS(GPL-2.0-or-later)의 동작을 관찰해 맞춘 독자 구현이며 QGIS 코드를 복사하지 않음 |
| Akima | Hiroshi Akima, "A New Method of Interpolation and Smooth Curve Fitting Based on Local Procedures", J. ACM 1970 | 국소 3차 스플라인(점 통과), 독자 구현 |
| 3-point arc (QGIS Digitize with Curve) | QGIS 문서·소스의 3점 원호 동작 참고(시작·통과·끝 3점 외접원 호) | QGIS(GPL-2.0-or-later) 동작 관찰 기반 독자 구현, 복사 코드 없음 |
| Chaikin | George Chaikin, corner-cutting 세분화 (1974) | Chaikin corner-cutting(극한 2차 B-spline, 근사), 독자 구현 |
| TCB (Kochanek–Bartels) | Doris H. U. Kochanek & Richard H. Bartels, "Interpolating splines with local tension, continuity, and bias control", SIGGRAPH 1984 | cardinal 확장(tension만 사용, bias = continuity = 0), 점 통과, 독자 구현 |
| Monotone (PCHIP) | F. N. Fritsch & R. E. Carlson (1980) monotone cubic; Fritsch–Butland (1984) PCHIP | 구간별 단조 보존 3차 Hermite, 독자 구현 |
| Natural cubic spline | 표준 natural cubic spline(양끝 2차 도함수 0 경계), Isaac Schoenberg 계열(1946) | 전 구간 C2 보간 스플라인, 독자 구현 |
| B-spline | uniform cubic B-spline, Cox–de Boor 기저 | 균일 3차 B-spline(근사), 양끝 제어점 반복으로 끝점 고정, 독자 구현 |
| Clothoid | Euler/Cornu 나선(호 길이에 비례한 곡률), Fresnel 적분 — 도로 선형 설계(완화곡선)에서 유래 | 구간별 접선 방향·선형 곡률 보간 후 수치 적분, 독자 구현 |

## 라이선스와 저작권 (License and copyright)

- 위 알고리즘들은 공개된 수학적 방법(아이디어·수식)이며, CurveSelector의 구현 코드는 독자적으로
  작성된 것이지 어느 출처에서도 복사한 코드가 아닙니다.
- CurveSelector 플러그인 코드 전체의 라이선스는 **GNU General Public License v2 or later**
  (GPL-2.0-or-later)입니다. 원본 `LICENSE` 파일(GPL-2.0)은 그대로 유지합니다.
- Fork 원본: **Catmull-Digitize 1.1**, Copyright (C) 2026 **Sébastien Poudroux (Kheper 3D)**,
  GPL-2.0-or-later.
- CurveSelector 수정·추가: Copyright (C) 2026 **Seong (HaYanJongSeong)**.
- NURBS와 3-point arc 구현은 QGIS(GPL-2.0-or-later)의 소스·문서를 동작 정합 목적으로
  관찰·참고했으며, QGIS 코드를 복사한 부분은 없습니다.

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
