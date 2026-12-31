# ---------------------------------------------------------------------------
# CurveSelector - QGIS plugin
# Feature operations of the map tool (ring, fill ring, reshape, split).
#
# Copyright (C) 2026 Sébastien Poudroux / Kheper 3D
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
# ---------------------------------------------------------------------------
from qgis.core import (
    Qgis,
    QgsFeatureRequest,
    QgsGeometry,
    QgsLineString,
    QgsMessageLog,
    QgsPoint,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication

PLUGIN_NAME = "CurveSelector"


def tr(message):
    return QCoreApplication.translate("CurveSelector", message)


def logError(message, level=Qgis.MessageLevel.Warning):
    """Record an unexpected failure in the QGIS log panel even outside debug mode."""
    QgsMessageLog.logMessage(f"CurveSelector: {message}", PLUGIN_NAME, level)


def reshape_area_changed(old_area, new_area):
    """True when the reshape really changed a feature area (not only its vertices)."""
    return new_area is not None and abs(old_area - new_area) > 1e-9


def reshape_transfer_delta(old, new):
    """(delta, mode) of a reshaped feature: ('give', lost area) or ('take', gained area)."""
    lost = old.difference(new)
    if not lost.isEmpty() and lost.area() > 0:
        return lost, "give"
    gained = new.difference(old)
    if gained.isEmpty() or gained.area() <= 0:
        return None, None
    return gained, "take"


def reshape_candidate_key(overlap_area, overlap_length, own_area, is_anchor):
    """Ranking key of a transfer candidate: both-endpoint anchor first, then overlap, boundary, area."""
    return (1 if is_anchor else 0, (overlap_area, overlap_length, own_area))


class OperationsMixin:
    """Ring, reshape, split and topological editing operations of CurveSelectorTool."""

    def _nodeTopologicalPoints(self, layer):
        """Add the clicked nodes of the current capture (not the sampled spline vertices) as topological
        points, like the native digitizing tools. Dense spline vertices made this very slow."""
        try:
            raw = [QgsPointXY(n.x, n.y) for n in self.nodes]
            if not raw:
                return
            xform = self._layerTransform(layer)
            if not xform.isShortCircuited():
                raw = [xform.transform(point) for point in raw]
        except Exception as exc:
            logError(f"_nodeTopologicalPoints failed: {exc}")
            return
        self._topologicalPoints(QgsGeometry.fromMultiPointXY(raw))

    @staticmethod
    def _editableSpatialLayers(exclude=None):
        """Editable valid spatial vector layers of the project (optionally excluding one)."""
        layers = []
        for other in QgsProject.instance().mapLayers().values():
            if other is exclude or not isinstance(other, QgsVectorLayer):
                continue
            if not other.isValid() or not other.isSpatial() or not other.isEditable():
                continue
            layers.append(other)
        return layers

    def _topologicalPoints(self, geometry):
        """Mirror the native topological editing: add the vertices of the new geometry to the
        shared edges of every editable spatial layer when topological editing is enabled."""
        try:
            if geometry is None or geometry.isEmpty() or not QgsProject.instance().topologicalEditing():
                return
            for other in self._editableSpatialLayers():
                try:
                    other.addTopologicalPoints(geometry)
                except Exception as exc:
                    logError(f"_topologicalPoints: addTopologicalPoints failed on {other.id()}: {exc}")
        except Exception as exc:
            logError(f"_topologicalPoints failed: {exc}")

    def _addRing(self, layer, ring):
        features = self._candidates(layer, ring)
        if not features:
            self._warn(tr("링이 어떤 피처와도 교차하지 않습니다 (The ring does not intersect any feature)."))
            return False
        layer.beginEditCommand(tr("CurveSelector : 구멍 추가됨 (Hole added)"))
        deleted = 0
        for feature in features:
            new_geometry = feature.geometry().difference(ring)
            if new_geometry.isEmpty():
                # A ring covering a feature entirely removes it. _fillRing deliberately keeps
                # such features: its newly added fill polygon is the feature being created.
                if layer.deleteFeature(feature.id()):
                    deleted += 1
                else:
                    logError(f"_addRing: deleteFeature failed for feature {feature.id()}")
            else:
                new_geometry = self._coerce(new_geometry, layer)
                if new_geometry is not None:
                    layer.changeGeometry(feature.id(), new_geometry)
                else:
                    logError(f"_addRing: _coerce returned None for feature {feature.id()}")
        layer.endEditCommand()
        self._nodeTopologicalPoints(layer)
        if deleted:
            self._info(tr("{0}개 피처가 링에 완전히 덮여 삭제되었습니다 "
                          "({0} feature(s) entirely covered by the ring have been deleted).").format(deleted), 5)
        return True

    def _fillRing(self, layer, geometry):
        ok, new_feature = self._addFeature(layer, geometry)
        if not ok:
            return False
        cutter = new_feature.geometry() if new_feature is not None and new_feature.hasGeometry() else geometry
        self._nodeTopologicalPoints(layer)
        request = QgsFeatureRequest().setFilterRect(cutter.boundingBox())
        others = [f for f in layer.getFeatures(request)
                  if (new_feature is None or f.id() != new_feature.id())
                  and f.hasGeometry() and f.geometry().intersects(cutter)]
        if others:
            layer.beginEditCommand(tr("CurveSelector : 구멍 채우기 적용됨 (Fill Hole added)"))
            for feature in others:
                new_geometry = feature.geometry().difference(cutter)
                if new_geometry.isEmpty():
                    # Deliberate asymmetry with _addRing: the fill ring only cuts features that
                    # keep a remaining part; one entirely inside the new fill is left untouched.
                    continue
                new_geometry = self._coerce(new_geometry, layer)
                if new_geometry is not None:
                    layer.changeGeometry(feature.id(), new_geometry)
                else:
                    logError(f"_fillRing: _coerce returned None for feature {feature.id()}")
            layer.endEditCommand()
        return True

    def _lineOf(self, geometry):
        if geometry.isMultipart():
            lines = geometry.asMultiPolyline()
            points = lines[0] if lines else []
        else:
            points = geometry.asPolyline()
        return [QgsPointXY(p) for p in points]

    def _noFeatureMessage(self, title, layer):
        if layer.selectedFeatureCount():
            text = tr("피처가 선택되어 있어 선택된 피처에만 적용합니다. 모든 피처에 적용하려면 선택을 해제하세요 "
                      "(Features are selected: the operation only applies to them. "
                      "Unselect the features to apply it to all of them).")
        else:
            text = tr("선이 어떤 피처와도 교차하지 않습니다 (The line does not intersect any feature).")
        self._bar().pushMessage(title, text, level=Qgis.MessageLevel.Warning, duration=5)


    def _transferReshapedArea(self, layer, before, after, points=None):
        """Topological reshape: merge the area cut off by a reshape into the adjacent editable polygon.
        If the reshape line starts and ends inside the same polygon feature, the cut-off area goes to
        that feature (its attributes); otherwise the largest overlap/shared boundary decides.
        Overlay/container polygons that merely cover the strip are ignored."""
        if layer.geometryType() != Qgis.GeometryType.Polygon or not before:
            return
        anchor_ids = self._reshapeAnchorIds(layer, points)
        # only an area change means the reshape really modified this feature (reshapeGeometry can
        # return Success for neighbours whose geometry stays practically the same)
        changed = [fid for fid, old in before.items()
                   if after.get(fid) is not None
                   and reshape_area_changed(old.area(), after[fid].area())]
        if not changed:
            return
        for fid in changed:
            delta, mode = reshape_transfer_delta(before[fid], after[fid])
            if delta is None:
                continue
            best = self._reshapeTransferNeighbour(layer, fid, delta, mode, anchor_ids)
            if best is not None:
                self._applyReshapeTransfer(layer, best, delta, mode)

    def _reshapeAnchorIds(self, layer, points):
        """Feature ids of the polygons containing both ends of the reshape line."""
        anchor_ids = set()
        if points is None or len(points) < 2:
            return anchor_ids
        try:
            endpoint_sets = []
            for pt in (points[0], points[-1]):
                pg = QgsGeometry.fromPointXY(QgsPointXY(pt))
                req = QgsFeatureRequest().setNoAttributes().setFilterRect(pg.boundingBox())
                ids = set()
                for cand in layer.getFeatures(req):
                    if cand.hasGeometry() and cand.geometry().contains(pg):
                        ids.add(cand.id())
                endpoint_sets.append(ids)
            anchor_ids = endpoint_sets[0] & endpoint_sets[1]
        except Exception as exc:
            logError(f"_transferReshapedArea: anchor lookup failed: {exc}")
            anchor_ids = set()
        return anchor_ids

    def _reshapeTransferNeighbour(self, layer, fid, delta, mode, anchor_ids):
        """Adjacent polygon that should receive (give) or give back (take) the reshaped delta."""
        delta_box = delta.boundingBox()
        delta_area = delta.area()
        request = QgsFeatureRequest().setFilterRect(delta_box).setNoAttributes()
        best = None
        best_key = None
        for neighbour in layer.getFeatures(request):
            if neighbour.id() == fid or not neighbour.hasGeometry():
                continue
            key = self._reshapeCandidateKey(neighbour.geometry(), delta, delta_box, delta_area,
                                            mode, neighbour.id() in anchor_ids)
            if key is not None and (best_key is None or key > best_key):
                best_key = key
                best = neighbour
        if best is None or (best_key[1][0] <= 0 and best_key[1][1] <= 0):
            return None
        return best

    def _reshapeCandidateKey(self, geometry, delta, delta_box, delta_area, mode, is_anchor):
        """Candidate key of one neighbour, or None when it cannot receive the delta."""
        if not geometry.boundingBox().intersects(delta_box):
            return None
        if mode == 'give' and not geometry.intersects(delta):
            return None
        inter = geometry.intersection(delta)
        if inter is None or inter.isEmpty():
            return None
        if mode == 'give' and inter.area() >= delta_area * 0.999:
            # a polygon that simply covers the strip (e.g. a map-sheet index layer) is not a neighbour
            return None
        return reshape_candidate_key(inter.area(), inter.length(), geometry.area(), is_anchor)

    def _applyReshapeTransfer(self, layer, best, delta, mode):
        """Give the delta to the neighbour polygon or take it back from it."""
        nb = QgsGeometry(best.geometry())
        result = nb.combine(delta) if mode == 'give' else nb.difference(delta)
        if result.isEmpty():
            return
        result = self._coerce(result, layer)
        if result is not None:
            layer.changeGeometry(best.id(), result)

    def _lineEndsInside(self, polygon, points):
        """True when the reshape line starts and ends inside the polygon (QGIS reshape rejects these)."""
        try:
            if len(points) < 3 or polygon.isEmpty():
                return False
            a = QgsGeometry.fromPointXY(QgsPointXY(points[0]))
            b = QgsGeometry.fromPointXY(QgsPointXY(points[-1]))
            return polygon.contains(a) and polygon.contains(b)
        except Exception as exc:
            logError(f"_lineEndsInside failed: {exc}")
            return False

    def _loopUnion(self, polygon, points):
        """Fallback reshape for a line drawn inside->inside: close the line into a ring and union it
        with the polygon, which expands the polygon over the area enclosed by the drawn line."""
        try:
            ring = [QgsPointXY(p) for p in points]
            loop = QgsGeometry.fromPolygonXY([ring])
            if loop is None or loop.isEmpty():
                return None
            if not loop.isGeosValid():
                loop = loop.makeValid()
                if loop is None or loop.isEmpty():
                    return None
            merged = QgsGeometry(polygon).combine(loop)
            if merged is None or merged.isEmpty():
                return None
            return merged
        except Exception as exc:
            logError(f"_loopUnion failed: {exc}")
            return None

    def _reshape(self, layer, line):
        points = self._lineOf(line)
        if len(points) < 2:
            return False
        reshape_line = QgsLineString([QgsPoint(p) for p in points])
        features = self._candidates(layer, line)
        if not features:
            self._noFeatureMessage(tr("리셰이프된 피처 없음 (No feature reshaped)"), layer)
            return False
        layer.beginEditCommand(tr("CurveSelector : 리셰이프 적용됨 (Reshape added)"))
        reshaped = 0
        polygon_layer = layer.geometryType() == Qgis.GeometryType.Polygon
        before = {}
        after = {}
        for feature in features:
            old_geometry = QgsGeometry(feature.geometry())
            geometry = QgsGeometry(old_geometry)
            loop_used = False
            if geometry.reshapeGeometry(reshape_line) != Qgis.GeometryOperationResult.Success:
                # QGIS reshapeGeometry needs both ends of the line outside the polygon. A line drawn
                # from inside the polygon (and back inside) is a valid reshape intention too: close
                # the drawn line to a ring and union it, so the polygon expands over the drawn area.
                if polygon_layer and self._lineEndsInside(old_geometry, points):
                    alt = self._loopUnion(old_geometry, points)
                    if alt is None:
                        continue
                    geometry = alt
                    loop_used = True
                else:
                    continue
            if polygon_layer and not loop_used:
                # Only the gained area can newly collide with an avoid-intersection blocker: a
                # shrinking reshape has nothing new to cut, and querying blockers for the full
                # reshaped geometry pulled in thousands of features on dense layers.
                gained = geometry.difference(old_geometry)
                if not gained.isEmpty() and gained.area() > 0:
                    block = self._avoidBlockers(layer, gained.boundingBox())
                    geometry = self._avoidIntersections(geometry, layer, feature.id(), block, clip=gained)
                    if geometry.isEmpty():
                        continue
            geometry = self._coerce(geometry, layer)
            if geometry is not None and layer.changeGeometry(feature.id(), geometry):
                reshaped += 1
                before[feature.id()] = old_geometry
                after[feature.id()] = QgsGeometry(geometry)
        if reshaped:
            layer.endEditCommand()
            if QgsProject.instance().topologicalEditing():
                # topological reshape: hand the cut-off area to the touching neighbour and take back
                # any area that was taken from a neighbour, so shared boundaries stay gap-free
                try:
                    self._transferReshapedArea(layer, before, after, points)
                except Exception as exc:
                    logError(f"_transferReshapedArea failed: {exc}")
                    self._warn(tr("위상 리셰이프 면적 이관에 실패했습니다: {0} "
                                  "(Topological reshape transfer failed: {0})").format(exc))
                self._nodeTopologicalPoints(layer)
            return True
        layer.destroyEditCommand()
        self._bar().pushMessage(tr("리셰이프된 피처 없음 (No feature reshaped)"),
                                tr("리셰이프 선은 피처 경계를 최소 두 번 지나야 합니다(또는 선 위에서 시작/끝나야 함) "
                                   "(The reshape line must cross the feature boundary at least twice "
                                   "(or start/end on a line))."), level=Qgis.MessageLevel.Warning, duration=5)
        return False

    def _splitFeatures(self, layer, curve, points, topological):
        """Run the layer split, with the older two-argument signature fallback."""
        try:
            return layer.splitFeatures(curve, False, topological)
        except (TypeError, ValueError):
            return layer.splitFeatures(points, topological), []

    def _addSplitTopologyPoints(self, layer, points):
        """Add the split topology points to the layer and to every other editable spatial layer."""
        others = self._editableSpatialLayers(exclude=layer)
        for point in points:
            layer.addTopologicalPoints(point)
            for other in others:
                try:
                    other.addTopologicalPoints(point)
                except Exception as exc:
                    logError(f"_split: addTopologicalPoints failed on {other.id()}: {exc}")

    def _warnSplitFailure(self, result):
        reasons = {
            Qgis.GeometryOperationResult.NothingHappened:
                tr("선이 피처를 완전히 가로질러야 합니다 (The line must cross the features completely)."),
            Qgis.GeometryOperationResult.InvalidBaseGeometry:
                tr("형상이 잘못되었습니다. 분할하기 전에 고쳐 주세요 "
                   "(A geometry is invalid. Please fix it before trying to split it)."),
            Qgis.GeometryOperationResult.GeometryEngineError:
                tr("지오메트리 엔진 오류 (Geometry engine error)."),
        }
        self._bar().pushMessage(tr("분할된 피처 없음 (No feature split)"), reasons.get(result, str(result)),
                                level=Qgis.MessageLevel.Warning, duration=5)

    def _split(self, layer, line):
        points = self._lineOf(line)
        if len(points) < 2:
            return False
        features = self._candidates(layer, line)
        if not features:
            self._noFeatureMessage(tr("분할된 피처 없음 (No feature split)"), layer)
            return False
        invalid = [f for f in features if not f.geometry().isGeosValid()]
        if invalid:
            ids = ", ".join(str(f.id()) for f in invalid)
            self._bar().pushMessage(tr("분할된 피처 없음 (No feature split)"),
                                    tr("피처의 형상이 잘못되었습니다: {0}. 분할하기 전에 고쳐 주세요 "
                                       "(The geometry of the feature(s) {0} is invalid. "
                                       "Please fix it before trying to split it).").format(ids),
                                    level=Qgis.MessageLevel.Warning, duration=8)
            self.canvas.flashGeometries([f.geometry() for f in invalid], layer.crs())
            return False

        layer.beginEditCommand(tr("CurveSelector : 분할 적용됨 (Split added)"))
        result = None
        ended = False
        try:
            topological = QgsProject.instance().topologicalEditing()
            curve = QgsLineString([QgsPoint(p) for p in points])
            result, topology_points = self._splitFeatures(layer, curve, points, topological)
            if result == Qgis.GeometryOperationResult.Success:
                if topological:
                    # add the new vertices to the neighbouring features (as the native split
                    # tool does), including features of the other editable spatial layers
                    self._addSplitTopologyPoints(layer, topology_points)
                layer.endEditCommand()
                ended = True
        finally:
            if not ended:
                layer.destroyEditCommand()
        if result == Qgis.GeometryOperationResult.Success:
            return True
        self._warnSplitFailure(result)
        return False
