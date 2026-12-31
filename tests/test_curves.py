# -*- coding: utf-8 -*-
"""Offline tests for the CurveSelector curve engine (no QGIS needed).

Run with: python3 tests/test_curves.py
Requires only Python 3 and numpy (bundled with QGIS, used by the original engine).
"""
import importlib.util
import math
import os
import sys
import types
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPLINE_PATH = os.path.join(os.path.dirname(HERE), "curveselector", "spline.py")
OPERATIONS_PATH = os.path.join(os.path.dirname(HERE), "curveselector", "operations.py")

spec = importlib.util.spec_from_file_location("curveselector_spline", SPLINE_PATH)
spline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(spline)


def load_operations():
    """Load curveselector/operations.py without QGIS by stubbing import-time names."""
    try:
        from qgis.core import Qgis  # noqa: F401
    except ImportError:
        class _MessageLevel:
            Warning = 0

        class _Qgis:
            MessageLevel = _MessageLevel

        core = types.ModuleType("qgis.core")
        core.Qgis = _Qgis
        for name in ("QgsFeatureRequest", "QgsGeometry", "QgsLineString", "QgsMessageLog",
                     "QgsPoint", "QgsPointXY", "QgsProject", "QgsVectorLayer"):
            setattr(core, name, type(name, (), {}))
        qtcore = types.ModuleType("qgis.PyQt.QtCore")
        qtcore.QCoreApplication = type(
            "QCoreApplication", (), {"translate": staticmethod(lambda context, text: text)})
        sys.modules["qgis"] = types.ModuleType("qgis")
        sys.modules["qgis.core"] = core
        sys.modules["qgis.PyQt"] = types.ModuleType("qgis.PyQt")
        sys.modules["qgis.PyQt.QtCore"] = qtcore
    spec = importlib.util.spec_from_file_location("curveselector_operations", OPERATIONS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


operations = load_operations()


def polyline_area(points):
    """Absolute area enclosed by a closed list of (x, y) points."""
    area = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def max_spacing(points):
    return max((math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
                for i in range(len(points) - 1)), default=0.0)


class TestCommonContract(unittest.TestCase):
    PTS = [(0.0, 0.0), (10.0, 5.0), (20.0, 0.0), (30.0, 8.0)]

    def test_algorithms_listed(self):
        self.assertEqual(spline.ALGORITHMS, (
            "catmull-rom", "bezier", "nurbs",
            "akima", "arc3", "chaikin", "tcb", "pchip", "natural", "bspline", "clothoid"))
        self.assertEqual(spline.DEFAULT_ALGORITHM, "catmull-rom")

    def test_normalize_algorithm(self):
        self.assertEqual(spline.normalize_algorithm(None), "catmull-rom")
        self.assertEqual(spline.normalize_algorithm("catmull_rom"), "catmull-rom")
        self.assertEqual(spline.normalize_algorithm("Bézier"), "bezier")
        self.assertEqual(spline.normalize_algorithm("NURBS"), "nurbs")
        self.assertEqual(spline.normalize_algorithm("Akima"), "akima")
        self.assertEqual(spline.normalize_algorithm("3-point-arc"), "arc3")
        self.assertEqual(spline.normalize_algorithm("Chaikin"), "chaikin")
        self.assertEqual(spline.normalize_algorithm("Kochanek-Bartels"), "tcb")
        self.assertEqual(spline.normalize_algorithm("Monotone"), "pchip")
        self.assertEqual(spline.normalize_algorithm("natural_cubic"), "natural")
        self.assertEqual(spline.normalize_algorithm("B-spline"), "bspline")
        self.assertEqual(spline.normalize_algorithm("Euler-spiral"), "clothoid")
        with self.assertRaises(ValueError):
            spline.normalize_algorithm("nope")
        # Unknown values fall back to Catmull-Rom in the public entry points.
        fallback = spline.interpolate_run(self.PTS, 0.5, 12, algorithm="nope")
        catmull = spline.interpolate_run(self.PTS, 0.5, 12, algorithm="catmull-rom")
        for sa, sb in zip(fallback, catmull):
            np.testing.assert_allclose(sa, sb)

    def test_normalize_algorithm_all_aliases(self):
        for alg in spline.ALGORITHMS:
            self.assertEqual(spline.normalize_algorithm(alg), alg)
            self.assertEqual(spline.normalize_algorithm(alg.upper()), alg)
        for alias, canonical in spline._ALGORITHM_ALIASES.items():
            self.assertIn(canonical, spline.ALGORITHMS)
            self.assertEqual(spline.normalize_algorithm(alias), canonical)
        self.assertEqual(spline.normalize_algorithm("natural_cubic"), "natural")

    def test_default_matches_catmull_rom(self):
        for closed in (False, True):
            a = spline.interpolate_run(self.PTS, 0.5, 12, closed=closed)
            b = spline.interpolate_run(self.PTS, 0.5, 12, closed=closed, algorithm="catmull-rom")
            self.assertEqual(len(a), len(b))
            for sa, sb in zip(a, b):
                np.testing.assert_allclose(sa, sb)

    def test_segments_signature_and_nodes(self):
        nodes = [spline.Node(x, y) for x, y in self.PTS]
        for alg in spline.ALGORITHMS:
            segs = spline.segments(nodes, 0.5, 12, algorithm=alg)
            self.assertEqual(len(segs), len(self.PTS) - 1, alg)
            for seg in segs:
                if alg == "bezier":
                    # no drag = retained handles = straight segment (two points)
                    self.assertGreaterEqual(len(seg), 2, alg)
                else:
                    self.assertEqual(len(seg), 12, alg)
                self.assertTrue(np.all(np.isfinite(seg)), alg)
            joined = spline.join(segs)
            self.assertEqual(joined[0], self.PTS[0], alg)
            self.assertEqual(joined[-1], self.PTS[-1], alg)
            if alg not in ("nurbs", "chaikin", "bspline"):
                for p in self.PTS:
                    dist = min(math.hypot(x - p[0], y - p[1]) for x, y in joined)
                    self.assertLess(dist, 1e-6, (alg, p, dist))

    def test_two_points_straight(self):
        for alg in spline.ALGORITHMS:
            segs = spline.segments([spline.Node(0, 0), spline.Node(5, 5)], 0.5, 10, algorithm=alg)
            self.assertEqual(len(segs), 1, alg)
            self.assertEqual(len(segs[0]), 2, alg)
            np.testing.assert_allclose(segs[0], [[0, 0], [5, 5]])

    def test_trace_segment_kept(self):
        nodes = [spline.Node(0, 0), spline.Node(10, 0, trace=[(0, 0), (5, 2), (10, 0)]),
                 spline.Node(20, 0)]
        for alg in spline.ALGORITHMS:
            segs = spline.segments(nodes, 0.5, 10, algorithm=alg)
            self.assertEqual(len(segs), 2, alg)
            np.testing.assert_allclose(segs[0], [[0, 0], [5, 2], [10, 0]])
            self.assertEqual(len(segs[1]), 2, alg)
            np.testing.assert_allclose(segs[1], [[10, 0], [20, 0]])

    def test_cusp_breaks_run(self):
        nodes = [spline.Node(0, 0), spline.Node(10, 5), spline.Node(20, 0, cusp=True),
                 spline.Node(30, 5)]
        for alg in spline.ALGORITHMS:
            segs = spline.segments(nodes, 0.5, 12, algorithm=alg)
            self.assertEqual(len(segs), 3, alg)
            # the segment ending at the cusp node and the next one meet exactly at the cusp
            self.assertTrue(np.allclose(segs[1][-1], [20, 0]), alg)
            self.assertTrue(np.allclose(segs[2][0], [20, 0]), alg)

    def test_closed_ring(self):
        ring = [(0, 0), (10, 0), (10, 10), (0, 10)]
        nodes = [spline.Node(x, y) for x, y in ring]
        for alg in spline.ALGORITHMS:
            segs = spline.segments(nodes, 0.5, 12, closed=True, algorithm=alg)
            self.assertEqual(len(segs), 4, alg)
            joined = spline.join(segs)
            self.assertGreater(polyline_area(joined),
                               40.0 if alg in ("nurbs", "chaikin", "bspline") else 80.0, alg)
            if alg not in ("nurbs", "chaikin", "bspline"):
                for p in ring:
                    dist = min(math.hypot(x - p[0], y - p[1]) for x, y in joined)
                    self.assertLess(dist, 1e-6, (alg, p, dist))

    def test_regular_density_max_spacing(self):
        for alg in spline.ALGORITHMS:
            segs = spline.interpolate_run(self.PTS, 0.5, 12, max_spacing=1.0, algorithm=alg)
            joined = spline.join(segs)
            self.assertLessEqual(max_spacing(joined), 1.0, alg)
            self.assertGreater(len(joined), 30, alg)

    def test_duplicate_points_do_not_produce_nan(self):
        pts = [(0, 0), (10, 0), (10, 0), (20, 10)]
        for alg in spline.ALGORITHMS:
            segs = spline.interpolate_run(pts, 0.5, 10, algorithm=alg)
            for seg in segs:
                self.assertTrue(np.all(np.isfinite(seg)), alg)

    def test_join_and_sample_along(self):
        segs = [np.array([[0.0, 0.0], [5.0, 0.0]]), np.array([[5.0, 0.0], [10.0, 0.0]])]
        joined = spline.join(segs)
        self.assertEqual(joined, [(0.0, 0.0), (5.0, 0.0), (10.0, 0.0)])
        pts = spline.sample_along(joined, 2.5)
        self.assertEqual(len(pts), 5)
        self.assertEqual(pts[0], (0.0, 0.0))
        self.assertEqual(pts[-1], (10.0, 0.0))
        closed_pts = spline.sample_along([(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)], 10.0, closed=True)
        self.assertEqual(len(closed_pts), 4)


class TestBezier(unittest.TestCase):
    PTS = [(0.0, 0.0), (10.0, 5.0), (20.0, 0.0), (30.0, 8.0), (40.0, 0.0)]

    def test_passes_through_nodes_and_is_cubic(self):
        segs = spline.interpolate_run(self.PTS, 0.5, 17, algorithm="bezier")
        self.assertEqual(len(segs), len(self.PTS) - 1)
        for seg in segs:
            self.assertEqual(len(seg), 17)
        joined = spline.join(segs)
        for p in self.PTS:
            dist = min(math.hypot(x - p[0], y - p[1]) for x, y in joined)
            self.assertLess(dist, 1e-6, p)

    def test_tangent_continuity_at_smooth_node(self):
        segs = spline.interpolate_run(self.PTS, 0.5, 60, algorithm="bezier")
        for i in range(1, len(segs)):
            t_in = segs[i - 1][-1] - segs[i - 1][-2]
            t_out = segs[i][1] - segs[i][0]
            n_in = np.linalg.norm(t_in)
            n_out = np.linalg.norm(t_out)
            if n_in > 0 and n_out > 0:
                cosine = float(np.dot(t_in, t_out) / (n_in * n_out))
                self.assertGreater(cosine, 0.995, i)
            # continuous position at the joint
            np.testing.assert_allclose(segs[i - 1][-1], segs[i][0], atol=1e-12)

    def test_bezier_segment_control_points_from_cr_tangents(self):
        P0, P1, P2, P3 = [np.array(p, float) for p in [(0, 0), (1, 1), (2, 0), (3, 1)]]
        seg = spline.bezierSegment(P0, P1, P2, P3, 0.0, 100)
        np.testing.assert_allclose(seg[0], P1)
        np.testing.assert_allclose(seg[-1], P2)
        # uniform Catmull-Rom tangent: C1 = P1 + (P2 - P0) / 6
        expected_c1 = P1 + (P2 - P0) / 6.0
        expected_c2 = P2 - (P3 - P1) / 6.0
        mid = spline.cubicBezier(P1, expected_c1, expected_c2, P2, 100)
        np.testing.assert_allclose(seg, mid, atol=1e-9)

    def test_closed_bezier_ring(self):
        ring = [(0, 0), (10, 0), (10, 10), (0, 10)]
        segs = spline.interpolate_run(ring, 0.5, 15, closed=True, algorithm="bezier")
        self.assertEqual(len(segs), 4)
        joined = spline.join(segs)
        self.assertGreater(polyline_area(joined), 80.0)


class TestNurbs(unittest.TestCase):
    PTS = [(0.0, 0.0), (10.0, 5.0), (20.0, 0.0), (30.0, 8.0), (40.0, 0.0), (50.0, 5.0)]

    def test_open_control_point_curve(self):
        # QGIS-style NURBS: the clicked points are control points; the curve is clamped to the
        # first and last point and only attracted by the interior points.
        for n in range(3, len(self.PTS) + 1):
            pts = self.PTS[:n]
            segs = spline.interpolate_run(pts, 0.5, 19, algorithm="nurbs")
            self.assertEqual(len(segs), n - 1, n)
            for seg in segs:
                self.assertEqual(len(seg), 19, n)
                self.assertTrue(np.all(np.isfinite(seg)), n)
            joined = spline.join(segs)
            self.assertTrue(np.allclose(joined[0], pts[0]), n)
            self.assertTrue(np.allclose(joined[-1], pts[-1]), n)
            # an interior control point is NOT on the curve (approximating, not interpolating)
            if n >= 4:
                interior = pts[1]
                dist = min(math.hypot(x - interior[0], y - interior[1]) for x, y in joined)
                self.assertGreater(dist, 0.5, n)

    def test_closed_control_point_ring(self):
        ring = [(0, 0), (10, 0), (10, 10), (0, 10), (-5, 5)]
        segs = spline.interpolate_run(ring, 0.5, 16, closed=True, algorithm="nurbs")
        self.assertEqual(len(segs), len(ring))
        for seg in segs:
            self.assertEqual(len(seg), 16)
            self.assertTrue(np.all(np.isfinite(seg)))
        joined = spline.join(segs)
        self.assertTrue(np.allclose(joined[0], joined[-1]))
        self.assertGreater(polyline_area(joined), 50.0)

    def test_closed_ring_three_points(self):
        ring = [(0, 0), (10, 0), (5, 8)]
        segs = spline.interpolate_run(ring, 0.5, 12, closed=True, algorithm="nurbs")
        self.assertEqual(len(segs), 3)
        joined = spline.join(segs)
        self.assertTrue(np.allclose(joined[0], joined[-1]))
        self.assertGreater(polyline_area(joined), 8.0)

    def test_nurbs_max_spacing(self):
        segs = spline.interpolate_run(self.PTS, 0.5, 8, max_spacing=1.0, algorithm="nurbs")
        joined = spline.join(segs)
        self.assertLessEqual(max_spacing(joined), 1.0)

    def test_cusp_ring_rotates_with_breaks(self):
        ring = [(0, 0), (10, 0), (10, 10), (0, 10)]
        nodes = [spline.Node(x, y) for x, y in ring]
        nodes[2].cusp = True
        segs = spline.segments(nodes, 0.5, 12, closed=True, algorithm="nurbs")
        self.assertEqual(len(segs), 4)
        joined = spline.join(segs)
        self.assertGreater(polyline_area(joined), 40.0)
        self.assertTrue(np.all(np.isfinite(joined)))


class TestCatmullRom(unittest.TestCase):
    def test_catmull_rom_segment_endpoints_and_finite(self):
        P0, P1, P2, P3 = (0, 0), (1, 2), (3, 1), (4, 4)
        seg = spline.catmullRomSpline(P0, P1, P2, P3, 0.5, 20)
        np.testing.assert_allclose(seg[0], P1)
        np.testing.assert_allclose(seg[-1], P2)
        self.assertTrue(np.all(np.isfinite(seg)))

    def test_catmull_rom_coincident_points_linear(self):
        seg = spline.catmullRomSpline((1, 1), (1, 1), (1, 1), (1, 1), 0.5, 5)
        self.assertTrue(np.all(np.isfinite(seg)))

    def test_catmull_rom_max_spacing(self):
        pts = [(0, 0), (10, 5), (20, 0)]
        segs = spline.interpolate_run(pts, 0.5, 12, max_spacing=2.0, algorithm="catmull-rom")
        joined = spline.join(segs)
        self.assertLessEqual(max_spacing(joined), 2.0)


class TestBezierThreePointArc(unittest.TestCase):
    """Click-only Bezier, QGIS 'Digitize with Curve' 3-point style: start / through / end."""

    def test_arc_passes_through_middle_click(self):
        nodes = [spline.Node(0, 0), spline.Node(10, 6), spline.Node(20, 0)]
        segs = spline.segments(nodes, 0.5, 10, algorithm="bezier")
        self.assertEqual(len(segs), 2)
        joined = np.asarray(spline.join(segs))
        self.assertTrue(np.allclose(segs[0][0], (0, 0)))
        self.assertTrue(np.allclose(segs[-1][-1], (20, 0)))
        d = min(math.hypot(x - 10, y - 6) for x, y in joined)
        self.assertLess(d, 0.2)
        # it is a curve, not the straight chord
        self.assertGreater(float(joined[:, 1].max()), 1.0)

    def test_two_points_straight(self):
        segs = spline.segments([spline.Node(0, 0), spline.Node(5, 5)], 0.5, 10, algorithm="bezier")
        self.assertEqual(len(segs), 1)
        np.testing.assert_allclose(np.vstack(segs), [[0, 0], [5, 5]])

    def test_fourth_point_straight_tail(self):
        nodes = [spline.Node(0, 0), spline.Node(10, 6), spline.Node(20, 0), spline.Node(30, 4)]
        segs = spline.segments(nodes, 0.5, 10, algorithm="bezier")
        self.assertEqual(len(segs), 3)
        np.testing.assert_allclose(segs[2], [[20, 0], [30, 4]])

    def test_closed_ring(self):
        nodes = [spline.Node(0, 0), spline.Node(10, 6), spline.Node(20, 0), spline.Node(10, -6)]
        segs = spline.segments(nodes, 0.5, 8, closed=True, algorithm="bezier")
        self.assertEqual(len(segs), 4)
        joined = spline.join(segs)
        self.assertTrue(np.allclose(joined[0], joined[-1]))
        self.assertGreater(polyline_area(joined), 20.0)

    def test_max_spacing_on_arc_halves_and_tail(self):
        nodes = [spline.Node(0, 0), spline.Node(100, 80), spline.Node(200, 0),
                 spline.Node(330, 4)]
        segs = spline.segments(nodes, 0.5, 10, max_spacing=15.0, algorithm="bezier")
        self.assertEqual(len(segs), 3)
        for seg in segs:
            self.assertGreaterEqual(len(seg), 2)
            self.assertLessEqual(max_spacing(seg), 15.0)
        joined = np.asarray(spline.join(segs))
        self.assertLessEqual(max_spacing(joined), 15.0)
        np.testing.assert_allclose(joined[0], (0, 0))
        np.testing.assert_allclose(joined[-1], (330, 4))
        np.testing.assert_allclose(segs[0][-1], (100, 80))
        # straight tail stays on the chord, just with intermediate vertices added
        tail = segs[2]
        np.testing.assert_allclose(tail[0], (200, 0))
        np.testing.assert_allclose(tail[-1], (330, 4))
        cross = ((tail[:, 0] - 200.0) * 4.0 - tail[:, 1] * 130.0)
        self.assertLess(float(np.max(np.abs(cross))), 1e-6)
        # max_spacing=None keeps the original un-densified behaviour
        plain = spline.segments(nodes, 0.5, 10, algorithm="bezier")
        self.assertEqual([len(s) for s in plain], [10, 10, 2])

    def test_max_spacing_on_closed_ring(self):
        ring = [spline.Node(0, 0), spline.Node(100, 60), spline.Node(200, 0),
                spline.Node(100, -60)]
        segs = spline.segments(ring, 0.5, 8, closed=True, max_spacing=15.0,
                               algorithm="bezier")
        self.assertEqual(len(segs), 4)
        for seg in segs:
            self.assertLessEqual(max_spacing(seg), 15.0)
        joined = spline.join(segs)
        self.assertLessEqual(max_spacing(joined), 15.0)
        self.assertTrue(np.allclose(joined[0], joined[-1]))


class TestAddedAlgorithms(unittest.TestCase):
    """The eight added algorithms: finite, segment count, ends, rings, contrast."""

    OPEN = [(0.0, 0.0), (10.0, 8.0), (20.0, -2.0), (30.0, 10.0), (40.0, 0.0)]
    RING = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (-5.0, 5.0)]
    APPROX = ("chaikin", "bspline")

    def check_algorithm(self, alg):
        nodes = [spline.Node(x, y) for x, y in self.OPEN]
        segs = spline.segments(nodes, 0.5, 12, algorithm=alg)
        self.assertEqual(len(segs), len(self.OPEN) - 1, alg)
        for seg in segs:
            self.assertGreaterEqual(len(seg), 2, alg)
            self.assertTrue(np.all(np.isfinite(seg)), alg)
        joined = np.asarray(spline.join(segs))
        np.testing.assert_allclose(joined[0], self.OPEN[0], atol=1e-9)
        np.testing.assert_allclose(joined[-1], self.OPEN[-1], atol=1e-9)
        if alg not in self.APPROX:
            for p in self.OPEN:
                dist = min(math.hypot(x - p[0], y - p[1]) for x, y in joined)
                self.assertLess(dist, 1e-6, (alg, p, dist))

        ring_nodes = [spline.Node(x, y) for x, y in self.RING]
        rsegs = spline.segments(ring_nodes, 0.5, 12, closed=True, algorithm=alg)
        self.assertEqual(len(rsegs), len(self.RING), alg)
        for seg in rsegs:
            self.assertTrue(np.all(np.isfinite(seg)), alg)
        rjoined = np.asarray(spline.join(rsegs))
        np.testing.assert_allclose(rjoined[0], rjoined[-1], atol=1e-9)
        self.assertGreater(polyline_area(rjoined), 1.0, alg)
        if alg not in self.APPROX:
            for p in self.RING:
                dist = min(math.hypot(x - p[0], y - p[1]) for x, y in rjoined)
                self.assertLess(dist, 1e-6, (alg, p, dist))

        cr_segs = spline.segments([spline.Node(x, y) for x, y in self.OPEN],
                                  0.5, 12, algorithm="catmull-rom")
        cr_joined = np.asarray(spline.join(cr_segs))
        if len(joined) == len(cr_joined):
            diff = float(np.max(np.hypot(*(joined - cr_joined).T)))
        else:
            diff = max(min(math.hypot(a[0] - b[0], a[1] - b[1]) for b in cr_joined)
                       for a in joined)
        self.assertGreater(diff, 0.1, alg)

    def test_akima(self):
        self.check_algorithm("akima")

    def test_arc3(self):
        self.check_algorithm("arc3")
        # Collinear clicks fall back to straight segments.
        col = [spline.Node(0, 0), spline.Node(5, 5), spline.Node(10, 10)]
        segs = spline.segments(col, 0.5, 10, algorithm="arc3")
        self.assertEqual(len(segs), 2)
        for seg in segs:
            self.assertTrue(np.allclose(seg[:, 1], seg[:, 0]))

    def test_chaikin(self):
        self.check_algorithm("chaikin")

    def test_tcb(self):
        self.check_algorithm("tcb")

    def test_pchip(self):
        self.check_algorithm("pchip")

    def test_natural(self):
        self.check_algorithm("natural")

    def test_bspline(self):
        self.check_algorithm("bspline")

    def test_clothoid(self):
        self.check_algorithm("clothoid")


class TestPolygonClosedCapture(unittest.TestCase):
    """Polygon / Fill Ring capture: the closing segment (last node -> first node) is a curve."""

    RING = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    APPROX = ("nurbs", "chaikin", "bspline")

    def nodes(self):
        return [spline.Node(x, y) for x, y in self.RING]

    def test_closed_join_square_first_equals_last(self):
        segs = spline.segments(self.nodes(), 0.5, 12, closed=True)
        self.assertEqual(len(segs), 4)
        joined = spline.join(segs)
        self.assertEqual(joined[0], joined[-1])

    def test_closing_segment_is_curved(self):
        segs = spline.segments(self.nodes(), 0.5, 12, closed=True, algorithm="catmull-rom")
        closing = segs[-1]
        np.testing.assert_allclose(closing[0], self.RING[-1])
        np.testing.assert_allclose(closing[-1], self.RING[0])
        mid = closing[len(closing) // 2]
        chord_mid = ((self.RING[-1][0] + self.RING[0][0]) / 2.0,
                     (self.RING[-1][1] + self.RING[0][1]) / 2.0)
        deviation = math.hypot(mid[0] - chord_mid[0], mid[1] - chord_mid[1])
        self.assertGreater(deviation, 1e-3)

    def test_all_algorithms_closed_join_first_equals_last(self):
        for alg in spline.ALGORITHMS:
            with self.subTest(algorithm=alg):
                segs = spline.segments(self.nodes(), 0.5, 12, closed=True, algorithm=alg)
                self.assertEqual(len(segs), len(self.RING))
                joined = spline.join(segs)
                self.assertTrue(np.all(np.isfinite(joined)))
                self.assertEqual(joined[0], joined[-1])

    def test_closing_segment_matches_full_closed_all_algorithms(self):
        """closing_segment() gives exactly the last segment of the full closed computation."""
        ring = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (-5.0, 5.0)]
        nodes = [spline.Node(x, y) for x, y in ring]
        for alg in spline.ALGORITHMS:
            for max_spacing in (None, 3.0):
                with self.subTest(algorithm=alg, max_spacing=max_spacing):
                    full = spline.segments(nodes, 0.5, 12, closed=True,
                                           max_spacing=max_spacing, algorithm=alg)
                    closing = spline.closing_segment(nodes, 0.5, 12,
                                                     max_spacing=max_spacing, algorithm=alg)
                    self.assertEqual(closing.shape, full[-1].shape)
                    np.testing.assert_allclose(closing, full[-1], rtol=0, atol=0)

    def test_closing_segment_with_cusp_matches_full_closed(self):
        nodes = self.nodes()
        nodes[2].cusp = True
        for alg in spline.ALGORITHMS:
            with self.subTest(algorithm=alg):
                full = spline.segments(nodes, 0.5, 12, closed=True, algorithm=alg)
                closing = spline.closing_segment(nodes, 0.5, 12, algorithm=alg)
                np.testing.assert_allclose(closing, full[-1], rtol=0, atol=0)

    def test_preview_closing_segment_curved_all_algorithms(self):
        """Drawing preview (3 clicked nodes + cursor): preview_parts (used by the map tool)
        joins the closed-spline closing segment after the cursor preview."""
        clicked = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        cursor = (0.0, 10.0)
        preview = [spline.Node(x, y) for x, y in clicked + [cursor]]
        for alg in spline.ALGORITHMS:
            with self.subTest(algorithm=alg):
                open_segs = spline.segments(preview, 0.5, 12, algorithm=alg)
                closed = spline.segments(preview, 0.5, 12, closed=True, algorithm=alg)
                solid, temp = spline.preview_parts(preview, len(clicked), 0.5, 12,
                                                   polygon=True, algorithm=alg)
                self.assertEqual(solid, spline.join(open_segs[:2]))
                self.assertEqual(len(closed), len(preview))
                self.assertEqual(temp, spline.join([spline.join(open_segs[2:]), closed[-1]]))
                self.assertTrue(np.all(np.isfinite(temp)))
                if alg not in self.APPROX:
                    self.assertTrue(np.allclose(closed[-1][0], cursor))
                    self.assertTrue(np.allclose(closed[-1][-1], clicked[0]))
                    self.assertTrue(np.allclose(temp[0], clicked[-1]))
                    self.assertAlmostEqual(temp[-1][0], clicked[0][0])
                    self.assertAlmostEqual(temp[-1][1], clicked[0][1])
                    # no duplicate cursor joint where temp and closing meet
                    self.assertEqual(sum(1 for p in temp
                                         if math.hypot(p[0] - cursor[0], p[1] - cursor[1]) < 1e-9), 1)
                # cursor == last click: empty temp -> closing alone is the preview
                closed_only = [spline.Node(x, y) for x, y in clicked]
                expected_closed = spline.segments(closed_only, 0.5, 12, closed=True, algorithm=alg)
                _, temp_only = spline.preview_parts(closed_only, len(clicked), 0.5, 12,
                                                    polygon=True, algorithm=alg)
                self.assertEqual(len(expected_closed), len(clicked))
                self.assertEqual(temp_only, spline.join([[], expected_closed[-1]]))
                self.assertTrue(np.all(np.isfinite(temp_only)))


class TestReshapeTransferHelpers(unittest.TestCase):
    """Pure helpers of the topological reshape area transfer (no QGIS needed)."""

    class FakeGeometry:
        def __init__(self, area=0.0, empty=True, difference_result=None):
            self.area_value = area
            self.empty = empty
            self.difference_result = difference_result

        def difference(self, other):
            return self.difference_result if self.difference_result is not None else FakeGeometry()

        def area(self):
            return self.area_value

        def isEmpty(self):
            return self.empty

    def test_reshape_area_changed(self):
        self.assertFalse(operations.reshape_area_changed(10.0, 10.0))
        self.assertFalse(operations.reshape_area_changed(10.0, 10.0 + 1e-10))
        self.assertFalse(operations.reshape_area_changed(10.0, None))
        self.assertTrue(operations.reshape_area_changed(10.0, 10.001))
        self.assertTrue(operations.reshape_area_changed(10.0, 9.5))

    def test_reshape_transfer_delta_give(self):
        lost = self.FakeGeometry(area=4.0, empty=False)
        old = self.FakeGeometry(difference_result=lost)
        new = self.FakeGeometry()
        delta, mode = operations.reshape_transfer_delta(old, new)
        self.assertIs(delta, lost)
        self.assertEqual(mode, "give")

    def test_reshape_transfer_delta_take(self):
        gained = self.FakeGeometry(area=2.5, empty=False)
        old = self.FakeGeometry(difference_result=self.FakeGeometry(area=0.0, empty=True))
        new = self.FakeGeometry(difference_result=gained)
        delta, mode = operations.reshape_transfer_delta(old, new)
        self.assertIs(delta, gained)
        self.assertEqual(mode, "take")

    def test_reshape_transfer_delta_none(self):
        old = self.FakeGeometry(difference_result=self.FakeGeometry(area=0.0, empty=True))
        new = self.FakeGeometry(difference_result=self.FakeGeometry(area=3.0, empty=False))
        gained = self.FakeGeometry(area=0.0, empty=True)
        new.difference_result = gained
        self.assertEqual(operations.reshape_transfer_delta(old, new), (None, None))
        # A difference geometry with positive area but reported empty is ignored too.
        old.difference_result = self.FakeGeometry(area=5.0, empty=True)
        gained.empty = False
        gained.area_value = 0.0
        self.assertEqual(operations.reshape_transfer_delta(old, new), (None, None))

    def test_reshape_candidate_key_ranking(self):
        key = operations.reshape_candidate_key
        self.assertEqual(key(5.0, 2.0, 10.0, True), (1, (5.0, 2.0, 10.0)))
        self.assertEqual(key(5.0, 2.0, 10.0, False), (0, (5.0, 2.0, 10.0)))
        # Both-endpoint anchor wins over a larger overlap elsewhere.
        self.assertGreater(key(1.0, 0.0, 1.0, True), key(100.0, 100.0, 1000.0, False))
        # Within the same anchor class: overlap area, then shared boundary, then own area.
        self.assertGreater(key(5.0, 0.0, 1.0, False), key(4.0, 100.0, 1000.0, False))
        self.assertGreater(key(5.0, 2.0, 1.0, False), key(5.0, 1.0, 1000.0, False))
        self.assertGreater(key(5.0, 2.0, 10.0, False), key(5.0, 2.0, 5.0, False))

    def test_reshape_candidate_key_checks(self):
        class FakeBox:
            def __init__(self, hit):
                self.hit = hit

            def intersects(self, other):
                return self.hit

        class FakeIntersection:
            def __init__(self, area, length=1.0, empty=False):
                self.area_value = area
                self.length_value = length
                self.empty = empty

            def area(self):
                return self.area_value

            def length(self):
                return self.length_value

            def isEmpty(self):
                return self.empty

        class FakePolygon:
            def __init__(self, box_hit=True, crosses=True, inter=None, own_area=10.0):
                self.box_hit = box_hit
                self.crosses = crosses
                self.inter = inter
                self.own_area = own_area

            def boundingBox(self):
                return FakeBox(self.box_hit)

            def intersects(self, delta):
                return self.crosses

            def intersection(self, delta):
                return self.inter

            def area(self):
                return self.own_area

        mixin = operations.OperationsMixin()
        delta, box = object(), object()
        # bbox miss, no intersection, empty intersection
        self.assertIsNone(mixin._reshapeCandidateKey(FakePolygon(box_hit=False), delta, box, 5.0, "give", False))
        self.assertIsNone(mixin._reshapeCandidateKey(FakePolygon(crosses=False), delta, box, 5.0, "give", False))
        self.assertIsNone(mixin._reshapeCandidateKey(
            FakePolygon(inter=FakeIntersection(1.0, empty=True)), delta, box, 5.0, "give", False))
        # a covering polygon is ignored when giving, but kept when taking
        cover = FakePolygon(inter=FakeIntersection(5.0))
        self.assertIsNone(mixin._reshapeCandidateKey(cover, delta, box, 5.0, "give", False))
        self.assertEqual(mixin._reshapeCandidateKey(cover, delta, box, 5.0, "take", True),
                         (1, (5.0, 1.0, 10.0)))
        # take mode does not require an intersection with the delta
        partial = FakePolygon(crosses=False, inter=FakeIntersection(2.0, 3.0))
        self.assertEqual(mixin._reshapeCandidateKey(partial, delta, box, 5.0, "take", False),
                         (0, (2.0, 3.0, 10.0)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
