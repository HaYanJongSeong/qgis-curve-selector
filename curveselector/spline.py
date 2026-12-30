# -*- coding: utf-8 -*-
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
- ``bezier``: cubic Bezier chain passing through the clicked nodes; control
  points are derived from the Catmull-Rom tangents.
- ``nurbs``: interpolating rational B-spline (weights = 1, uniform clamped
  knot vector, de Boor sampling; closed rings use a periodic uniform knot
  vector).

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
ALGORITHMS = (ALGORITHM_CATMULL_ROM, ALGORITHM_BEZIER, ALGORITHM_NURBS)
DEFAULT_ALGORITHM = ALGORITHM_CATMULL_ROM


def normalize_algorithm(algorithm):
    """Return one of ALGORITHMS (tolerant to aliases and None)."""
    value = algorithm or DEFAULT_ALGORITHM
    value = str(value).strip().lower().replace("_", "-")
    if value in ("catmull-rom", "catmullrom", "catmull", "catmull-rom-spline"):
        return ALGORITHM_CATMULL_ROM
    if value in ("bezier", "bézier", "cubic-bezier"):
        return ALGORITHM_BEZIER
    if value in ("nurbs", "b-spline", "bspline", "nurbs-curve"):
        return ALGORITHM_NURBS
    raise ValueError("Unknown curve algorithm: {!r}".format(algorithm))


class Node:
    __slots__ = ("x", "y", "cusp", "trace", "hr", "hl")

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
# NURBS / interpolating B-spline (weights = 1, uniform/clamped knot vectors)
# ---------------------------------------------------------------------------

def _bspline_basis_values(n_ctrl, degree, knots, u):
    """All B-spline basis values N_{i, degree}(u) for i = 0 .. n_ctrl-1 (list)."""
    m = len(knots)
    last = knots[-1]
    N = [0.0] * (m - 1)
    for i in range(m - 1):
        if knots[i] <= u < knots[i + 1] or (u == last and knots[i] < knots[i + 1] and knots[i + 1] == last):
            N[i] = 1.0
    for d in range(1, degree + 1):
        newN = [0.0] * (len(N) - 1)
        for i in range(len(newN)):
            value = 0.0
            denom1 = knots[i + d] - knots[i]
            if denom1 > 0 and N[i] != 0.0:
                value += (u - knots[i]) / denom1 * N[i]
            denom2 = knots[i + d + 1] - knots[i + 1]
            if denom2 > 0 and N[i + 1] != 0.0:
                value += (knots[i + d + 1] - u) / denom2 * N[i + 1]
            newN[i] = value
        N = newN
    return N[:n_ctrl]


def _solve_control_points(matrix, points):
    """Solve A * C = P, falling back on least squares if the matrix is singular."""
    try:
        return np.linalg.solve(matrix, points)
    except np.linalg.LinAlgError:
        return np.linalg.lstsq(matrix, points, rcond=None)[0]


def _nurbs_open_control_points(P):
    """
    Interpolating B-spline through P (open run).

    Degree min(3, n-1), clamped uniform knot vector, uniform parameters i/(n-1);
    the control points are solved from the collocation matrix. Weights are 1
    (NURBS with unit weights reduces to a B-spline).
    """
    P = np.asarray(P, dtype=float)
    n = len(P)
    degree = min(3, n - 1)
    interior = n - degree
    knots = [0.0] * (degree + 1)
    for j in range(1, interior):
        knots.append(j / float(interior))
    knots += [1.0] * (degree + 1)
    params = [i / float(n - 1) for i in range(n)]
    matrix = np.empty((n, n), dtype=float)
    for i, t in enumerate(params):
        matrix[i] = _bspline_basis_values(n, degree, knots, t)
    ctrl = _solve_control_points(matrix, P)
    return ctrl, degree, knots, params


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


def _nurbs_point(ctrl, degree, knots, u):
    """Evaluate the clamped NURBS (weights 1) at parameter u."""
    n = len(ctrl)
    if u >= knots[-1]:
        k = n - 1
    else:
        k = int(np.searchsorted(knots, u, side="right")) - 1
        if k < degree:
            k = degree
        if k > n - 1:
            k = n - 1
    return _de_boor(k, u, ctrl, degree, knots)


def _uniform_periodic_row(n, degree, m):
    """
    B-spline basis row of a periodic (closed) uniform knot vector at parameter u = m.
    Control indices wrap around modulo n.
    """
    cache = {}

    def basis(i, d):
        key = (i, d)
        if key in cache:
            return cache[key]
        if d == 0:
            value = 1.0 if i <= m < i + 1 else 0.0
        else:
            value = ((m - i) / float(d)) * basis(i, d - 1) \
                + ((i + d + 1 - m) / float(d)) * basis(i + 1, d - 1)
        cache[key] = value
        return value

    row = np.zeros(n, dtype=float)
    for i in range(m - degree, m + 1):
        row[i % n] += basis(i, degree)
    return row


def _nurbs_closed_control_points(P, degree=3):
    """Periodic interpolating uniform B-spline through a closed ring of points."""
    P = np.asarray(P, dtype=float)
    n = len(P)
    matrix = np.empty((n, n), dtype=float)
    for m in range(n):
        matrix[m] = _uniform_periodic_row(n, degree, m)
    ctrl = _solve_control_points(matrix, P)
    return ctrl, degree


def _de_boor_periodic(ctrl, degree, u, n):
    """de Boor evaluation of the periodic uniform B-spline at parameter u in [0, n)."""
    k = int(math.floor(u))
    if k < 0:
        k = 0
    if k >= n:
        k = n - 1
    d = [np.asarray(ctrl[(k - degree + j) % n], dtype=float) for j in range(degree + 1)]
    for r in range(1, degree + 1):
        denom = float(degree + 1 - r)
        for j in range(degree, r - 1, -1):
            alpha = (u - (k - degree + j)) / denom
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
    if max_spacing <= 0:
        return catmullRomSpline(P0, P1, P2, P3, tension, samples)
    coarse = catmullRomSpline(P0, P1, P2, P3, tension, 64)
    length = float(np.sum(np.hypot(*(coarse[1:] - coarse[:-1]).T)))
    count = min(MAX_VERTICES_PER_SEGMENT, max(2, int(np.ceil(length / max_spacing)) + 1))
    dense = catmullRomSpline(P0, P1, P2, P3, tension, min(20000, max(64, 4 * count)))
    return _resample(dense, count)


def _bezier_segment(P0, P1, P2, P3, tension, samples, max_spacing):
    """Cached Bezier segment (same contract as the Catmull-Rom segment)."""
    key = (float(P0[0]), float(P0[1]), float(P1[0]), float(P1[1]), float(P2[0]), float(P2[1]),
           float(P3[0]), float(P3[1]), float(tension), int(samples), float(max_spacing or 0))
    return _cached_bezier_segment(key).copy()


@lru_cache(maxsize=4096)
def _cached_bezier_segment(key):
    P0, P1, P2, P3 = (np.array(key[i:i + 2]) for i in (0, 2, 4, 6))
    tension, samples, max_spacing = key[8], key[9], key[10]
    if max_spacing <= 0:
        return bezierSegment(P0, P1, P2, P3, tension, samples)
    coarse = bezierSegment(P0, P1, P2, P3, tension, 64)
    length = float(np.sum(np.hypot(*(coarse[1:] - coarse[:-1]).T)))
    count = min(MAX_VERTICES_PER_SEGMENT, max(2, int(np.ceil(length / max_spacing)) + 1))
    dense = bezierSegment(P0, P1, P2, P3, tension, min(20000, max(64, 4 * count)))
    return _resample(dense, count)


@lru_cache(maxsize=128)
def _cached_nurbs_closed(points_key):
    P = np.asarray(points_key, dtype=float).reshape(-1, 2)
    ctrl, degree = _nurbs_closed_control_points(P, 3)
    return ctrl, degree


@lru_cache(maxsize=128)
def _cached_nurbs_open(points_key):
    P = np.asarray(points_key, dtype=float).reshape(-1, 2)
    ctrl, degree, knots, params = _nurbs_open_control_points(P)
    return ctrl, degree, tuple(knots), tuple(params)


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


def _qgis_nurbs_setup(ctrl, degree_hint=3):
    """QGIS Digitize-With-NURBS knot vector: uniform clamped, degree = min(hint, n-1), weights 1."""
    n = len(ctrl)
    degree = min(int(degree_hint), n - 1)
    if degree < 1:
        degree = 1
    knot_count = n + degree + 1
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

    def make_eval(a, b):
        def evaluate(count):
            count = max(2, int(count))
            us = np.linspace(a, b, count)
            pts = np.empty((count, 2), dtype=float)
            for j, u in enumerate(us):
                pts[j] = _qgis_nurbs_value(ctrl, degree, knots, float(u))
            return pts
        return evaluate

    result = []
    for i in range(pairs):
        a = float(i) / float(pairs)
        b = float(i + 1) / float(pairs)
        result.append(_sample_with_max_spacing(make_eval(a, b), samples, max_spacing))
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

    `algorithm` is one of ALGORITHMS ('catmull-rom' default, 'bezier', 'nurbs').
    """
    algorithm = normalize_algorithm(algorithm)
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
        return [_curve_segment(P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n], tension, samples, max_spacing)
                for i in range(n)]
    if n == 2:
        # straight segment: no need for intermediate vertices
        return [np.array([P[0], P[1]])]
    if algorithm == ALGORITHM_NURBS:
        return _interpolate_nurbs_qgis(P, samples, max_spacing, closed=False)
    ext = np.vstack([_phantom(P, True), P, _phantom(P, False)])
    if algorithm == ALGORITHM_BEZIER:
        return [_bezier_segment(ext[i], ext[i + 1], ext[i + 2], ext[i + 3], tension, samples, max_spacing)
                for i in range(n - 1)]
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


def _bezier_run_nodes(run_nodes, samples):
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
        h1, h2 = _bezier_arc_half((a.x, a.y), (b.x, b.y), (c.x, c.y), samples)
        segs.append(h1)
        segs.append(h2)
        i += 2
    if i + 1 < n:
        a, b = run_nodes[i], run_nodes[i + 1]
        segs.append(np.array([[a.x, a.y], [b.x, b.y]], dtype=float))
    return segs


def segments(nodes, tension, samples, closed=False, max_spacing=None,
             algorithm=DEFAULT_ALGORITHM):
    """
    List of segments (arrays of (x, y)), one per pair of consecutive nodes
    (plus the closing one when `closed`).

    `algorithm` is one of ALGORITHMS ('catmull-rom' default, 'bezier', 'nurbs').
    The original signature (nodes, tension, samples, closed, max_spacing) is preserved.
    """
    algorithm = normalize_algorithm(algorithm)
    n = len(nodes)
    if n < 2:
        return []

    if closed:
        breaks = [i for i in range(n) if nodes[i].cusp or nodes[i].trace
                  or (nodes[(i + 1) % n].trace)]
        if not breaks:
            if algorithm == ALGORITHM_BEZIER:
                return _bezier_run_nodes(list(nodes) + [nodes[0].clone()], samples)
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
            result.extend(_bezier_run_nodes(nodes[i:j + 1], samples))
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
