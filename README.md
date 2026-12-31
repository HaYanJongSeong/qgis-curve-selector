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

## 곡선 알고리즘 해설

아래 표는 11개 알고리즘의 GIF 미리보기와 한국어 (English) 설명, 출처를 나란히 정리한 것입니다. 전체 출처는 [CREDITS.md](CREDITS.md)를 참고하세요.

<table>
<tr>
<th>미리보기</th>
<th>알고리즘</th>
</tr>
<tr>
<td><img src="curveselector/animations/catmull-rom.gif" width="300"></td>
<td><b>Catmull-Rom</b> — 클릭한 점을 지나는 centripetal Catmull-Rom 스플라인(기본값).<br><i>(Centripetal Catmull-Rom spline passing through the clicked points; default.)</i><br>출처: Catmull &amp; Rom (1974); Barry–Goldman (1988)</td>
</tr>
<tr>
<td><img src="curveselector/animations/bezier.gif" width="300"></td>
<td><b>Bézier</b> — 시작·통과점·끝 3점을 지나는 2차 Bézier 호.<br><i>(Quadratic Bézier arc through 3 clicks: start, through point, end.)</i><br>출처: Pierre Bézier / Paul de Casteljau</td>
</tr>
<tr>
<td><img src="curveselector/animations/nurbs.gif" width="300"></td>
<td><b>NURBS</b> — 클릭한 점을 제어점으로 쓰는 3차 NURBS(clamped 균일 knot).<br><i>(Degree-3 NURBS with clicked points as control points, clamped uniform knots.)</i><br>출처: Carl de Boor (Cox–de Boor 기저); QGIS Digitize with NURBS Curve 참고</td>
</tr>
<tr>
<td><img src="curveselector/animations/akima.gif" width="300"></td>
<td><b>Akima</b> — 국소 기울기들을 가중평균한 접선으로 점을 지나는 3차 스플라인.<br><i>(Local Akima cubic spline passing through the points.)</i><br>출처: Hiroshi Akima (1970)</td>
</tr>
<tr>
<td><img src="curveselector/animations/arc3.gif" width="300"></td>
<td><b>3-point arc</b> — 시작·통과·끝 3점을 지나는 외접원 원호, 일직선이면 선분.<br><i>(Circular arc through 3 clicks: start, through point, end; straight if collinear.)</i><br>출처: QGIS Digitize with Curve 동작 참고</td>
</tr>
<tr>
<td><img src="curveselector/animations/chaikin.gif" width="300"></td>
<td><b>Chaikin</b> — 모서리를 잘라 곡선으로 만드는 corner-cutting 세분화(근사).<br><i>(Chaikin corner-cutting subdivision, approximating; end points fixed.)</i><br>출처: George Chaikin (1974)</td>
</tr>
<tr>
<td><img src="curveselector/animations/tcb.gif" width="300"></td>
<td><b>TCB</b> — tension·bias·continuity로 조절하는 Kochanek-Bartels 스플라인.<br><i>(Kochanek-Bartels spline; tension from the plugin, bias = continuity = 0.)</i><br>출처: Kochanek &amp; Bartels (1984)</td>
</tr>
<tr>
<td><img src="curveselector/animations/pchip.gif" width="300"></td>
<td><b>PCHIP (Monotone)</b> — 극값에서 접선이 0이 되는 단조 보존 3차 스플라인.<br><i>(Fritsch-Carlson monotone cubic interpolation; passes through the points.)</i><br>출처: Fritsch &amp; Carlson (1980); Fritsch–Butland (1984)</td>
</tr>
<tr>
<td><img src="curveselector/animations/natural.gif" width="300"></td>
<td><b>Natural cubic</b> — 양 끝 2차 도함수가 0인 전 구간 C2 곡선.<br><i>(Natural cubic spline, C2 everywhere with zero end second derivatives.)</i><br>출처: Schoenberg (1946)</td>
</tr>
<tr>
<td><img src="curveselector/animations/bspline.gif" width="300"></td>
<td><b>B-spline</b> — 균일 3차 B-spline(근사), 양끝은 제어점 반복으로 고정.<br><i>(Uniform cubic B-spline, approximating; end points clamped by duplicated control points.)</i><br>출처: Cox–de Boor 기저</td>
</tr>
<tr>
<td><img src="curveselector/animations/clothoid.gif" width="300"></td>
<td><b>Clothoid</b> — 곡률이 호 길이에 비례하는 완화곡선(Euler spiral).<br><i>(Euler spiral / clothoid; curvature proportional to arc length.)</i><br>출처: Euler/Cornu 나선, Fresnel 적분</td>
</tr>
</table>

> 참고: NURBS·Chaikin·B-spline은 제어점을 지나지 않는 근사(approximating) 곡선이라, 폴리곤 닫힘 미리보기의 닫힘 구간 시작점이 마지막 클릭 노드와 정확히 붙지 않을 수 있습니다(정상 동작).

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

1. [최신 릴리스](https://github.com/HaYanJongSeong/qgis-curve-selector/releases/latest)에서 최신 `CurveSelector-<버전>.zip`을 받습니다. GitHub가 자동으로 만드는 Source code ZIP은 설치 파일이 아닙니다.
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
python3 tests/test_curves.py        # 오프라인 테스트 50건 (QGIS 불필요)
python3 make_release.py --no-doc    # dist/CurveSelector-<버전>.zip
```

QGIS 4.5.0-Master / Qt 6.8.2(Debian 컨테이너, `QT_QPA_PLATFORM=offscreen`)에서 기하 로직을 시험했고, Windows 성워크의 QGIS 4.5 개발판에서 실사용 검증했습니다. QGIS 3.30~3.x와 macOS는 시험하지 않았습니다.

## 라이선스

Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong).

원본 Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector 수정 부분 — Copyright (C) 2026 Seong (HaYanJongSeong). GNU General Public License v2 이상([LICENSE](LICENSE)). 출처와 변경 요약은 [CREDITS.md](CREDITS.md).

알고리즘은 공개된 수학적 방법(아이디어·수식)이며 구현 코드는 독자 작성(복사 아님)입니다.

---

## English

CurveSelector is a QGIS plugin to digitize lines and polygons mixing **smooth curves and straight lines with a single tool**. Curves pass through every clicked point; hold <kbd>Ctrl</kbd> while clicking to place a cusp node (sharp corner).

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

> Note: NURBS, Chaikin and B-spline are approximating algorithms (they do not pass through the clicked points), so the closing preview segment may not start exactly at the last clicked node; this is expected.

### Curve algorithm guide

Animated GIF previews with Korean (English) descriptions and sources: see [곡선 알고리즘 해설](#곡선-알고리즘-해설) above. The same content is shown in the **?** help dialog. Full sources: [CREDITS.md](CREDITS.md).

The chosen algorithm is stored and used by every tool: `D` digitize freely, `H` add a ring, `F` fill a ring, `R` reshape, `O` split, `N` points along the curve, `P` settings. All shortcuts are unchanged from Catmull-Digitize and can be remapped in the settings.

Fork of Catmull-Digitize 1.1 (Sébastien Poudroux / Kheper 3D). Added in this fork:

- topological editing: new vertices are propagated to every editable spatial layer (`addTopologicalPoints`), like the native digitizing tools; split topology points also cross layers
- topological reshape: the area cut off by a reshape is merged into the polygon containing both reshape endpoints; otherwise the adjacent polygon of the same layer that overlaps/abuts it the most (largest overlap area, then shared boundary length, then own area) receives it, and the gained area is subtracted from that neighbour. Only the reshaped feature itself is excluded from candidates; polygons that merely cover the strip (index/overlay layers) are ignored
- reshape lines that start and end inside a polygon work too (line closed into a ring and unioned)
- results of union/difference/makeValid are reduced to their polygonal part, so a `GEOMETRYCOLLECTION` can never reach a `MultiPolygon` column
- avoid-intersection features are fetched once per operation (cached by bbox) instead of once per candidate feature
- topological points use the clicked nodes, not the sampled spline vertices (large layers stay fast)

Install the latest release ZIP (from [Releases](https://github.com/HaYanJongSeong/qgis-curve-selector/releases/latest)) through **Plugins → Manage and Install Plugins → Install from ZIP**. Requires QGIS 3.30+ and works on QGIS 4 (Qt5/Qt6). No new external dependency (numpy comes with QGIS and was already used by the original engine).

Tests and packaging:

```bash
python3 tests/test_curves.py        # 50 offline tests, no QGIS needed
python3 make_release.py --no-doc    # -> dist/CurveSelector-<version>.zip
```

License: GNU General Public License v2 or later. Fork of Catmull-Digitize 1.1 — Copyright (C) 2026 Sébastien Poudroux (Kheper 3D), GNU GPL v2 or later. CurveSelector modifications Copyright (C) 2026 Seong (HaYanJongSeong). See [CREDITS.md](CREDITS.md).

All algorithms are published mathematical methods (ideas/formulas); the implementation code is original and not copied.