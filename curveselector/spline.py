# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Curve engine: Catmull-Rom, cubic Bezier and NURBS (interpolating B-spline).
#
# Copyright (C) 2026 Sébastien Poudroux / Kheper 3D (original Catmull-Digitize)
# Contact: sebastien.poudroux@kheper3d.com
# Modified for CurveSelector (curve algorithm selection).
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
"""
Curve engine of CurveSelector.

The digitized shape is described by a list of `Node` (the clicked points, in map
coordinates). Each node is either *smooth* (the curve goes through it with a
continuous tangent) or a *cusp* (the curve breaks there). A node may also carry
a *trace*: the path found by the QGIS tracer from the previous node to it.

Between two breaks (cusp nodes, traced segments, ends of the line) the nodes are
joined by the selected curve algorithm:

- ``catmull-rom`` (default): centripetal Catmull-Rom spline (original engine).
- ``bezier``: click-only 3-point arcs drawn as quadratic Bezier curves.
- ``nurbs``: QGIS-style NURBS (clicked points are control points, de Boor).
- ``akima``: Akima local cubic spline (weighted 5-slope tangents).
- ``arc3``: 3-point circular arc (start/through/end, straight if collinear).
- ``chaikin``: Chaikin corner-cutting subdivision (quadratic B-spline limit).
- ``tcb``: Kochanek-Bartels spline (tension, bias = continuity = 0).
- ``pchip``: Fritsch-Carlson monotone cubic interpolation.
- ``natural``: natural cubic spline (C2, zero end second derivatives).
- ``bspline``: uniform cubic B-spline (duplicated end points clamp the ends).
- ``clothoid``: Euler spiral segment (linear curvature, numerical integration).

The whole geometry is recomputed from the node list, which keeps undo, live
parameter changes and smooth closing simple and reliable.
"""

import math
from functools import lru_cache

import numpy as np

# Curve algorithm identifiers (also used in QgsSettings and the UI combo box)
ALGORITHM_CATMULL_ROM = "catmull-rom"
ALGORITHM_BEZIER = "bezier"
ALGORITHM_NURBS = "nurbs"
ALGORITHM_AKIMA = "akima"
ALGORITHM_ARC3 = "arc3"
ALGORITHM_CHAIKIN = "chaikin"
ALGORITHM_TCB = "tcb"
ALGORITHM_PCHIP = "pchip"
ALGORITHM_NATURAL = "natural"
ALGORITHM_BSPLINE = "bspline"
ALGORITHM_CLOTHOID = "clothoid"
ALGORITHMS = (
    ALGORITHM_CATMULL_ROM,
    ALGORITHM_BEZIER,
    ALGORITHM_NURBS,
    ALGORITHM_AKIMA,
    ALGORITHM_ARC3,
    ALGORITHM_CHAIKIN,
    ALGORITHM_TCB,
    ALGORITHM_PCHIP,
    ALGORITHM_NATURAL,
    ALGORITHM_BSPLINE,
    ALGORITHM_CLOTHOID,
)
DEFAULT_ALGORITHM = ALGORITHM_CATMULL_ROM


# Accepted aliases (already normalized: lowercase, underscores replaced by hyphens)
_ALGORITHM_ALIASES = {
    "catmullrom": ALGORITHM_CATMULL_ROM,
    "catmull": ALGORITHM_CATMULL_ROM,
    "catmull-rom-spline": ALGORITHM_CATMULL_ROM,
    "bézier": ALGORITHM_BEZIER,
    "cubic-bezier": ALGORITHM_BEZIER,
    "nurbs-curve": ALGORITHM_NURBS,
    "akima-spline": ALGORITHM_AKIMA,
    "arc-3": ALGORITHM_ARC3,
    "3-point-arc": ALGORITHM_ARC3,
    "3-point-circle": ALGORITHM_ARC3,
    "3point-arc": ALGORITHM_ARC3,
    "chaikin-corner-cutting": ALGORITHM_CHAIKIN,
    "kochanek-bartels": ALGORITHM_TCB,
    "cardinal": ALGORITHM_TCB,
    "monotone": ALGORITHM_PCHIP,
    "monotone-cubic": ALGORITHM_PCHIP,
    "fritsch-carlson": ALGORITHM_PCHIP,
    "natural-cubic": ALGORITHM_NATURAL,
    "natural-cubic-spline": ALGORITHM_NATURAL,
    "b-spline": ALGORITHM_BSPLINE,
    "uniform-bspline": ALGORITHM_BSPLINE,
    "uniform-b-spline": ALGORITHM_BSPLINE,
    "euler-spiral": ALGORITHM_CLOTHOID,
    "euler": ALGORITHM_CLOTHOID,
}


def normalize_algorithm(algorithm):
    """Return one of ALGORITHMS (tolerant to aliases and None)."""
    value = str(algorithm or DEFAULT_ALGORITHM).strip().lower().replace("_", "-")
    if value in ALGORITHMS:
        return value
    try:
        return _ALGORITHM_ALIASES[value]
    except KeyError:
        raise ValueError(f"Unknown curve algorithm: {algorithm!r}") from None


def _resolve_algorithm(algorithm):
    """Algorithm argument resolution used by the public sampling entry points."""
    try:
        return normalize_algorithm(algorithm)
    except (TypeError, ValueError):
        return DEFAULT_ALGORITHM


class Node:
    __slots__ = ("cusp", "hl", "hr", "trace", "x", "y")

    def __init__(self, x, y, cusp=False, trace=None, hr=None, hl=None):
        self.x = float(x)
        self.y = float(y)
        self.cusp = bool(cusp)
        # list of (x, y) from the previous node to this one (both included), or None
        self.trace = trace
        # Bezier (QGIS poly-Bezier) handle offsets from the anchor: right handle (towards the
        # next node) and left handle (towards the previous one). None = retracted (straight).
        self.hr = tuple(hr) if hr is not None else None
        self.hl = tuple(hl) if hl is not None else None

    def clone(self):
        return Node(self.x, self.y, cusp=self.cusp, trace=self.trace, hr=self.hr, hl=self.hl)

    def xy(self):
        return (self.x, self.y)

    def __repr__(self):
        return "Node({:.3f}, {:.3f}{}{})".format(self.x, self.y, ", cusp" if self.cusp else "",
                                               ", trace" if self.trace else "")


def _linear(p1, p2, samples):
    t = np.linspace(0.0, 1.0, samples).reshape(samples, 1)
    return (1 - t) * p1 + t * p2


def catmullRomSpline(P0, P1, P2, P3, a, nodes):
    """
    Centripetal Catmull-Rom segment between P1 and P2.

    P0..P3 are (x, y) pairs, `a` the knot parametrization (0 uniform, 0.5 centripetal,
    1 chordal) and `nodes` the number of samples returned (both ends included).
    When two control points coincide the spline is undefined (division by zero): a
    straight segment P1-P2 is returned instead of NaN values.
    """
    P0, P1, P2, P3 = (np.asarray(p, dtype=float) for p in (P0, P1, P2, P3))
    nodes = max(2, int(nodes))

    def tj(ti, Pi, Pj):
        return float(np.hypot(*(Pj - Pi))) ** a + ti

    with np.errstate(divide="ignore", invalid="ignore"):
        t0 = 0.0
        t1 = tj(t0, P0, P1)
        t2 = tj(t1, P1, P2)
        t3 = tj(t2, P2, P3)
        t = np.linspace(t1, t2, nodes).reshape(nodes, 1)

        A1 = (t1 - t) / (t1 - t0) * P0 + (t - t0) / (t1 - t0) * P1
        A2 = (t2 - t) / (t2 - t1) * P1 + (t - t1) / (t2 - t1) * P2
        A3 = (t3 - t) / (t3 - t2) * P2 + (t - t2) / (t3 - t2) * P3
        B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
        B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
        C = (t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2

    if not np.all(np.isfinite(C)):
        return _linear(P1, P2, nodes)
    # force exact end points (avoid tiny gaps between segments)
    C[0] = P1
    C[-1] = P2
    return C


def cubicBezier(P0, C1, C2, P3, samples):
    """Cubic Bezier curve with control points P0, C1, C2, P3 sampled at `samples` points."""
    P0, C1, C2, P3 = (np.asarray(p, dtype=float) for p in (P0, C1, C2, P3))
    samples = max(2, int(samples))
    t = np.linspace(0.0, 1.0, samples).reshape(samples, 1)
    C = ((1 - t) ** 3) * P0 + 3 * ((1 - t) ** 2) * t * C1 + 3 * (1 - t) * (t ** 2) * C2 + (t ** 3) * P3
    C[0] = P0
    C[-1] = P3
    return C


def bezierSegment(P0, P1, P2, P3, a, nodes):
    """
    Cubic Bezier segment from P1 to P2 with symmetric handles computed from the neighbouring
    anchors P0 and P3 (the QGIS poly-Bezier idea: the curve passes through every anchor and
    carries one symmetric handle pair per anchor).

    Unlike Catmull-Rom this uses the uniform anchor spacing: the tangent at P1 is
    (P2 - P0) * a and the tangent at P2 is (P3 - P1) * a, so handle right/left = tangent / 3.
    `a` is the tension parameter (0.5 by default).
    """
    P0, P1, P2, P3 = (np.asarray(p, dtype=float) for p in (P0, P1, P2, P3))
    nodes = max(2, int(nodes))
    scale = float(a) if a is not None and np.isfinite(a) and a > 0 else 0.5
    C1 = P1 + (P2 - P0) * (scale / 3.0)
    C2 = P2 - (P3 - P1) * (scale / 3.0)
    if not (np.all(np.isfinite(C1)) and np.all(np.isfinite(C2))):
        return _linear(P1, P2, nodes)
    return cubicBezier(P1, C1, C2, P2, nodes)


# ---------------------------------------------------------------------------
# NURBS evaluation helpers (weights = 1, uniform/clamped knot vectors)
# ---------------------------------------------------------------------------

def _solve_control_points(matrix, points):
    """Solve A * C = P, falling back on least squares if the matrix is singular."""
    try:
        return np.linalg.solve(matrix, points)
    except np.linalg.LinAlgError:
        return np.linalg.lstsq(matrix, points, rcond=None)[0]


def _de_boor(k, u, ctrl, degree, knots):
    """de Boor evaluation of a clamped B-spline (weights 1) on knot span k."""
    d = [np.asarray(ctrl[k - degree + j], dtype=float) for j in range(degree + 1)]
    for r in range(1, degree + 1):
        for j in range(degree, r - 1, -1):
            i = k - degree + j
            denom = knots[i + degree + 1 - r] - knots[i]
            alpha = 0.0 if denom == 0 else (u - knots[i]) / denom
            d[j] = (1.0 - alpha) * d[j - 1] + alpha * d[j]
    return d[degree]


MAX_VERTICES_PER_SEGMENT = 10000


def _resample(polyline, count):
    """`count` points regularly spaced along a polyline (both ends kept)."""
    lengths = np.hypot(*(polyline[1:] - polyline[:-1]).T)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    total = cumulative[-1]
    if total <= 0 or count <= 2:
        return np.array([polyline[0], polyline[-1]])
    targets = np.linspace(0.0, total, count)
    x = np.interp(targets, cumulative, polyline[:, 0])
    y = np.interp(targets, cumulative, polyline[:, 1])
    result = np.column_stack([x, y])
    result[0] = polyline[0]
    result[-1] = polyline[-1]
    return result


def _phantom(P, first):
    """
    Extra control point before the first (or after the last) node of a run.

    Same rule as the original plugin: it is placed 1% of the extent of the
    nearby nodes away from the end node, opposite to its neighbour.
    """
    # as in the original plugin: the first 3 nodes for the start (so that the first segment does not
    # change any more once the third node is clicked), the last 4 for the end
    window = P[:3] if first else P[-4:]
    dom = window[:, 0].max() - window[:, 0].min()
    rng = window[:, 1].max() - window[:, 1].min()
    pct = 0.01
    if first:
        a, b = P[0], P[1]
    else:
        a, b = P[-1], P[-2]
    return np.array([a[0] + np.sign(a[0] - b[0]) * dom * pct,
                     a[1] + np.sign(a[1] - b[1]) * rng * pct])


def _curve_segment(P0, P1, P2, P3, tension, samples, max_spacing):
    """
    One curved segment. With `max_spacing` (> 0), the vertices are regularly spaced along the
    curve, at most `max_spacing` apart, instead of `samples` vertices per segment.
    A segment only depends on its 4 control points: results are cached, so that moving the
    mouse only recomputes the last segments of the drawing.
    """
    key = (float(P0[0]), float(P0[1]), float(P1[0]), float(P1[1]), float(P2[0]), float(P2[1]),
           float(P3[0]), float(P3[1]), float(tension), int(samples), float(max_spacing or 0))
    return _cached_segment(key).copy()


def _sample_with_max_spacing(sample_function, samples, max_spacing):
    """Common regular-density sampling for a segment evaluator `sample_function(count)`."""
    samples = max(2, int(samples))
    if not max_spacing or max_spacing <= 0:
        return sample_function(samples)
    coarse = sample_function(64)
    length = float(np.sum(np.hypot(*(coarse[1:] - coarse[:-1]).T))) if len(coarse) > 1 else 0.0
    count = min(MAX_VERTICES_PER_SEGMENT, max(2, int(np.ceil(length / max_spacing)) + 1))
    dense = sample_function(min(20000, max(64, 4 * count)))
    return _resample(dense, count)


@lru_cache(maxsize=4096)
def _cached_segment(key):
    P0, P1, P2, P3 = (np.array(key[i:i + 2]) for i in (0, 2, 4, 6))
    tension, samples, max_spacing = key[8], key[9], key[10]
    return _sample_with_max_spacing(
        lambda count: catmullRomSpline(P0, P1, P2, P3, tension, count), samples, max_spacing)


def _bezier_segment(P0, P1, P2, P3, tension, samples, max_spacing):
    """Cached Bezier segment (same contract as the Catmull-Rom segment)."""
    key = (float(P0[0]), float(P0[1]), float(P1[0]), float(P1[1]), float(P2[0]), float(P2[1]),
           float(P3[0]), float(P3[1]), float(tension), int(samples), float(max_spacing or 0))
    return _cached_bezier_segment(key).copy()


@lru_cache(maxsize=4096)
def _cached_bezier_segment(key):
    P0, P1, P2, P3 = (np.array(key[i:i + 2]) for i in (0, 2, 4, 6))
    tension, samples, max_spacing = key[8], key[9], key[10]
    return _sample_with_max_spacing(
        lambda count: bezierSegment(P0, P1, P2, P3, tension, count), samples, max_spacing)


def _sample_span(eval_points, start_point, end_point, samples, max_spacing):
    """Sample one parametric span with regular vertex density support."""
    start_point = np.asarray(start_point, dtype=float)
    end_point = np.asarray(end_point, dtype=float)
    samples = max(2, int(samples))

    def evaluate(count):
        count = max(2, int(count))
        pts = eval_points(count)
        pts[0] = start_point
        pts[-1] = end_point
        return pts

    return _sample_with_max_spacing(evaluate, samples, max_spacing)


# ---------------------------------------------------------------------------
# Additional curve algorithms: Akima, 3-point arc, Chaikin, TCB, PCHIP,
# natural cubic, uniform cubic B-spline and clothoid
# ---------------------------------------------------------------------------

def _hermite_points(P0, P1, D0, D1, count):
    """Cubic Hermite segment P0 -> P1, derivatives D0/D1 with respect to the parameter."""
    P0 = np.asarray(P0, dtype=float)
    P1 = np.asarray(P1, dtype=float)
    D0 = np.asarray(D0, dtype=float)
    D1 = np.asarray(D1, dtype=float)
    count = max(2, int(count))
    t = np.linspace(0.0, 1.0, count).reshape(count, 1)
    t2 = t * t
    t3 = t2 * t
    pts = ((2.0 * t3 - 3.0 * t2 + 1.0) * P0 + (t3 - 2.0 * t2 + t) * D0
           + (-2.0 * t3 + 3.0 * t2) * P1 + (t3 - t2) * D1)
    if not np.all(np.isfinite(pts)):
        return _linear(P0, P1, count)
    pts[0] = P0
    pts[-1] = P1
    return pts


def _hermite_pair(A, B, D0, D1, samples, max_spacing):
    """Sample a cubic Hermite node pair, forcing the exact end points."""
    def evaluate(count):
        return _hermite_points(A, B, D0, D1, count)

    return _sample_span(evaluate, A, B, samples, max_spacing)


def _dist(a, b):
    return float(np.hypot(b[0] - a[0], b[1] - a[1]))


# ---- Akima -----------------------------------------------------------------

def _akima_tangents(P, closed=False):
    """Tangent vectors (derivative wrt chord length) of the Akima local spline."""
    P = np.asarray(P, dtype=float)
    n = len(P)
    slopes = []
    for i in range(n if closed else n - 1):
        a = P[i]
        b = P[(i + 1) % n]
        h = _dist(a, b)
        slopes.append((b - a) / h if h > 1e-12 else np.zeros(2))
    if closed:
        tangents = []
        for i in range(n):
            d_m2 = slopes[(i - 2) % n]
            d_m1 = slopes[(i - 1) % n]
            d_0 = slopes[i % n]
            d_p1 = slopes[(i + 1) % n]
            w1 = float(np.hypot(*(d_p1 - d_0)))
            w2 = float(np.hypot(*(d_m1 - d_m2)))
            if w1 + w2 > 1e-12:
                tangents.append((w1 * d_m1 + w2 * d_0) / (w1 + w2))
            else:
                tangents.append(0.5 * (d_m1 + d_0))
        return tangents
    m = len(slopes)
    if m == 0:
        return [np.zeros(2) for _ in range(n)]
    if m >= 2:
        s_m1 = 2.0 * slopes[0] - slopes[1]
        s_m2 = 2.0 * s_m1 - slopes[0]
        s_n1 = 2.0 * slopes[-1] - slopes[-2]
        s_n2 = 2.0 * s_n1 - slopes[-1]
    else:
        s_m1 = slopes[0].copy()
        s_m2 = s_m1.copy()
        s_n1 = s_m1.copy()
        s_n2 = s_m1.copy()
    ext = [s_m2, s_m1, *slopes, s_n1, s_n2]
    tangents = []
    for i in range(n):
        d_m2, d_m1, d_0, d_p1 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        w1 = float(np.hypot(*(d_p1 - d_0)))
        w2 = float(np.hypot(*(d_m1 - d_m2)))
        if w1 + w2 > 1e-12:
            tangents.append((w1 * d_m1 + w2 * d_0) / (w1 + w2))
        else:
            tangents.append(0.5 * (d_m1 + d_0))
    return tangents


def _akima_pair(P, tangents, i, j, samples, max_spacing):
    """Sample the Akima node pair i -> j with the derivatives derived from `tangents`."""
    A, B = P[i], P[j]
    h = _dist(A, B)
    D0 = h * tangents[i]
    D1 = h * tangents[j]

    def evaluate(count):
        if h <= 1e-12:
            return _linear(A, B, count)
        return _hermite_points(A, B, D0, D1, count)

    return _sample_span(evaluate, A, B, samples, max_spacing)


def _akima_run(P, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    tangents = _akima_tangents(P, closed)
    pairs = n if closed else n - 1
    return [_akima_pair(P, tangents, i, (i + 1) % n, samples, max_spacing)
            for i in range(pairs)]


# ---- Kochanek-Bartels (TCB) -------------------------------------------------

def _tcb_tangents(P, tension, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    t = float(tension) if tension is not None and np.isfinite(tension) else 0.5
    factor = (1.0 - t) / 2.0
    tangents = []
    for i in range(n):
        if closed:
            prev = P[(i - 1) % n]
            nxt = P[(i + 1) % n]
        elif i == 0:
            prev = 2.0 * P[0] - P[1]
            nxt = P[1]
        elif i == n - 1:
            prev = P[n - 2]
            nxt = 2.0 * P[-1] - P[-2]
        else:
            prev = P[i - 1]
            nxt = P[i + 1]
        tangents.append(factor * (nxt - prev))
    return tangents


def _tcb_run(P, tension, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    tangents = _tcb_tangents(P, tension, closed)
    pairs = n if closed else n - 1
    return [_hermite_pair(P[i], P[(i + 1) % n], tangents[i], tangents[(i + 1) % n],
                          samples, max_spacing)
            for i in range(pairs)]


# ---- Fritsch-Carlson monotone cubic (PCHIP) --------------------------------

def _pchip_open_tangents(values, h):
    values = np.asarray(values, dtype=float)
    n = len(values)
    m = np.zeros(n, dtype=float)
    if n < 2:
        return m
    delta = np.zeros(n - 1, dtype=float)
    for i in range(n - 1):
        if h[i] > 1e-12:
            delta[i] = (values[i + 1] - values[i]) / h[i]
    if n == 2:
        m[:] = delta[0]
        return m
    h0, h1 = h[0], h[1]
    d0, d1 = delta[0], delta[1]
    if h0 > 1e-12:
        m0 = ((2.0 * h0 + h1) * d0 - h0 * d1) / (h0 + h1) if h1 > 1e-12 else d0
        if d0 == 0.0 or m0 * d0 <= 0.0:
            m0 = 0.0
        elif d0 * d1 < 0.0 and abs(m0) > 3.0 * abs(d0):
            m0 = 3.0 * d0
        m[0] = m0
    hl, hp = h[-1], h[-2]
    dl, dp = delta[-1], delta[-2]
    if hl > 1e-12:
        mn = ((2.0 * hl + hp) * dl - hl * dp) / (hl + hp) if hp > 1e-12 else dl
        if dl == 0.0 or mn * dl <= 0.0:
            mn = 0.0
        elif dl * dp < 0.0 and abs(mn) > 3.0 * abs(dl):
            mn = 3.0 * dl
        m[-1] = mn
    for i in range(1, n - 1):
        hm, hp_ = h[i - 1], h[i]
        dm, dp_ = delta[i - 1], delta[i]
        if (hm <= 1e-12 or hp_ <= 1e-12 or dm == 0.0 or dp_ == 0.0
                or dm * dp_ <= 0.0):
            m[i] = 0.0
        else:
            w1 = 2.0 * hp_ + hm
            w2 = hp_ + 2.0 * hm
            m[i] = (w1 + w2) / (w1 / dm + w2 / dp_)
    return m


def _pchip_closed_tangents(values, h):
    values = np.asarray(values, dtype=float)
    n = len(values)
    delta = np.zeros(n, dtype=float)
    for i in range(n):
        if h[i] > 1e-12:
            delta[i] = (values[(i + 1) % n] - values[i]) / h[i]
    m = np.zeros(n, dtype=float)
    for i in range(n):
        hm, hp = h[(i - 1) % n], h[i]
        dm, dp = delta[(i - 1) % n], delta[i]
        if hm <= 1e-12 or hp <= 1e-12 or dm == 0.0 or dp == 0.0 or dm * dp <= 0.0:
            m[i] = 0.0
        else:
            w1 = 2.0 * hp + hm
            w2 = hp + 2.0 * hm
            m[i] = (w1 + w2) / (w1 / dm + w2 / dp)
    return m


def _pchip_tangent_data(P, closed):
    n = len(P)
    if closed:
        h = np.array([_dist(P[i], P[(i + 1) % n]) for i in range(n)])
        tangents = np.column_stack([_pchip_closed_tangents(P[:, 0], h),
                                    _pchip_closed_tangents(P[:, 1], h)])
    else:
        h = np.array([_dist(P[i], P[i + 1]) for i in range(n - 1)])
        tangents = np.column_stack([_pchip_open_tangents(P[:, 0], h),
                                    _pchip_open_tangents(P[:, 1], h)])
    return h, tangents


def _pchip_pair(A, B, D0, D1, hi, samples, max_spacing):
    def evaluate(count):
        if hi <= 1e-12:
            return _linear(A, B, count)
        return _hermite_points(A, B, D0, D1, count)

    return _sample_span(evaluate, A, B, samples, max_spacing)


def _pchip_run(P, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    h, tangents = _pchip_tangent_data(P, closed)
    pairs = n if closed else n - 1
    segs = []
    for i in range(pairs):
        j = (i + 1) % n
        hi = float(h[i])
        segs.append(_pchip_pair(P[i], P[j], hi * tangents[i], hi * tangents[j], hi,
                                samples, max_spacing))
    return segs


# ---- Natural cubic spline ---------------------------------------------------

def _natural_second_derivatives(P, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 3:
        return np.zeros_like(P)
    A = np.zeros((n, n), dtype=float)
    rhs = np.zeros((n, 2), dtype=float)
    if closed:
        for i in range(n):
            im = (i - 1) % n
            ip = (i + 1) % n
            A[i, im] += 1.0 / 6.0
            A[i, i] += 2.0 / 3.0
            A[i, ip] += 1.0 / 6.0
            rhs[i] = P[im] - 2.0 * P[i] + P[ip]
    else:
        A[0, 0] = 1.0
        A[-1, -1] = 1.0
        for i in range(1, n - 1):
            A[i, i - 1] = 1.0 / 6.0
            A[i, i] = 2.0 / 3.0
            A[i, i + 1] = 1.0 / 6.0
            rhs[i] = P[i - 1] - 2.0 * P[i] + P[i + 1]
    return _solve_control_points(A, rhs)


def _natural_pair(A, B, Mi, Mj, samples, max_spacing):
    def evaluate(count):
        count = max(2, int(count))
        u = np.linspace(0.0, 1.0, count).reshape(count, 1)
        ui = 1.0 - u
        pts = (Mi * (ui ** 3) / 6.0 + Mj * (u ** 3) / 6.0
               + (A - Mi / 6.0) * ui + (B - Mj / 6.0) * u)
        if not np.all(np.isfinite(pts)):
            return _linear(A, B, count)
        pts[0] = A
        pts[-1] = B
        return pts

    return _sample_span(evaluate, A, B, samples, max_spacing)


def _natural_run(P, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    M = _natural_second_derivatives(P, closed)
    pairs = n if closed else n - 1
    return [_natural_pair(P[i], P[(i + 1) % n], M[i], M[(i + 1) % n], samples, max_spacing)
            for i in range(pairs)]


# ---- Chaikin corner cutting -------------------------------------------------

def _chaikin_dense(P, closed, iterations=5):
    P = np.asarray(P, dtype=float)
    n = len(P)
    pts = P.copy()
    params = np.arange(n, dtype=float)
    for _ in range(iterations):
        m = len(pts)
        new_pts = []
        new_params = []
        if closed:
            for j in range(m):
                a = pts[j]
                ta = params[j]
                b = pts[(j + 1) % m]
                tb = params[j + 1] if j + 1 < m else params[0] + n
                dt = tb - ta
                new_pts.append(0.75 * a + 0.25 * b)
                new_params.append(ta + 0.25 * dt)
                new_pts.append(0.25 * a + 0.75 * b)
                new_params.append(ta + 0.75 * dt)
        else:
            new_pts.append(pts[0])
            new_params.append(params[0])
            for j in range(m - 1):
                a = pts[j]
                b = pts[j + 1]
                dt = params[j + 1] - params[j]
                new_pts.append(0.75 * a + 0.25 * b)
                new_params.append(params[j] + 0.25 * dt)
                new_pts.append(0.25 * a + 0.75 * b)
                new_params.append(params[j] + 0.75 * dt)
            new_pts.append(pts[-1])
            new_params.append(params[-1])
        pts = np.asarray(new_pts, dtype=float)
        params = np.asarray(new_params, dtype=float)
    if closed:
        params = np.mod(params, float(n))
        order = np.argsort(params)
        pts = pts[order]
        params = params[order]
    return pts, params


def _chaikin_closed_evaluator(P, dense=None, params=None):
    n = len(P)
    if dense is None or params is None:
        dense, params = _chaikin_dense(P, True, 5)
    ext_t = np.concatenate(([params[-1] - n], params, [params[0] + n]))
    ext_p = np.vstack((dense[-1], dense, dense[0]))

    def eval_t(ts):
        x = np.interp(ts, ext_t, ext_p[:, 0])
        y = np.interp(ts, ext_t, ext_p[:, 1])
        return np.column_stack((x, y))

    return eval_t


def _chaikin_run(P, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    dense, params = _chaikin_dense(P, closed, 5)
    if closed:
        eval_t = _chaikin_closed_evaluator(P, dense, params)

        def boundary(t):
            return eval_t(np.array([t]))[0]

        segs = []
        for i in range(n):
            t0, t1 = float(i), float(i + 1)
            s0, s1 = boundary(t0), boundary(t1)

            def evaluate(count, t0=t0, t1=t1, eval_t=eval_t):
                count = max(2, int(count))
                return eval_t(np.linspace(t0, t1, count))

            segs.append(_sample_span(evaluate, s0, s1, samples, max_spacing))
        segs[-1][-1] = segs[0][0]
        return segs

    def eval_t(ts):
        x = np.interp(ts, params, dense[:, 0])
        y = np.interp(ts, params, dense[:, 1])
        return np.column_stack((x, y))

    segs = []
    for i in range(n - 1):
        t0, t1 = float(i), float(i + 1)
        s0, s1 = eval_t(np.array([t0]))[0], eval_t(np.array([t1]))[0]

        def evaluate(count, t0=t0, t1=t1, eval_t=eval_t):
            count = max(2, int(count))
            return eval_t(np.linspace(t0, t1, count))

        segs.append(_sample_span(evaluate, s0, s1, samples, max_spacing))
    segs[0][0] = P[0]
    segs[-1][-1] = P[-1]
    return segs


# ---- Uniform cubic B-spline (duplicated end control points) -----------------

def _bspline_basis(t):
    t = np.asarray(t, dtype=float)
    t2 = t * t
    t3 = t2 * t
    return ((-t3 + 3.0 * t2 - 3.0 * t + 1.0) / 6.0,
            (3.0 * t3 - 6.0 * t2 + 4.0) / 6.0,
            (-3.0 * t3 + 3.0 * t2 + 3.0 * t + 1.0) / 6.0,
            t3 / 6.0)


def _bspline_closed_eval(P):
    n = len(P)

    def eval_us(us):
        us = np.asarray(us, dtype=float)
        base = np.floor(us).astype(int)
        t = us - base
        idx = base % n
        b0, b1, b2, b3 = _bspline_basis(t)
        return (b0[:, None] * P[idx] + b1[:, None] * P[(idx + 1) % n]
                + b2[:, None] * P[(idx + 2) % n] + b3[:, None] * P[(idx + 3) % n])

    return eval_us


def _bspline_run(P, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    if closed:
        eval_us = _bspline_closed_eval(P)

        segs = []
        for i in range(n):
            u0, u1 = float(i), float(i + 1)
            s0, s1 = eval_us(np.array([u0]))[0], eval_us(np.array([u1]))[0]

            def evaluate(count, u0=u0, u1=u1, eval_us=eval_us):
                count = max(2, int(count))
                return eval_us(np.linspace(u0, u1, count))

            segs.append(_sample_span(evaluate, s0, s1, samples, max_spacing))
        segs[-1][-1] = segs[0][0]
        return segs

    C = np.vstack((P[0], P[0], P, P[-1], P[-1]))
    blocks = len(C) - 3

    def eval_us(us):
        us = np.asarray(us, dtype=float)
        raw_k = np.floor(us).astype(int)
        k = np.clip(raw_k, 0, blocks - 1)
        t = us - k
        b0, b1, b2, b3 = _bspline_basis(t)
        pts = (b0[:, None] * C[k] + b1[:, None] * C[k + 1]
               + b2[:, None] * C[k + 2] + b3[:, None] * C[k + 3])
        return pts

    segs = []
    total = float(blocks)
    for i in range(n - 1):
        u0 = total * float(i) / float(n - 1)
        u1 = total * float(i + 1) / float(n - 1)
        s0, s1 = eval_us(np.array([u0]))[0], eval_us(np.array([u1]))[0]

        def evaluate(count, u0=u0, u1=u1, eval_us=eval_us):
            count = max(2, int(count))
            return eval_us(np.linspace(u0, u1, count))

        segs.append(_sample_span(evaluate, s0, s1, samples, max_spacing))
    segs[0][0] = P[0]
    segs[-1][-1] = P[-1]
    return segs


# ---- 3-point circular arcs (QGIS Digitize with Curve rhythm) -----------------

def _linear_samples(P0, P1, samples, max_spacing):
    P0 = np.asarray(P0, dtype=float)
    P1 = np.asarray(P1, dtype=float)
    return _sample_span(lambda count: _linear(P0, P1, count), P0, P1,
                        samples, max_spacing)


def _arc3_two_segments(A, B, C, samples, max_spacing):
    """Circular arc A -> B -> C (through B), split at B; straight if collinear."""
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)
    ab = _dist(A, B)
    bc = _dist(B, C)
    ac = _dist(A, C)
    scale = max(ab, bc, ac, 1.0)
    cross = (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0])
    if ab <= 1e-12 or bc <= 1e-12 or abs(cross) <= 1e-9 * scale * scale:
        return (_linear_samples(A, B, samples, max_spacing),
                _linear_samples(B, C, samples, max_spacing))

    d = 2.0 * (A[0] * (B[1] - C[1]) + B[0] * (C[1] - A[1]) + C[0] * (A[1] - B[1]))
    a2 = A[0] * A[0] + A[1] * A[1]
    b2 = B[0] * B[0] + B[1] * B[1]
    c2 = C[0] * C[0] + C[1] * C[1]
    ux = (a2 * (B[1] - C[1]) + b2 * (C[1] - A[1]) + c2 * (A[1] - B[1])) / d
    uy = (a2 * (C[0] - B[0]) + b2 * (A[0] - C[0]) + c2 * (B[0] - A[0])) / d
    center = np.array([ux, uy])
    radius = float(np.hypot(A[0] - ux, A[1] - uy))
    if not np.isfinite(radius) or radius <= 1e-12:
        return (_linear_samples(A, B, samples, max_spacing),
                _linear_samples(B, C, samples, max_spacing))
    ta = math.atan2(A[1] - uy, A[0] - ux)
    tb = math.atan2(B[1] - uy, B[0] - ux)
    tc = math.atan2(C[1] - uy, C[0] - ux)
    two_pi = 2.0 * math.pi
    dab = (tb - ta) % two_pi
    dbc = (tc - tb) % two_pi
    if dab + dbc < two_pi:
        direction = 1.0
        sweep_ab, sweep_bc = dab, dbc
    else:
        direction = -1.0
        sweep_ab, sweep_bc = two_pi - dab, two_pi - dbc

    def half_eval(theta_start, sweep, count):
        count = max(2, int(count))
        u = np.linspace(0.0, 1.0, count)
        angles = theta_start + direction * sweep * u
        return center + radius * np.column_stack((np.cos(angles), np.sin(angles)))

    def eval_ab(count):
        return half_eval(ta, sweep_ab, count)

    def eval_bc(count):
        return half_eval(tb, sweep_bc, count)

    seg_ab = _sample_span(eval_ab, A, B, samples, max_spacing)
    seg_bc = _sample_span(eval_bc, B, C, samples, max_spacing)
    return seg_ab, seg_bc


def _arc3_run_nodes(points, samples, max_spacing=None):
    P = np.asarray(points, dtype=float)
    n = len(P)
    segs = []
    i = 0
    while i + 2 < n:
        s1, s2 = _arc3_two_segments(P[i], P[i + 1], P[i + 2], samples, max_spacing)
        segs.append(s1)
        segs.append(s2)
        i += 2
    if i + 1 < n:
        segs.append(_linear_samples(P[i], P[i + 1], samples, max_spacing))
    return segs


# ---- Clothoid (Euler spiral, linear curvature, numerical integration) ------

_CLOTHOID_U = (np.arange(16) + 0.5) / 16.0


def _clothoid_integral_pair(theta0, delta, b):
    u = _CLOTHOID_U
    e = np.exp(1j * (theta0 + delta * u + b * (u * u - u)))
    return np.mean(e), np.mean(1j * (u * u - u) * e)


def _clothoid_integral(theta0, delta, b):
    u = _CLOTHOID_U
    return np.mean(np.exp(1j * (theta0 + delta * u + b * (u * u - u))))


def _clothoid_solve_b(theta0, theta1, chord):
    """Find the quadratic tangent-angle term b so the spiral chord follows `chord`."""
    v = np.asarray(chord, dtype=float)
    if float(np.hypot(v[0], v[1])) <= 1e-12:
        return None
    delta = math.atan2(math.sin(theta1 - theta0), math.cos(theta1 - theta0))
    phi = math.atan2(v[1], v[0])
    b = 0.0
    for _ in range(20):
        mean_e, mean_deriv = _clothoid_integral_pair(theta0, delta, b)
        if abs(mean_e) <= 1e-14:
            break
        err = math.atan2(mean_e.imag, mean_e.real) - phi
        err = math.atan2(math.sin(err), math.cos(err))
        if abs(err) < 1e-10:
            break
        deriv = (mean_deriv / mean_e).imag
        if abs(deriv) < 1e-12:
            break
        step = err / deriv
        if abs(step) > 20.0:
            step = 20.0 * math.copysign(1.0, step)
        b -= step
        if abs(b) > 1e4:
            break
    mean_e, _ = _clothoid_integral_pair(theta0, delta, b)
    if abs(mean_e) > 1e-14:
        err = math.atan2(mean_e.imag, mean_e.real) - phi
        err = math.atan2(math.sin(err), math.cos(err))
        if abs(err) < 1e-6 and (mean_e.real * v[0] + mean_e.imag * v[1]) > 0:
            return b
    # Robust fallback: bracket the root closest to zero on a coarse grid
    u = _CLOTHOID_U
    bs = np.linspace(-60.0, 60.0, 241)
    theta = theta0 + delta * u[None, :] + bs[:, None] * (u[None, :] ** 2 - u[None, :])
    I_all = np.mean(np.exp(1j * theta), axis=1)
    vals = I_all.real * v[1] - I_all.imag * v[0]
    best = None
    for k in range(len(bs) - 1):
        if vals[k] == 0.0 or vals[k] * vals[k + 1] < 0.0:
            lo, hi = bs[k], bs[k + 1]
            flo = vals[k]
            for _ in range(45):
                mid = 0.5 * (lo + hi)
                Im = _clothoid_integral(theta0, delta, mid)
                fm = Im.real * v[1] - Im.imag * v[0]
                if fm * flo <= 0.0:
                    hi = mid
                else:
                    lo = mid
                    flo = fm
            b2 = 0.5 * (lo + hi)
            Ic = _clothoid_integral(theta0, delta, b2)
            if Ic.real * v[0] + Ic.imag * v[1] > 0.0 and (best is None or abs(b2) < abs(best)):
                best = b2
    return best


def _clothoid_tangent_angles(P, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    angles = []
    for i in range(n):
        if closed:
            v = P[(i + 1) % n] - P[(i - 1) % n]
        elif i == 0:
            v = P[1] - P[0]
        elif i == n - 1:
            v = P[-1] - P[-2]
        else:
            v = P[i + 1] - P[i - 1]
        if float(np.hypot(v[0], v[1])) <= 1e-12:
            if i > 0:
                v = P[i] - P[i - 1]
            elif n > 1:
                v = P[1] - P[0]
            if float(np.hypot(v[0], v[1])) <= 1e-12:
                v = np.array([1.0, 0.0])
        angles.append(math.atan2(v[1], v[0]))
    return angles


def _clothoid_path(A, B, theta0, theta1):
    v = B - A
    D = float(np.hypot(v[0], v[1]))
    delta = math.atan2(math.sin(theta1 - theta0), math.cos(theta1 - theta0))
    b = _clothoid_solve_b(theta0, theta1, v)
    if b is None:
        return None
    u = np.linspace(0.0, 1.0, 257)
    theta = theta0 + delta * u + b * (u * u - u)
    e = np.exp(1j * theta)
    du = u[1] - u[0]
    cum = np.empty_like(e)
    cum[0] = 0.0j
    cum[1:] = np.cumsum((e[1:] + e[:-1]) * 0.5 * du)
    total = cum[-1]
    if abs(total) <= 1e-14:
        return None
    length = D / abs(total)
    pts = np.empty((len(u), 2), dtype=float)
    pts[:, 0] = A[0] + length * cum.real
    pts[:, 1] = A[1] + length * cum.imag
    pts[0] = A
    pts[-1] = B
    if not np.all(np.isfinite(pts)):
        return None
    return pts, u


def _clothoid_pair(A, B, theta0, theta1, samples, max_spacing):
    chord = B - A
    D = float(np.hypot(chord[0], chord[1]))
    if D <= 1e-12:
        def evaluate_dup(count):
            return _linear(A, B, count)

        return _sample_span(evaluate_dup, A, B, samples, max_spacing)
    path = _clothoid_path(A, B, theta0, theta1)
    if path is None:
        T0 = np.array([math.cos(theta0), math.sin(theta0)]) * D
        T1 = np.array([math.cos(theta1), math.sin(theta1)]) * D

        def evaluate(count):
            return _hermite_points(A, B, T0, T1, count)
    else:
        dense, u = path

        def evaluate(count):
            count = max(2, int(count))
            us = np.linspace(0.0, 1.0, count)
            x = np.interp(us, u, dense[:, 0])
            y = np.interp(us, u, dense[:, 1])
            return np.column_stack((x, y))

    return _sample_span(evaluate, A, B, samples, max_spacing)


def _clothoid_run(P, samples, max_spacing, closed=False):
    P = np.asarray(P, dtype=float)
    n = len(P)
    if n < 2:
        return []
    angles = _clothoid_tangent_angles(P, closed)
    pairs = n if closed else n - 1
    return [_clothoid_pair(P[i], P[(i + 1) % n], angles[i], angles[(i + 1) % n],
                           samples, max_spacing)
            for i in range(pairs)]


def _interpolate_new_algorithm(P, tension, samples, max_spacing, closed, algorithm):
    """Dispatch for the added interpolation/approximation algorithms."""
    if algorithm == ALGORITHM_AKIMA:
        return _akima_run(P, samples, max_spacing, closed=closed)
    if algorithm == ALGORITHM_ARC3:
        points = np.vstack((P, P[:1])) if closed else P
        return _arc3_run_nodes(points, samples, max_spacing)
    if algorithm == ALGORITHM_CHAIKIN:
        return _chaikin_run(P, samples, max_spacing, closed=closed)
    if algorithm == ALGORITHM_TCB:
        return _tcb_run(P, tension, samples, max_spacing, closed=closed)
    if algorithm == ALGORITHM_PCHIP:
        return _pchip_run(P, samples, max_spacing, closed=closed)
    if algorithm == ALGORITHM_NATURAL:
        return _natural_run(P, samples, max_spacing, closed=closed)
    if algorithm == ALGORITHM_BSPLINE:
        return _bspline_run(P, samples, max_spacing, closed=closed)
    if algorithm == ALGORITHM_CLOTHOID:
        return _clothoid_run(P, samples, max_spacing, closed=closed)
    return []


def _qgis_nurbs_setup(ctrl, degree_hint=3):
    """QGIS Digitize-With-NURBS knot vector: uniform clamped, degree = min(hint, n-1), weights 1."""
    n = len(ctrl)
    degree = min(int(degree_hint), n - 1)
    if degree < 1:
        degree = 1
    knots = [0.0] * (degree + 1)
    num_middle = n - degree - 1
    for i in range(num_middle):
        knots.append(float(i + 1) / float(num_middle + 1))
    knots += [1.0] * (degree + 1)
    return degree, knots


def _qgis_nurbs_value(ctrl, degree, knots, u):
    """de Boor evaluation of the clamped NURBS (weights 1) at u in [0, 1]."""
    n = len(ctrl)
    if u <= 0.0:
        return np.asarray(ctrl[0], dtype=float)
    if u >= 1.0:
        return np.asarray(ctrl[-1], dtype=float)
    span = n - 1
    for k in range(degree, n):
        if knots[k] <= u < knots[k + 1]:
            span = k
            break
    return _de_boor(span, u, ctrl, degree, knots)


def _nurbs_qgis_segment(ctrl, degree, knots, a, b, samples, max_spacing):
    def evaluate(count):
        count = max(2, int(count))
        us = np.linspace(a, b, count)
        pts = np.empty((count, 2), dtype=float)
        for j, u in enumerate(us):
            pts[j] = _qgis_nurbs_value(ctrl, degree, knots, float(u))
        return pts
    return _sample_with_max_spacing(evaluate, samples, max_spacing)


def _interpolate_nurbs_qgis(P, samples, max_spacing, closed=False):
    """
    NURBS as QGIS 4 does it ("Digitize with NURBS Curve"): the clicked points are the
    *control* points, degree 3 (reduced when there are too few points), uniform clamped knot
    vector, weights 1. The curve is attracted to the points but does not pass through them
    (except both ends). A closed ring appends the first control point at the end.
    """
    P = np.asarray(P, dtype=float)
    n0 = len(P)
    if closed:
        ctrl = np.vstack([P, P[:1]])
        pairs = n0
    else:
        ctrl = P
        pairs = n0 - 1
    if len(ctrl) < 2 or pairs < 1:
        return []
    degree, knots = _qgis_nurbs_setup(ctrl)
    knots = list(knots)

    result = []
    for i in range(pairs):
        a = float(i) / float(pairs)
        b = float(i + 1) / float(pairs)
        result.append(_nurbs_qgis_segment(ctrl, degree, knots, a, b, samples, max_spacing))
    # force the exact end points (clamped NURBS already starts/ends at the first/last control point)
    result[0][0] = ctrl[0]
    result[-1][-1] = ctrl[-1]
    return result


def interpolate_run(points, tension, samples, closed=False, max_spacing=None,
                    algorithm=DEFAULT_ALGORITHM):
    """
    Interpolate a run of points without breaks.
    Returns one array of points per segment: `samples` points, or regularly spaced points
    at most `max_spacing` apart when it is given.

    `algorithm` is one of ALGORITHMS ('catmull-rom' default, 'bezier', 'nurbs', ...).
    An unknown algorithm value falls back to 'catmull-rom'.
    """
    algorithm = _resolve_algorithm(algorithm)
    P = np.asarray(points, dtype=float)
    n = len(P)
    if n < 2:
        return []
    if closed:
        if n < 3:
            return [np.array([P[i], P[(i + 1) % n]]) for i in range(n)]
        if algorithm == ALGORITHM_NURBS:
            return _interpolate_nurbs_qgis(P, samples, max_spacing, closed=True)
        if algorithm == ALGORITHM_BEZIER:
            return [_bezier_segment(P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n],
                                    tension, samples, max_spacing) for i in range(n)]
        if algorithm not in (ALGORITHM_CATMULL_ROM,):
            return _interpolate_new_algorithm(P, tension, samples, max_spacing, True, algorithm)
        return [_curve_segment(P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n], tension, samples, max_spacing)
                for i in range(n)]
    if n == 2:
        # straight segment: no need for intermediate vertices
        return [np.array([P[0], P[1]])]
    if algorithm == ALGORITHM_NURBS:
        return _interpolate_nurbs_qgis(P, samples, max_spacing, closed=False)
    if algorithm == ALGORITHM_BEZIER:
        ext = np.vstack([_phantom(P, True), P, _phantom(P, False)])
        return [_bezier_segment(ext[i], ext[i + 1], ext[i + 2], ext[i + 3], tension, samples, max_spacing)
                for i in range(n - 1)]
    if algorithm not in (ALGORITHM_CATMULL_ROM,):
        return _interpolate_new_algorithm(P, tension, samples, max_spacing, False, algorithm)
    ext = np.vstack([_phantom(P, True), P, _phantom(P, False)])
    return [_curve_segment(ext[i], ext[i + 1], ext[i + 2], ext[i + 3], tension, samples, max_spacing)
            for i in range(n - 1)]


def _is_break(nodes, i):
    """A node breaks the spline if it is a cusp or touches a traced segment."""
    node = nodes[i]
    if node.cusp or node.trace:
        return True
    return i + 1 < len(nodes) and bool(nodes[i + 1].trace)


def _bezier_arc_half(P0, P1, P2, samples):
    """
    Quadratic Bezier whose control point is chosen so the curve passes through the clicked
    "through" point P1 at t = 0.5 (start / through / end = QGIS "Digitize with Curve" 3-point
    arc style, but as a Bezier):
        B(t) = (1-t)^2 P0 + 2(1-t)t C + t^2 P2,  C = 2*P1 - (P0 + P2) / 2
    Returns (first_half, second_half): the arc from P0 to P1 and from P1 to P2.
    """
    P0 = np.asarray(P0, dtype=float)
    P1 = np.asarray(P1, dtype=float)
    P2 = np.asarray(P2, dtype=float)
    C = 2.0 * P1 - 0.5 * (P0 + P2)
    n = max(2, int(samples))
    ts = np.linspace(0.0, 1.0, n * 2 - 1)
    pts = ((1 - ts) ** 2)[:, None] * P0 + (2 * (1 - ts) * ts)[:, None] * C + (ts ** 2)[:, None] * P2
    first = pts[:n].copy()
    second = pts[n - 1:].copy()
    first[0] = P0
    first[-1] = P1
    second[0] = P1
    second[-1] = P2
    return first, second


def _bezier_arc_segments(P0, P1, P2, samples, max_spacing=None):
    """
    The two halves of the 3-point Bezier arc (P0 -> through P1 -> P2). With `max_spacing`
    (> 0) each half is sampled all along the curve at most `max_spacing` apart, instead of
    `samples` points per half.
    """
    if not max_spacing or max_spacing <= 0:
        return _bezier_arc_half(P0, P1, P2, samples)
    P0 = np.asarray(P0, dtype=float)
    P1 = np.asarray(P1, dtype=float)
    P2 = np.asarray(P2, dtype=float)
    C = 2.0 * P1 - 0.5 * (P0 + P2)

    def eval_span(t_start, t_end):
        def evaluate(count):
            count = max(2, int(count))
            ts = np.linspace(t_start, t_end, count)
            return ((1 - ts) ** 2)[:, None] * P0 + (2 * (1 - ts) * ts)[:, None] * C \
                + (ts ** 2)[:, None] * P2
        return evaluate

    first = _sample_span(eval_span(0.0, 0.5), P0, P1, samples, max_spacing)
    second = _sample_span(eval_span(0.5, 1.0), P1, P2, samples, max_spacing)
    return first, second


def _bezier_run_nodes(run_nodes, samples, max_spacing=None):
    """
    Click-only Bezier chain, 3-point arc style (QGIS "Digitize with Curve"): three consecutive
    clicks are start / a point the curve must pass through / end. After the first arc each new
    arc reuses the previous end point and needs two more clicks (through, end). An incomplete
    tail (only one point left) is joined with a straight segment.
    """
    segs = []
    n = len(run_nodes)
    i = 0
    while i + 2 < n:
        a, b, c = run_nodes[i], run_nodes[i + 1], run_nodes[i + 2]
        h1, h2 = _bezier_arc_segments((a.x, a.y), (b.x, b.y), (c.x, c.y), samples, max_spacing)
        segs.append(h1)
        segs.append(h2)
        i += 2
    if i + 1 < n:
        a, b = run_nodes[i], run_nodes[i + 1]
        if max_spacing and max_spacing > 0:
            segs.append(_linear_samples((a.x, a.y), (b.x, b.y), samples, max_spacing))
        else:
            segs.append(np.array([[a.x, a.y], [b.x, b.y]], dtype=float))
    return segs


def segments(nodes, tension, samples, closed=False, max_spacing=None,
             algorithm=DEFAULT_ALGORITHM):
    """
    List of segments (arrays of (x, y)), one per pair of consecutive nodes
    (plus the closing one when `closed`).

    `algorithm` is one of ALGORITHMS ('catmull-rom' default, 'bezier', 'nurbs', ...).
    The original signature (nodes, tension, samples, closed, max_spacing) is preserved.
    """
    algorithm = _resolve_algorithm(algorithm)
    n = len(nodes)
    if n < 2:
        return []

    if closed:
        breaks = [i for i in range(n) if nodes[i].cusp or nodes[i].trace
                  or (nodes[(i + 1) % n].trace)]
        if not breaks:
            if algorithm == ALGORITHM_BEZIER:
                return _bezier_run_nodes([*list(nodes), nodes[0].clone()], samples, max_spacing)
            return interpolate_run([nd.xy() for nd in nodes], tension, samples, closed=True,
                                   max_spacing=max_spacing, algorithm=algorithm)
        # rotate so the sequence starts (and ends) on a break, then treat as open
        b = breaks[0]
        rotated = nodes[b:] + nodes[:b] + [nodes[b]]
        segs = segments(rotated, tension, samples, closed=False, max_spacing=max_spacing,
                        algorithm=algorithm)
        # put the segments back in the original order (segment i starts at node i)
        k = (n - b) % n
        return segs[k:] + segs[:k]

    result = []
    i = 0
    while i < n - 1:
        if nodes[i + 1].trace:
            result.append(np.asarray(nodes[i + 1].trace, dtype=float))
            i += 1
            continue
        # collect a run starting at node i
        j = i + 1
        while j < n - 1 and not _is_break(nodes, j):
            j += 1
        if algorithm == ALGORITHM_BEZIER:
            result.extend(_bezier_run_nodes(nodes[i:j + 1], samples, max_spacing))
        else:
            run = [nd.xy() for nd in nodes[i:j + 1]]
            result.extend(interpolate_run(run, tension, samples, max_spacing=max_spacing,
                                          algorithm=algorithm))
        i = j
    return result


def join(segs):
    """Concatenate segments into a single list of (x, y), removing duplicated joints."""
    out = []
    for seg in segs:
        for p in seg:
            p = (float(p[0]), float(p[1]))
            if not out or out[-1] != p:
                out.append(p)
    return out


def closing_segment(nodes, tension, samples, max_spacing=None, algorithm=DEFAULT_ALGORITHM):
    """
    Last (closing) segment of segments(nodes, ..., closed=True).

    The segment is computed directly without sampling the other segments when the curve has
    no break (cusp or trace). With breaks the full closed computation is reused.
    """
    algorithm = _resolve_algorithm(algorithm)
    n = len(nodes)
    if n < 2:
        return None
    breaks = [i for i in range(n) if nodes[i].cusp or nodes[i].trace
              or nodes[(i + 1) % n].trace]
    if breaks:
        segs = segments(nodes, tension, samples, closed=True, max_spacing=max_spacing,
                        algorithm=algorithm)
        return segs[-1] if segs else None
    if n == 2:
        return np.array([nodes[1].xy(), nodes[0].xy()], dtype=float)
    P = np.asarray([nd.xy() for nd in nodes], dtype=float)
    if algorithm == ALGORITHM_CATMULL_ROM:
        i = n - 1
        return _curve_segment(P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n],
                              tension, samples, max_spacing)
    if algorithm == ALGORITHM_BEZIER:
        if n % 2 == 0:
            _, closing = _bezier_arc_segments(P[n - 2], P[n - 1], P[0], samples, max_spacing)
            return closing
        if max_spacing and max_spacing > 0:
            return _linear_samples(P[n - 1], P[0], samples, max_spacing)
        return np.array([P[n - 1], P[0]], dtype=float)
    if algorithm == ALGORITHM_NURBS:
        ctrl = np.vstack([P, P[:1]])
        degree, knots = _qgis_nurbs_setup(ctrl)
        closing = _nurbs_qgis_segment(ctrl, degree, list(knots),
                                      float(n - 1) / float(n), 1.0, samples, max_spacing)
        closing[-1] = ctrl[-1]
        return closing
    if algorithm == ALGORITHM_AKIMA:
        tangents = _akima_tangents(P, closed=True)
        return _akima_pair(P, tangents, n - 1, 0, samples, max_spacing)
    if algorithm == ALGORITHM_ARC3:
        if n % 2 == 0:
            _, closing = _arc3_two_segments(P[n - 2], P[n - 1], P[0], samples, max_spacing)
            return closing
        return _linear_samples(P[n - 1], P[0], samples, max_spacing)
    if algorithm == ALGORITHM_CHAIKIN:
        eval_t = _chaikin_closed_evaluator(P)
        t0, t1 = float(n - 1), float(n)
        s0, s1 = eval_t(np.array([t0]))[0], eval_t(np.array([t1]))[0]

        def evaluate_ch(count, t0=t0, t1=t1, eval_t=eval_t):
            count = max(2, int(count))
            return eval_t(np.linspace(t0, t1, count))

        closing = _sample_span(evaluate_ch, s0, s1, samples, max_spacing)
        closing[-1] = eval_t(np.array([0.0]))[0]
        return closing
    if algorithm == ALGORITHM_TCB:
        tangents = _tcb_tangents(P, tension, closed=True)
        return _hermite_pair(P[n - 1], P[0], tangents[n - 1], tangents[0],
                             samples, max_spacing)
    if algorithm == ALGORITHM_PCHIP:
        h, tangents = _pchip_tangent_data(P, closed=True)
        hi = float(h[n - 1])
        return _pchip_pair(P[n - 1], P[0], hi * tangents[n - 1], hi * tangents[0],
                           hi, samples, max_spacing)
    if algorithm == ALGORITHM_NATURAL:
        M = _natural_second_derivatives(P, closed=True)
        return _natural_pair(P[n - 1], P[0], M[n - 1], M[0], samples, max_spacing)
    if algorithm == ALGORITHM_BSPLINE:
        eval_us = _bspline_closed_eval(P)
        u0, u1 = float(n - 1), float(n)
        s0, s1 = eval_us(np.array([u0]))[0], eval_us(np.array([u1]))[0]

        def evaluate_bs(count, u0=u0, u1=u1, eval_us=eval_us):
            count = max(2, int(count))
            return eval_us(np.linspace(u0, u1, count))

        closing = _sample_span(evaluate_bs, s0, s1, samples, max_spacing)
        closing[-1] = eval_us(np.array([0.0]))[0]
        return closing
    if algorithm == ALGORITHM_CLOTHOID:
        angles = _clothoid_tangent_angles(P, closed=True)
        return _clothoid_pair(P[n - 1], P[0], angles[n - 1], angles[0],
                              samples, max_spacing)
    return None


def preview_parts(nodes, clicked_count, tension, samples, polygon=False, max_spacing=None,
                  algorithm=DEFAULT_ALGORITHM):
    """
    Solid (validated) and dotted (preview) point lists of the drawing tool.

    `nodes` are the clicked nodes plus the cursor node when it differs from the last click;
    `clicked_count` is the number of clicked nodes. For a polygon with at least 3 clicked
    nodes the closing preview segment of the closed curve is appended to the dotted part.

    Known limitation: the approximating algorithms (nurbs, chaikin, bspline) do not pass
    through the clicked points, so their closing segment does not start exactly at the
    last node (same as their regular segments).
    """
    segs = segments(nodes, tension, samples, max_spacing=max_spacing, algorithm=algorithm)
    fixed = clicked_count - 1 if clicked_count >= 2 else 0
    solid = join(segs[:fixed]) or ([nodes[0].xy()] if nodes else [])
    temp = join(segs[fixed:])
    if polygon and clicked_count >= 3:
        closing = closing_segment(nodes, tension, samples, max_spacing=max_spacing,
                                  algorithm=algorithm)
        if closing is not None:
            temp = join([temp, closing])
    elif polygon and temp:
        temp = [*temp, nodes[0].xy()]
    return solid, temp


def sample_along(points, spacing, closed=False):
    """
    Points every `spacing` along a polyline, starting at its first vertex.
    The end of an open polyline is added too (unless it falls on the last regular point);
    for a closed one the end is the start and is not repeated.
    """
    P = np.asarray(points, dtype=float)
    if len(P) == 0:
        return []
    if len(P) == 1 or spacing <= 0:
        return [tuple(P[0])]
    lengths = np.hypot(*(P[1:] - P[:-1]).T)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    total = cumulative[-1]
    if total <= 0:
        return [tuple(P[0])]
    distances = list(np.arange(0.0, total, spacing))
    tolerance = spacing * 1e-6
    if closed:
        if total - distances[-1] < tolerance:
            distances.pop()
    elif total - distances[-1] > tolerance:
        distances.append(total)
    result = []
    for d in distances:
        i = min(int(np.searchsorted(cumulative, d, side="right")) - 1, len(P) - 2)
        seg = lengths[i]
        t = 0.0 if seg == 0 else (d - cumulative[i]) / seg
        p = P[i] + (P[i + 1] - P[i]) * t
        result.append((float(p[0]), float(p[1])))
    return result
