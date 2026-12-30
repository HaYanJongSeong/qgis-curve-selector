# CurveSelector

> **Fork of Catmull-Digitize 1.1** — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong).

원본 Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector 수정 부분 — Copyright (C) 2026 Seong (HaYanJongSeong). 자세한 출처와 변경 요약은 [CREDITS.md](CREDITS.md)를 참고하세요.

QGIS 플러그인입니다. 선과 폴리곤을 그릴 때 곡선과 직선을 한 도구로 섞어 그리고, 툴바 콤보나 설정에서 고른 곡선 알고리즘(11종)으로 그립니다.

[설치 ZIP](https://github.com/HaYanJongSeong/qgis-curve-selector/releases/latest) · [변경 이력](CHANGELOG.md) · [오류 제보](https://github.com/HaYanJongSeong/qgis-curve-selector/issues) · [English](#english)

## 개요

CurveSelector는 QGIS에서 선과 폴리곤을 그릴 때 곡선과 직선을 한 도구로 섞어 그리는 플러그인입니다. 클릭한 점을 그대로 지나가는 곡선을 만들고 툴바 콤보나 설정에서 Catmull-Rom, Bézier, NURBS를 비롯한 11가지 곡선 알고리즘 가운데 고릅니다. 설정을 바꾸면 같은 단축키(D 자유 그리기, H 구멍 추가, F 구멍 채우기, R 리셰이프, O 분할, N 곡선 위 점 배치)를 눌렀을 때 고른 알고리즘으로 바로 그리기가 시작됩니다.

원래 Catmull-Digitize(Sébastien Poudroux / Kheper 3D)를 바탕으로 만든 포크입니다. 위상 편집, 리셰이프 면적 자동 이관, 안쪽에서 시작하는 리셰이프, GeometryCollection 정리, avoid-intersections 성능 개선 같은 수정이 들어 있습니다. QGIS 3.30 이상과 QGIS 4에서 동작하며, 새로 설치해야 할 외부 라이브러리는 없습니다.

## 곡선 알고리즘

설정 대화상자(단축키 `P`)의 **Interpolation** 그룹에서 고릅니다. 고른 값은 저장되고, 다음에 도구를 켤 때 그대로 쓰입니다.

툴바 오른쪽의 **?** 버튼(또는 설정 대화상자 알고리즘 옆의 **?**)을 누르면 **곡선 알고리즘 안내** 창이 열립니다. 11개 알고리즘마다 곡선이 그려지는 모습을 담은 GIF 애니메이션, 한국어 (English) 설명, 원 출처가 보입니다.

| 알고리즘 | 특징 |
|---|---|
| Catmull-Rom | 클릭한 점을 지나는 centripetal Catmull-Rom 스플라인(기본값, 원래 엔진) |
| Bézier | 클릭만: 연속 3점(시작·통과점·끝)을 지나는 2차 Bézier 호. QGIS Digitize with Curve 3점 방식과 같은 클릭 리듬(첫 호 3클릭, 다음 호부터 2클릭) |
| NURBS | QGIS 방식: 클릭한 점이 제어점, 차수 3, clamped 균일 knot, de Boor 샘플링. 곡선은 제어점을 지나지 않고 점 쪽으로 휘어짐(닫힌 링은 첫 제어점을 뒤에 추가) |
| Akima | Akima 국소 3차 스플라인: 양옆 기울기 2개씩(5기울기)을 가중평균한 접선으로 점을 지나며 국소적으로 흔들림을 억제 |
| 3-point arc | QGIS Digitize with Curve식 3점(시작·통과·끝) 외접원 원호. 일직선이면 선분. 첫 3클릭=호, 이후 2클릭=호 |
| Chaikin | Chaikin corner-cutting 세분화(극한 2차 B-spline, 근사). 클릭한 끝점은 고정 |
| TCB | Kochanek-Bartels(cardinal 확장): tension은 플러그인 tension 값, bias·continuity는 0. 점 통과 |
| Monotone | Fritsch-Carlson monotone cubic(PCHIP): 극값에서 접선 0, 구간별 단조 보존. 점 통과 |
| Natural cubic | natural cubic spline: 전 구간 C2, 양끝 2차도함수 0. 점 통과 |
| B-spline | 균일 3차 B-spline(근사): 양끝은 제어점 반복으로 끝점 고정 |
| Clothoid | 완화곡선(Euler spiral): 곡률이 호 길이에 비례. 구간별 접선 방향과 선형 곡률 보간을 수치 적분 |

### 알고리즘 출처 (Algorithm sources)

- **Catmull-Rom** — Catmull & Rom (1974); centripetal(alpha=0.5) 변형은 Barry–Goldman (1988)·Yuksel et al. (2011) 계열 참고
- **Bézier (3점 호)** — Pierre Bézier / Paul de Casteljau의 Bézier 곡선 개념; 3점(시작·통과·끝)을 지나는 2차 Bézier 환산(C = 2·통과점 − (시작+끝)/2)
- **NURBS (제어점)** — de Boor 알고리즘(Carl de Boor), Cox–de Boor 기저; QGIS "Digitize with NURBS Curve" 동작 참고(QGIS 소스·OGC 문서). QGIS는 GPL-2.0-or-later, 동작 관찰 기반 독자 구현
- **Akima** — Hiroshi Akima, "A New Method of Interpolation and Smooth Curve Fitting Based on Local Procedures", J. ACM 1970
- **3-point arc** — QGIS "Digitize with Curve" 문서·소스 동작 참고(3점 외접원 호; QGIS는 GPL-2.0-or-later, 동작 관찰 기반 독자 구현)
- **Chaikin** — George Chaikin, corner-cutting (1974)
- **TCB (Kochanek–Bartels)** — Doris H. U. Kochanek & Richard H. Bartels, "Interpolating splines with local tension, continuity, and bias control", SIGGRAPH 1984
- **Monotone (PCHIP)** — F. N. Fritsch & R. E. Carlson (1980) monotone cubic; Fritsch–Butland (1984) PCHIP
- **Natural cubic spline** — 표준 natural cubic spline(양끝 2차 도함수 0 경계), Isaac Schoenberg 계열(1946)
- **B-spline** — uniform cubic B-spline, Cox–de Boor 기저
- **Clothoid** — Euler/Cornu 나선(호 길이에 비례한 곡률), Fresnel 적분 — 도로 선형 설계(완화곡선)에서 유래

알고리즘은 공개된 수학적 방법(아이디어·수식)이며 구현 코드는 독자 작성(복사 아님)입니다. 플러그인 코드 전체는 GNU GPL v2 or later. Fork 원본 Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GPL-2.0-or-later; CurveSelector 수정 — Copyright (C) 2026 Seong (HaYanJongSeong). 참고한 QGIS 소스·문서(GPL-2.0-or-later)는 동작 정합 목적으로 관찰했고 복사 코드는 없습니다. 상세 내용은 [CREDITS.md](CREDITS.md).

## 곡선 알고리즘 GIF 미리보기 (Curve algorithm previews)

11개 알고리즘이 곡선을 그리는 모습을 GIF 애니메이션으로 보여 줍니다. 플러그인 안내 창(**?**)에서도 같은 미리보기를 볼 수 있으며, 출처는 [CREDITS.md](CREDITS.md)를 참고하세요.

![Catmull-Rom (catmull-rom)](curveselector/animations/catmull-rom.gif)

**Catmull-Rom** — 클릭한 점을 지나는 centripetal Catmull-Rom 스플라인(기본값). (Centripetal Catmull-Rom spline passing through the clicked points; default.)

![Bézier (bezier)](curveselector/animations/bezier.gif)

**Bézier** — 시작·통과점·끝 3점을 지나는 2차 Bézier 호. (Quadratic Bézier arc through 3 clicks: start, through point, end.)

![NURBS (nurbs)](curveselector/animations/nurbs.gif)

**NURBS** — 클릭한 점을 제어점으로 쓰는 3차 NURBS(clamped 균일 knot). (Degree-3 NURBS with clicked points as control points, clamped uniform knots.)

![Akima (akima)](curveselector/animations/akima.gif)

**Akima** — 국소 기울기들을 가중평균한 접선으로 점을 지나는 3차 스플라인. (Local Akima cubic spline passing through the points.)

![3-point arc (arc3)](curveselector/animations/arc3.gif)

**3-point arc** — 시작·통과·끝 3점을 지나는 외접원 원호, 일직선이면 선분. (Circular arc through 3 clicks: start, through point, end; straight if collinear.)

![Chaikin (chaikin)](curveselector/animations/chaikin.gif)

**Chaikin** — 모서리를 잘라 곡선으로 만드는 corner-cutting 세분화(근사). (Chaikin corner-cutting subdivision, approximating; end points fixed.)

![TCB (tcb)](curveselector/animations/tcb.gif)

**TCB** — tension·bias·continuity로 조절하는 Kochanek-Bartels 스플라인. (Kochanek-Bartels spline; tension from the plugin, bias = continuity = 0.)

![PCHIP (pchip)](curveselector/animations/pchip.gif)

**PCHIP (Monotone)** — 극값에서 접선이 0이 되는 단조 보존 3차 스플라인. (Fritsch-Carlson monotone cubic interpolation; passes through the points.)

![Natural cubic (natural)](curveselector/animations/natural.gif)

**Natural cubic** — 양 끝 2차 도함수가 0인 전 구간 C2 곡선. (Natural cubic spline, C2 everywhere with zero end second derivatives.)

![B-spline (bspline)](curveselector/animations/bspline.gif)

**B-spline** — 균일 3차 B-spline(근사), 양끝은 제어점 반복으로 고정. (Uniform cubic B-spline, approximating; end points clamped by duplicated control points.)

![Clothoid (clothoid)](curveselector/animations/clothoid.gif)

**Clothoid** — 곡률이 호 길이에 비례하는 완화곡선(Euler spiral). (Euler spiral / clothoid; curvature proportional to arc length.)

## 기능

- 곡선과 직선을 한 도형 안에서 섞어 그리고, 그리는 동안 미리보기 표시
- <kbd>Ctrl</kbd>을 누르고 찍으면 뾰족한 모서리(cusp) 노드
- 스냅·트레이싱 지원, avoid intersections 설정 반영
- 위상 편집: 편집 중인 레이어와 다른 편집 가능 레이어에 꼭짓점 전파
- 위상 리셰이프: 리셰이프로 깎인 면은 리셰이프 선 양 끝을 모두 포함하는 폴리곤에 자동으로 넘어감(그런 폴리곤이 없으면 겹침 면적 → 공유 경계 길이 → 피처 면적 순)
- 선의 양 끝이 폴리곤 안에 있어도 리셰이프 가능(선을 링으로 닫아 합집합)
- 폴리곤 레이어 결과에서 선 조각(GeometryCollection)을 걷어내고 저장 가능한 MultiPolygon으로 정리
- 구멍 추가, 구멍 채우기, 리셰이프, 분할 — 모두 같은 곡선 사용
- 곡선 위에 일정 간격으로 점 배치(포인트 레이어)
- 꼭짓점 최대 간격(밀도)과 장력(tension) 조절
- 단축키·선 스타일·색 지정
- 곡선 알고리즘 안내 창: 알고리즘별 GIF 애니메이션 미리보기 + 한국어 (English) 설명 + 출처
- 한국어 (English) 병기 인터페이스와 도움말

## 설치

1. Releases에서 `CurveSelector-1.1.zip`을 받습니다. GitHub가 자동으로 만드는 Source code ZIP은 설치 파일이 아닙니다.
2. QGIS의 **플러그인 → 플러그인 관리 및 설치 → ZIP 파일에서 설치**에서 고릅니다.
3. QGIS를 다시 시작합니다.

## 단축키

| 키 | 동작 |
|---|---|
| D | 자유 그리기 |
| H | 구멍(ring) 추가 |
| F | 구멍 채우기(fill ring) |
| R | 리셰이프 |
| O | 피처 분할 |
| N | 곡선 위 점 배치 |
| P | 설정 |

단축키는 설정에서 바꿀 수 있습니다.

## 개발

```bash
python3 tests/test_curves.py        # 오프라인 테스트 37건 (QGIS 불필요)
python3 make_release.py --no-doc    # dist/CurveSelector-1.1.zip
```

QGIS 4.5.0-Master / Qt 6.8.2(Debian 컨테이너, `QT_QPA_PLATFORM=offscreen`)에서 기하 로직을 시험했고, Windows 성워크의 QGIS 4.5 개발판에서 실사용 검증했습니다. QGIS 3.30~3.x와 macOS는 시험하지 않았습니다.

## 라이선스

Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong).

원본 Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector 수정 부분 — Copyright (C) 2026 Seong (HaYanJongSeong). GNU General Public License v2 이상([LICENSE](LICENSE)). 출처와 변경 요약은 [CREDITS.md](CREDITS.md).

---

## English

CurveSelector is a QGIS plugin to digitize lines and polygons mixing **smooth curves and straight lines with a single tool**. Curves pass through every clicked point; hold <kbd>Ctrl</kbd> while clicking to place a cusp node (sharp corner).

Click the **?** button at the end of the toolbar (or next to the algorithm in the settings dialog) to open the **Curve algorithm help**: for each of the 11 algorithms it shows an animated GIF of the curve being drawn, a Korean (English) description and the original source.

Pick the curve algorithm in the settings dialog (shortcut `P`):

- **Catmull-Rom**: centripetal Catmull-Rom spline (original engine, default)
- **Bézier**: click-only 3-point arc style: 3 consecutive clicks are start / a point the curve passes through / end (quadratic Bézier through them); after the first arc each new arc reuses the end point and needs 2 more clicks — same click rhythm as QGIS "Digitize with Curve", drawn as Bézier. An incomplete tail is joined straight.
- **NURBS**: QGIS-style control-point NURBS — clicked points are control points (degree 3, clamped uniform knots, de Boor sampling; a closed ring appends the first control point). The curve is attracted to but does not pass through the points
- **Akima**: local Akima cubic spline; tangents are weighted averages of neighbouring 5 slopes, passes through the points
- **3-point arc**: QGIS "Digitize with Curve" style circular arc through 3 consecutive clicks (start / through / end), straight if collinear; first 3 clicks = arc, then 2 clicks per arc
- **Chaikin**: Chaikin corner-cutting subdivision (quadratic B-spline limit, approximating), end points fixed
- **TCB**: Kochanek-Bartels (cardinal extension); uses the plugin tension value, bias = continuity = 0, passes through the points
- **Monotone**: Fritsch-Carlson monotone cubic (PCHIP, zero tangent at extrema), passes through the points
- **Natural cubic**: natural cubic spline (C2 everywhere, zero second derivative at both ends), passes through the points
- **B-spline**: uniform cubic B-spline (approximating), end points clamped by duplicated control points
- **Clothoid**: Euler spiral (curvature proportional to arc length), per-interval tangent directions with linear curvature interpolation, numerically integrated

### Algorithm sources

- **Catmull-Rom** — Catmull & Rom (1974); centripetal (alpha=0.5) variant after Barry–Goldman (1988) / Yuksel et al. (2011)
- **Bézier (3-point arc)** — Bézier / de Casteljau curve concept; quadratic Bézier through 3 clicks (C = 2·through − (start+end)/2)
- **NURBS (control points)** — de Boor algorithm (Carl de Boor), Cox–de Boor basis; QGIS "Digitize with NURBS Curve" behavior reference (QGIS sources/docs, GPL-2.0-or-later); behavior observed, independent implementation
- **Akima** — Hiroshi Akima, "A New Method of Interpolation and Smooth Curve Fitting Based on Local Procedures", J. ACM 1970
- **3-point arc** — QGIS "Digitize with Curve" docs/source behavior reference (circumcircle arc through 3 points; QGIS GPL-2.0-or-later, behavior observed, independent implementation)
- **Chaikin** — George Chaikin, corner-cutting (1974)
- **TCB (Kochanek–Bartels)** — Kochanek & Bartels, "Interpolating splines with local tension, continuity, and bias control", SIGGRAPH 1984
- **Monotone (PCHIP)** — Fritsch & Carlson (1980) monotone cubic; Fritsch–Butland (1984) PCHIP
- **Natural cubic spline** — standard natural cubic spline (zero second derivative at both ends), Schoenberg (1946) family
- **B-spline** — uniform cubic B-spline, Cox–de Boor basis
- **Clothoid** — Euler/Cornu spiral (curvature proportional to arc length), Fresnel integral — from road alignment transition curves

All algorithms are published mathematical methods (ideas/formulas); CurveSelector's implementation code is original and not copied. The plugin code as a whole is GNU GPL v2 or later. Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GPL-2.0-or-later; CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong). Referenced QGIS sources/docs (GPL-2.0-or-later) were observed for behavior compatibility only; no code was copied. See [CREDITS.md](CREDITS.md) for details.

### Curve algorithm previews

Animated previews of the 11 curve algorithms (the same GIFs shown in the **?** help dialog). Sources: [CREDITS.md](CREDITS.md).

![Catmull-Rom (catmull-rom)](curveselector/animations/catmull-rom.gif)

**Catmull-Rom** — centripetal Catmull-Rom spline through the clicked points (default).

![Bézier (bezier)](curveselector/animations/bezier.gif)

**Bézier** — quadratic Bézier arc through 3 clicks: start, through point, end.

![NURBS (nurbs)](curveselector/animations/nurbs.gif)

**NURBS** — clicked points are degree-3 control points with clamped uniform knots.

![Akima (akima)](curveselector/animations/akima.gif)

**Akima** — local cubic spline with weighted-average tangent slopes, through the points.

![3-point arc (arc3)](curveselector/animations/arc3.gif)

**3-point arc** — circular arc through 3 clicks: start, through point, end.

![Chaikin (chaikin)](curveselector/animations/chaikin.gif)

**Chaikin** — corner-cutting subdivision (approximating), end points fixed.

![TCB (tcb)](curveselector/animations/tcb.gif)

**TCB** — Kochanek-Bartels spline; tension from the plugin, bias = continuity = 0.

![PCHIP (pchip)](curveselector/animations/pchip.gif)

**PCHIP (Monotone)** — Fritsch-Carlson monotone cubic interpolation, through the points.

![Natural cubic (natural)](curveselector/animations/natural.gif)

**Natural cubic** — natural cubic spline, C2 with zero second derivatives at both ends.

![B-spline (bspline)](curveselector/animations/bspline.gif)

**B-spline** — uniform cubic B-spline (approximating), end points clamped.

![Clothoid (clothoid)](curveselector/animations/clothoid.gif)

**Clothoid** — Euler spiral, curvature proportional to arc length.

The chosen algorithm is stored and used by every tool: `D` digitize freely, `H` add a ring, `F` fill a ring, `R` reshape, `O` split, `N` points along the curve, `P` settings. All shortcuts are unchanged from Catmull-Digitize and can be remapped in the settings.

Fork of Catmull-Digitize 1.1 (Sébastien Poudroux / Kheper 3D). Added in this fork:

- topological editing: new vertices are propagated to every editable spatial layer (`addTopologicalPoints`), like the native digitizing tools; split topology points also cross layers
- topological reshape: the area cut off by a reshape is merged into the polygon containing both reshape endpoints; otherwise the adjacent polygon of the same layer that overlaps/abuts it the most (largest overlap area, then shared boundary length, then own area) receives it, and the gained area is subtracted from that neighbour. Only the reshaped feature itself is excluded from candidates; polygons that merely cover the strip (index/overlay layers) are ignored
- reshape lines that start and end inside a polygon work too (line closed into a ring and unioned)
- results of union/difference/makeValid are reduced to their polygonal part, so a `GEOMETRYCOLLECTION` can never reach a `MultiPolygon` column
- avoid-intersection features are fetched once per operation (cached by bbox) instead of once per candidate feature
- topological points use the clicked nodes, not the sampled spline vertices (large layers stay fast)

Install the release ZIP through **Plugins → Manage and Install Plugins → Install from ZIP**. Requires QGIS 3.30+ and works on QGIS 4 (Qt5/Qt6). No new external dependency (numpy comes with QGIS and was already used by the original engine).

Tests and packaging:

```bash
python3 tests/test_curves.py        # 37 offline tests, no QGIS needed
python3 make_release.py --no-doc    # -> dist/CurveSelector-1.1.zip
```

License: GNU General Public License v2 or later. Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong). See [CREDITS.md](CREDITS.md).
