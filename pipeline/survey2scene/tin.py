"""Terrain triangulation (REQ-020 to REQ-022).

The terrain is a conforming Delaunay triangulation: constraint segments
(contours, breaklines, feature outlines) are split until every piece is an
edge of the Delaunay triangulation of all points. This needs only an
unconstrained triangulator, so it runs on scipy with no copyleft or
non-commercial dependency.

The triangulator works in double precision on the squares of the coordinates,
so it is given coordinates measured from the middle of the points, never the
survey's own. At national-grid distances it cannot tell points a few
millimetres apart from one another, leaves them out, and every constraint
ending on one of them is then split without end.
"""

from __future__ import annotations

from collections import defaultdict

import math

import numpy as np
import shapely
from scipy.spatial import Delaunay, cKDTree
from shapely.strtree import STRtree

from . import StopBuild

SNAP = 1e-4          # metres; points closer than this in plan are one point, where a store is given no distance
MIN_AREA = 1e-10     # square metres; smaller triangles are dropped
RANK = {"derived": 0, "repair": 0, "hard": 1, "contour": 2, "spot": 3, "breakline": 4}
MEASURED = {"contour", "spot", "breakline"}
# why a constraint segment was given up, as the build log words it
UNREALISED = {
    "short": "shorter than the snapping distance",
    "omitted": "ending on a point the triangulation cannot tell apart from its neighbour",
    "rounds": "still not a terrain edge when the rounds of splitting ran out",
}


def triangulate(xy: np.ndarray) -> tuple[Delaunay, np.ndarray]:
    """Delaunay triangulation of the points about their own middle.

    Returns the triangulation and the middle it was computed about: a position
    is looked up in the triangulation at `position - middle`. The median is
    used so that one stray point does not move the middle off the site."""
    middle = np.median(xy, axis=0)
    return Delaunay(xy - middle), middle


def long_triangles(tri: Delaunay, max_edge: float) -> tuple[np.ndarray, np.ndarray]:
    """For each triangle: (it has a side longer than `max_edge`, it is such a
    triangle on the outer edge or reached from there through other such
    triangles). A long triangle that is not reached is shut in by shorter
    ones: it spans a gap inside the points."""
    p = tri.points[tri.simplices]
    longest = np.maximum.reduce([np.hypot(*(p[:, i] - p[:, j]).T) for i, j in ((0, 1), (1, 2), (2, 0))])
    long = longest > max_edge
    outside = long & (tri.neighbors < 0).any(axis=1)
    frontier = np.nonzero(outside)[0]
    while len(frontier):
        near = tri.neighbors[frontier].ravel()
        near = np.unique(near[near >= 0])
        frontier = near[long[near] & ~outside[near]]
        outside[frontier] = True
    return long, outside


def survey_gaps(store: "PointStore", max_edge: float):
    """A function saying, for plan positions, which lie in a gap in the
    measured levels that those levels shut in.

    Only measured points are looked at. Points worked out from the terrain,
    such as those where a wall crosses the gap, do not make the ground there
    surveyed."""
    measured = np.array([kind in MEASURED for kind in store.kind])
    xy = store.xy()[measured]
    if len(xy) < 3:
        return lambda positions: np.zeros(len(positions), dtype=bool)
    tri, middle = triangulate(xy)
    long, outside = long_triangles(tri, max_edge)
    gap = np.append(long & ~outside, False)      # the last entry answers a position outside every triangle

    def inside(positions: np.ndarray) -> np.ndarray:
        return gap[tri.find_simplex(np.asarray(positions) - middle)]

    return inside


def straight_runs(points, tol: float, fixed=None, level_tol: float | None = None) -> list[int]:
    """Indices of the points of a line to keep when it goes into the terrain.

    A point that lies within `tol` in plan of the straight line between its
    neighbours adds nothing to the terrain but a triangle thinner than `tol`,
    so it is left out. Every point left out since the last one kept has to
    stay within `tol` of the line that replaces them, so a gentle curve is
    never straightened bit by bit. The ends, and any point flagged in
    `fixed` (one with a level of its own), are always kept. With `level_tol`
    the points carry levels, and a point is left out only if its level is
    also within `level_tol` of the line, so a fold in the ground is kept."""
    def near(i: int, x0, y0, x1, y1, span2, z0, z1) -> bool:
        x, y = points[i][0], points[i][1]
        t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / span2
        if not 0.0 < t < 1.0 or abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) >= tol * math.sqrt(span2):
            return False
        return level_tol is None or abs(points[i][2] - (z0 + t * (z1 - z0))) < level_tol

    kept: list[int] = []
    dropped: list[int] = []
    for k, p in enumerate(points):
        if kept and k + 1 < len(points) and not (fixed and fixed[k]):
            (x0, y0), (x1, y1) = points[kept[-1]][:2], points[k + 1][:2]
            span2 = (x1 - x0) ** 2 + (y1 - y0) ** 2
            z0, z1 = (points[kept[-1]][2], points[k + 1][2]) if level_tol is not None else (0.0, 0.0)
            if span2 > 0 and all(near(i, x0, y0, x1, y1, span2, z0, z1) for i in dropped + [k]):
                dropped.append(k)
                continue
        kept.append(k)
        dropped = []
    return kept


class PointStore:
    """Terrain points, de-duplicated in plan. A measured level beats a derived one."""

    def __init__(self, level_match: float, snap: float = SNAP):
        # `snap` is the contract's horizontal tolerance: two points the contract calls the same position
        # are one terrain point, so no triangle is thinner than the tolerance at a corner
        self.snap = snap
        self.x: list[float] = []
        self.y: list[float] = []
        self.z: list[float] = []
        self.kind: list[str] = []
        self._index: dict[tuple[int, int], list[int]] = {}
        self.level_match = level_match
        self.conflicts: list[dict] = []

    def __len__(self) -> int:
        return len(self.x)

    def add(self, x: float, y: float, z: float, kind: str) -> int:
        snap = self.snap
        key = (round(x / snap), round(y / snap))
        # The nearest point closer than the snap, in this snapping cell or one beside it, is the same
        # point. Distance decides, not the cell: where the cells fall depends on the local origin, and
        # the same survey must give the same terrain wherever its origin is. Two points closer than the
        # snap each lie "on" any line that ends at the other, and such lines would divide one another
        # for ever.
        i, near = None, snap * snap
        for cx in (key[0] - 1, key[0], key[0] + 1):
            for cy in (key[1] - 1, key[1], key[1] + 1):
                for j in self._index.get((cx, cy), ()):
                    d2 = (self.x[j] - x) ** 2 + (self.y[j] - y) ** 2
                    if d2 < near:
                        i, near = j, d2
        if i is None:
            self._index.setdefault(key, []).append(len(self.x))
            self.x.append(x), self.y.append(y), self.z.append(z), self.kind.append(kind)
            return len(self.x) - 1
        old = self.kind[i]
        if old in MEASURED and kind in MEASURED and abs(self.z[i] - z) > self.level_match:
            self.conflicts.append({"x": x, "y": y, "levels": [self.z[i], z], "kinds": [old, kind]})
        if RANK[kind] > RANK[old]:
            self.x[i], self.y[i], self.z[i], self.kind[i] = x, y, z, kind
        return i

    def xy(self) -> np.ndarray:
        return np.column_stack([self.x, self.y])


class Constraints:
    """Segments that must appear as terrain edges, with a record of every split."""

    def __init__(self, store: PointStore, max_edge: float | None = None, fill_enclosed: bool = True):
        self.store = store
        self.max_edge = max_edge                     # see Tin
        self.fill_enclosed = fill_enclosed           # see Tin
        self.leaf: dict[tuple[int, int], int] = {}   # undivided segment -> priority
        self.split: dict[tuple[int, int], int] = {}  # divided segment -> dividing point
        self.unrealised: list[tuple[tuple[int, int], str]] = []   # (segment, key of UNREALISED)
        self.split_points = 0                        # points added by conform(), over all calls
        self.rounds = 0                              # rounds of splitting, over all calls
        self.crossing_conflicts = 0

    @staticmethod
    def _key(a: int, b: int) -> tuple[int, int]:
        return (a, b) if a < b else (b, a)

    def add_chain(self, chain: list[int], priority: int = 0, closed: bool = False) -> None:
        seq = chain + [chain[0]] if closed else chain
        for a, b in zip(seq, seq[1:]):
            if a == b:
                continue
            k = self._key(a, b)
            if k not in self.split:
                self.leaf[k] = max(priority, self.leaf.get(k, priority))

    def _divide(self, a: int, b: int, m: int) -> None:
        k = self._key(a, b)
        if k not in self.leaf or m in k:
            return
        priority = self.leaf.pop(k)
        self.split[k] = m
        for c, d in ((a, m), (m, b)):
            kk = self._key(c, d)
            if kk not in self.split:
                self.leaf[kk] = max(priority, self.leaf.get(kk, priority))

    def expand(self, chain: list[int], closed: bool = False) -> list[int]:
        """The chain with every dividing point put back in, in order."""
        seq = chain + [chain[0]] if closed else chain
        out = [seq[0]]
        most = 2 * len(self.split) + 1     # a segment divided by every recorded division visits no more
        for a, b in zip(seq, seq[1:]):
            stack = [(a, b)]
            visits = 0
            while stack:
                visits += 1
                if visits > most:
                    raise StopBuild(
                        "terrain",
                        f"the divisions of a constraint line near ({self.store.x[a]:.3f}, {self.store.y[a]:.3f}) "
                        "lead back to themselves",
                        "This is a fault in the pipeline, not in the survey. Report it with the build log.",
                    )
                c, d = stack.pop()
                m = self.split.get(self._key(c, d))
                if m is None or c == d:
                    if d != out[-1]:
                        out.append(d)
                else:
                    stack.append((m, d))
                    stack.append((c, m))
        if closed and len(out) > 1 and out[-1] == out[0]:
            out.pop()
        return out

    def node(self) -> None:
        """Give crossing and touching segments a shared point."""
        store = self.store
        for _ in range(6):
            keys = list(self.leaf)
            if not keys:
                return
            xy = store.xy()
            a = xy[[k[0] for k in keys]]
            b = xy[[k[1] for k in keys]]
            lines = shapely.linestrings(np.stack([a, b], axis=1))
            tree = STRtree(lines)
            cuts: dict[int, list[tuple[float, int]]] = defaultdict(list)

            def param(si: int, x: float, y: float) -> float:
                d = b[si] - a[si]
                return float(((x - a[si][0]) * d[0] + (y - a[si][1]) * d[1]) / (d @ d))

            # points lying on a segment
            pi, si = tree.query(shapely.points(xy), predicate="dwithin", distance=store.snap)
            for p, s in zip(pi.tolist(), si.tolist()):
                if p in keys[s]:
                    continue
                if min(np.hypot(*(xy[p] - a[s])), np.hypot(*(xy[p] - b[s]))) < store.snap:
                    continue        # it is an end of the segment in all but name, not a point along it
                t = param(s, xy[p][0], xy[p][1])
                if 0.0 < t < 1.0:
                    cuts[s].append((t, p))

            # segments crossing each other
            li, lj = tree.query(lines, predicate="crosses")
            for i, j in zip(li.tolist(), lj.tolist()):
                if i >= j:
                    continue
                pt = shapely.intersection(lines[i], lines[j])
                if pt.is_empty or pt.geom_type != "Point":
                    continue
                ti, tj = param(i, pt.x, pt.y), param(j, pt.x, pt.y)
                zi = store.z[keys[i][0]] + ti * (store.z[keys[i][1]] - store.z[keys[i][0]])
                zj = store.z[keys[j][0]] + tj * (store.z[keys[j][1]] - store.z[keys[j][0]])
                if abs(zi - zj) > store.level_match:
                    self.crossing_conflicts += 1
                hi = i if self.leaf[keys[i]] >= self.leaf[keys[j]] else j
                kind = "hard" if self.leaf[keys[hi]] > 0 else "derived"
                m = store.add(pt.x, pt.y, zi if hi == i else zj, kind)
                cuts[i].append((ti, m))
                cuts[j].append((tj, m))

            if not cuts:
                return
            for s, lst in cuts.items():
                start, end = keys[s]
                cur = start
                seen = {start, end}
                for _t, m in sorted(lst):
                    if m in seen:
                        continue
                    seen.add(m)
                    self._divide(cur, end, m)
                    cur = m

    def conform(self, max_rounds: int, max_split_points: int | None = None) -> "Tin":
        """Split segments at their midpoints until all are Delaunay edges.

        A segment that cannot become an edge is given up and listed in
        `unrealised` with the reason: it is too short to split, it ends on a
        point the triangulator left out (splitting cannot help, and would
        only add more such points), or the rounds ran out. The build stops
        when splitting has added more than `max_split_points` points over
        all calls, because splitting is then not converging."""
        store = self.store
        self.node()
        given_up: dict[tuple[int, int], str] = {}
        rounds = 0
        while True:
            tri, middle = triangulate(store.xy())
            n = len(store)
            left_out = set(tri.coplanar[:, 0].tolist())
            s = np.sort(tri.simplices, axis=1).astype(np.int64)
            edges = np.unique(np.concatenate([s[:, 0] * n + s[:, 1], s[:, 0] * n + s[:, 2], s[:, 1] * n + s[:, 2]]))
            keys = [k for k in self.leaf if k not in given_up]
            codes = np.array([k[0] * n + k[1] for k in keys], dtype=np.int64)
            split = []
            for a, b in (keys[i] for i in np.nonzero(~np.isin(codes, edges))[0]):
                if a in left_out or b in left_out:
                    given_up[(a, b)] = "omitted"
                elif (store.x[a] - store.x[b]) ** 2 + (store.y[a] - store.y[b]) ** 2 < (4 * store.snap) ** 2:
                    given_up[(a, b)] = "short"
                elif rounds == max_rounds:
                    given_up[(a, b)] = "rounds"
                else:
                    split.append((a, b))
            if not split:
                break
            if max_split_points is not None and self.split_points + len(split) > max_split_points:
                raise StopBuild(
                    "terrain",
                    f"splitting constraint lines into terrain edges has added {self.split_points} points and "
                    f"{len(split)} segments are still not edges; the limit is {max_split_points}, the number "
                    "of points that fills budgets.max_faces",
                    "The splitting is not converging. Look in the survey for lines drawn twice or almost on "
                    "top of each other, or for levels far away from the site, and build again.",
                )
            rounds += 1
            for a, b in split:
                before = len(store)
                kind = "hard" if self.leaf[(a, b)] > 0 else "derived"
                m = store.add((store.x[a] + store.x[b]) / 2, (store.y[a] + store.y[b]) / 2,
                              (store.z[a] + store.z[b]) / 2, kind)
                self.split_points += len(store) - before
                if m in (a, b):
                    given_up[(a, b)] = "short"
                    continue
                self._divide(a, b, m)
            self.node()
        self.rounds += rounds
        self.unrealised = sorted((k, why) for k, why in given_up.items() if k in self.leaf)
        return Tin(store, tri, middle, self.max_edge, self.fill_enclosed)


class Tin:
    """The terrain mesh.

    A Delaunay triangulation fills the convex hull of its points, so across a
    concave edge of the survey, or out to a stray point, it makes long thin
    triangles with no levels under them. With `max_edge` set, a triangle with
    a longer side is not terrain: it is left out of the mesh, and a position
    inside it counts as outside the surveyed ground.

    That holds for the long triangles that can be reached from the outer edge
    through other long triangles. Long triangles shut in on every side by
    surveyed ground span a gap in the survey, such as the ground under a
    shrubbery. With `fill_enclosed` they stay in the mesh, as ground
    interpolated between the levels around the gap, and `bridging` marks
    them so that they are never passed off as surveyed."""

    def __init__(self, store: PointStore, tri: Delaunay, middle: np.ndarray, max_edge: float | None = None,
                 fill_enclosed: bool = True):
        self.store = store
        self.tri = tri                  # in coordinates measured from `middle`
        self.middle = middle
        self.xy = store.xy()
        self.z = np.array(store.z)
        self.omitted = sorted(set(tri.coplanar[:, 0].tolist()))   # points the triangulator left out
        t = tri.simplices
        p0, p1, p2 = self.xy[t[:, 0]], self.xy[t[:, 1]], self.xy[t[:, 2]]
        area2 = (p1[:, 0] - p0[:, 0]) * (p2[:, 1] - p0[:, 1]) - (p2[:, 0] - p0[:, 0]) * (p1[:, 1] - p0[:, 1])
        t = t.copy()
        flip = area2 < 0
        t[flip] = t[flip][:, [0, 2, 1]]              # counter-clockwise: normals point up
        ok = np.abs(area2) / 2 > MIN_AREA
        self.stretched = 0
        bridging = np.zeros(len(t), dtype=bool)
        if max_edge:
            long, outside = long_triangles(tri, max_edge)
            if not fill_enclosed:
                outside = long
            self.stretched = int((ok & outside).sum())
            bridging = long & ~outside
            ok &= ~outside
        self.simplex_ok = ok
        self.tris = t[ok]
        self.bridging = bridging[ok]    # for each triangle of `tris`: it spans a gap in the survey
        self._edge_tree = None
        self._vertex_tree = None

    def without(self, polygons: list) -> int:
        """Leave out the triangles whose centre lies inside any of the plan
        polygons (building footprints). Returns how many were removed."""
        if not polygons or not len(self.tris):
            return 0
        centres = shapely.points(self.xy[self.tris].mean(axis=1))
        inside = np.zeros(len(self.tris), dtype=bool)
        for poly in polygons:
            inside |= shapely.contains(poly, centres)
        self.tris = self.tris[~inside]
        self.bridging = self.bridging[~inside]
        return int(inside.sum())

    # ---- sampling -------------------------------------------------------

    def sample(self, x: float, y: float) -> float | None:
        """Terrain level at a plan position, or None outside the terrain."""
        s = int(self.tri.find_simplex(np.array([[x - self.middle[0], y - self.middle[1]]]), tol=1e-9)[0])
        if s < 0 or not self.simplex_ok[s]:
            return None
        i, j, k = self.tri.simplices[s]
        (x0, y0), (x1, y1), (x2, y2) = self.xy[i], self.xy[j], self.xy[k]
        det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(det) < 1e-14:
            return float(self.z[self.nearest_vertex(x, y)])
        w0 = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / det
        w1 = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / det
        return float(w0 * self.z[i] + w1 * self.z[j] + (1 - w0 - w1) * self.z[k])

    def nearest_vertex(self, x: float, y: float) -> int:
        if self._vertex_tree is None:
            self._vertex_tree = cKDTree(self.xy)
        return int(self._vertex_tree.query((x, y))[1])

    def level(self, x: float, y: float) -> tuple[float, bool]:
        """(level, inside). Outside the terrain the nearest vertex level is used."""
        z = self.sample(x, y)
        if z is None:
            return float(self.z[self.nearest_vertex(x, y)]), False
        return z, True

    # ---- draping --------------------------------------------------------

    def edges(self) -> np.ndarray:
        s = np.sort(self.tris, axis=1)
        return np.unique(np.concatenate([s[:, [0, 1]], s[:, [0, 2]], s[:, [1, 2]]]), axis=0)

    def drape(self, pts: list[tuple[float, float]], closed: bool = False) -> tuple[list[tuple], int]:
        """Lay a plan polyline on the terrain, adding a point at every terrain
        edge it crosses. Returns the 3D points and the count of input points
        that fell outside the terrain."""
        out, inside = self.drape_flags(pts, closed)
        return out, sum(1 for flag in inside if not flag)

    def drape_flags(self, pts: list[tuple[float, float]], closed: bool = False) -> tuple[list[tuple], list[bool]]:
        """As `drape`, but returns for every 3D point whether it lies on the
        terrain. A point outside it carries the level of the nearest vertex."""
        if self._edge_tree is None:
            self._edges = self.edges()
            a, b = self.xy[self._edges[:, 0]], self.xy[self._edges[:, 1]]
            self._edge_tree = STRtree(shapely.linestrings(np.stack([a, b], axis=1)))
        seq = list(pts) + ([pts[0]] if closed else [])
        out: list[tuple] = []
        flags: list[bool] = []
        for p, q in zip(seq, seq[1:]):
            zp, inside = self.level(p[0], p[1])
            flags.append(inside)
            out.append((p[0], p[1], zp))
            d = np.array([q[0] - p[0], q[1] - p[1]])
            length = float(np.hypot(*d))
            if length < self.store.snap:
                continue
            eps = self.store.snap / length
            hits: list[tuple[float, float]] = []
            for e in self._edge_tree.query(shapely.LineString([p[:2], q[:2]]), predicate="intersects").tolist():
                ia, ib = self._edges[e]
                a, b = self.xy[ia], self.xy[ib]
                ed = b - a
                den = d[0] * ed[1] - d[1] * ed[0]
                ap = a - np.array(p[:2])
                if abs(den) < 1e-14:  # collinear with the terrain edge
                    for v, zv in ((a, self.z[ia]), (b, self.z[ib])):
                        t = float(((v[0] - p[0]) * d[0] + (v[1] - p[1]) * d[1]) / (length * length))
                        if eps < t < 1 - eps:
                            hits.append((t, float(zv)))
                    continue
                t = float((ap[0] * ed[1] - ap[1] * ed[0]) / den)
                s = float((ap[0] * d[1] - ap[1] * d[0]) / den)
                if eps < t < 1 - eps and -1e-9 <= s <= 1 + 1e-9:
                    hits.append((t, float(self.z[ia] + s * (self.z[ib] - self.z[ia]))))
            last = 0.0
            for t, z in sorted(hits):
                if t - last > eps:
                    out.append((p[0] + t * d[0], p[1] + t * d[1], z))
                    flags.append(True)
                    last = t
        if not closed:
            zq, inside = self.level(seq[-1][0], seq[-1][1])
            flags.append(inside)
            out.append((seq[-1][0], seq[-1][1], zq))
        return out, flags

    # ---- flat triangles -------------------------------------------------

    def flats(self, max_gradient: float) -> np.ndarray:
        """Indices of triangles whose slope is below `max_gradient`."""
        p = np.column_stack([self.xy, self.z])[self.tris]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        return np.nonzero(np.hypot(n[:, 0], n[:, 1]) <= max_gradient * np.abs(n[:, 2]))[0]

    def within_level_match(self) -> int:
        """Triangles whose highest and lowest vertex differ by no more than the
        level-match tolerance. This also counts very small sloping triangles."""
        z = self.z[self.tris]
        return int((z.max(axis=1) - z.min(axis=1) <= self.store.level_match).sum())

    def has_edges(self, chain: list[int]) -> bool:
        n = len(self.store)
        s = np.sort(self.tris, axis=1).astype(np.int64)
        codes = set(np.concatenate([s[:, 0] * n + s[:, 1], s[:, 0] * n + s[:, 2], s[:, 1] * n + s[:, 2]]).tolist())
        return all(min(a, b) * n + max(a, b) in codes for a, b in zip(chain, chain[1:]) if a != b)


def repair_flats(tin: Tin, constraints: Constraints, neighbours: int, max_step: float,
                 max_gradient: float) -> tuple[int, int, int, list[list[tuple]]]:
    """Add one estimated point inside each flat triangle that has no measured
    spot or breakline vertex.

    Between two contours the estimate is linear between the triangle's own
    level and the nearest different level that can be reached without
    crossing the triangle's own contour, weighted by the two distances. This
    is a simplification of the skeleton method.

    Inside a closing contour with no surveyed level (a summit, a hollow, the
    ground beyond the last contour) there is nothing to interpolate to. The
    slope just outside the contour is then continued inwards, and the result
    is held within `max_step` of the contour level, because a larger change
    would have produced another contour. These points are extrapolated and
    are counted separately.

    Returns (points added, of which extrapolated, flat triangles left alone,
    level-area triangles).
    """
    store = tin.store
    kinds = np.array(store.kind)
    measured = np.isin(kinds, ["contour", "spot", "breakline"])
    mxy, mz = tin.xy[measured], tin.z[measured]
    if len(mz) == 0:
        return 0, 0, 0, []
    tree = cKDTree(mxy)
    tol = store.level_match

    contour_keys = [k for k in constraints.leaf if kinds[k[0]] == "contour" or kinds[k[1]] == "contour"]
    level_trees: dict[int, STRtree | None] = {}

    def own_lines(h: float) -> STRtree | None:
        key = round(h / max(tol, 1e-6))
        if key not in level_trees:
            segs = [k for k in contour_keys if abs(tin.z[k[0]] - h) <= tol and abs(tin.z[k[1]] - h) <= tol]
            level_trees[key] = (
                STRtree(shapely.linestrings(np.stack([tin.xy[[k[0] for k in segs]], tin.xy[[k[1] for k in segs]]], axis=1)))
                if segs else None
            )
        return level_trees[key]

    added = extrapolated = unresolved = 0
    level_areas: list[list[tuple]] = []
    new_points: list[tuple[float, float, float, bool]] = []
    for ti in tin.flats(max_gradient).tolist():
        tri = tin.tris[ti]
        if any(kinds[v] in ("spot", "breakline") for v in tri):
            level_areas.append([(tin.xy[v][0], tin.xy[v][1], tin.z[v]) for v in tri])
            continue
        c = tin.xy[tri].mean(axis=0)
        h = float(tin.z[tri].mean())
        own = own_lines(h)
        if own is None:
            unresolved += 1
            continue
        cpt = shapely.Point(c)
        d_own = float(shapely.distance(cpt, own.geometries[own.nearest(cpt)]))
        dist, idx = tree.query(c, k=min(neighbours, len(mz)))
        estimate = None
        beyond = None   # nearest different level on the far side of the own contour
        for d, i in zip(np.atleast_1d(dist), np.atleast_1d(idx)):
            if abs(mz[i] - h) <= tol:
                continue
            if len(own.query(shapely.LineString([c, mxy[i]]), predicate="intersects")):
                beyond = beyond or (float(d), float(mz[i]))
                continue
            estimate = h + (mz[i] - h) * d_own / (d_own + d)
            break
        guessed = False
        if estimate is None and beyond is not None and beyond[0] > d_own:
            slope = (beyond[1] - h) / (beyond[0] - d_own)
            estimate = h - float(np.clip(slope * d_own, -max_step, max_step))
            guessed = True
        if estimate is None or d_own <= tin.store.snap or abs(estimate - h) <= tol:
            unresolved += 1
            continue
        new_points.append((float(c[0]), float(c[1]), float(estimate), guessed))
    for x, y, z, guessed in new_points:
        before = len(store)
        store.add(x, y, z, "repair")
        added += len(store) - before
        extrapolated += (len(store) - before) if guessed else 0
    return added, extrapolated, unresolved, level_areas
