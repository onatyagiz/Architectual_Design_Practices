"""Recover levels from terrain-input entities and condition contours.

Level recovery follows the encodings the evaluator specification lists, in
the same order, so the builder and the evaluator agree on what the survey
says: 3D geometry, elevation property, block attribute, text beside a marker.
A value of exactly zero is treated as "no level", as the specification does.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import shapely
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree
from shapely.strtree import STRtree

from .intake import CURVE_TYPES, Entity, ring

LEVEL_TAGS = {"ELEV", "ELEVATION", "LEVEL", "LVL", "Z", "HEIGHT"}
DECIMAL = re.compile(r"^[+-]?[0-9]+\.[0-9]+$")
NUMBER = re.compile(r"^[+-]?[0-9]+(?:\.[0-9]+)?$")


@dataclass
class Spot:
    handle: str
    x: float
    y: float
    z: float
    encoding: str
    text_handle: str | None = None
    layer: str = ""


@dataclass
class Line3:
    """A contour or breakline with a level on every vertex."""

    handles: list[str]
    points: list[tuple[float, float, float]]
    closed: bool
    encoding: str
    kind: str  # "contour" or "breakline"


@dataclass
class Levels:
    spots: list[Spot] = field(default_factory=list)
    tops: list[Spot] = field(default_factory=list)       # levels on top of a feature (coping); never terrain
    contours: list[Line3] = field(default_factory=list)
    breaklines: list[Line3] = field(default_factory=list)
    excluded: list[dict] = field(default_factory=list)    # {handle, reason}
    unused: list[tuple[Entity, str]] = field(default_factory=list)  # (entity, reason)
    encodings: dict[str, int] = field(default_factory=dict)
    joins: int = 0
    label_handles: list[str] = field(default_factory=list)   # contour labels that gave a contour its level
    labelled: int = 0                                         # contours levelled from a label

    def count(self, encoding: str, n: int = 1) -> None:
        self.encodings[encoding] = self.encodings.get(encoding, 0) + n


def _attribute_level(ent: Entity, factor: float) -> float | None:
    tagged = [v for k, v in ent.attribs.items() if k in LEVEL_TAGS and NUMBER.match(v)]
    if len(tagged) == 1:
        return float(tagged[0]) * factor
    if not tagged:
        decimals = [v for v in ent.attribs.values() if DECIMAL.match(v)]
        if len(decimals) == 1:
            return float(decimals[0]) * factor
    return None


def _line_level(ent: Entity) -> tuple[list, str] | None:
    pts = ring(ent)
    if any(p[2] != 0.0 for p in pts) and ent.elevation is None:
        return pts, "3d-geometry"
    if ent.elevation not in (None, 0.0):
        return pts, "elevation-property"
    if any(p[2] != 0.0 for p in pts):
        return pts, "3d-geometry"
    return None


def _pair(markers: list[Entity], texts: list[Entity], max_dist: float) -> list[tuple[Entity, Entity]]:
    """Pair markers with level texts: as many pairs as possible, and among
    those the least total distance.

    A text is measured from the nearest of its anchors, which run along its
    baseline, because a level is written starting at its point, ending at it
    or across it. Every marker and every text is used at most once, and no
    pair is further apart than `max_dist`. Nearest-first pairing is not
    enough: where levels are crowded it gives one marker another's number and
    leaves the last marker with none."""
    if not markers or not texts:
        return []
    anchor_xy, anchor_text = [], []
    for ti, t in enumerate(texts):
        for a in (t.anchors or [t.xy]):
            anchor_xy.append(a)
            anchor_text.append(ti)
    tree = cKDTree(anchor_xy)
    near: dict[tuple[int, int], float] = {}
    for mi, m in enumerate(markers):
        for ai in tree.query_ball_point(m.xy, max_dist):
            key = (mi, anchor_text[ai])
            d = math.dist(m.xy, anchor_xy[ai])
            if d < near.get(key, math.inf):
                near[key] = d
    # markers and texts that can reach each other form groups; solve each group on its own
    parent = list(range(len(markers) + len(texts)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for mi, ti in near:
        parent[find(mi)] = find(len(markers) + ti)
    groups: dict[int, tuple[list[int], list[int]]] = {}
    for mi, ti in sorted(near):
        ms, ts = groups.setdefault(find(mi), ([], []))
        if mi not in ms:
            ms.append(mi)
        if ti not in ts:
            ts.append(ti)
    far = 1e6
    pairs = []
    for ms, ts in groups.values():
        ms.sort(key=lambda i: markers[i].handle)
        ts.sort(key=lambda i: texts[i].handle)
        cost = np.full((len(ms), len(ts)), far)
        for r, mi in enumerate(ms):
            for c, ti in enumerate(ts):
                cost[r, c] = near.get((mi, ti), far)
        for r, c in zip(*linear_sum_assignment(cost)):
            if cost[r, c] < far:
                pairs.append((markers[ms[r]], texts[ts[c]]))
    return pairs


def _label_contours(out: Levels, pending: list[Entity], labels: list[Entity], factor: float,
                    label_max_m: float, join_gap_m: float) -> None:
    """Give a contour that is drawn flat the level written on it.

    A label belongs to the contour line nearest to it, within `label_max_m`.
    A line with labels that disagree is left out. A piece of line with no
    label takes the level of the piece it was broken from: the one whose end
    faces its own end across a gap no wider than `join_gap_m`, each being the
    other's nearest end. No level is ever guessed from neighbouring contours."""
    if not pending:
        for t in labels:
            out.unused.append((t, "contour label on a layer whose contours already carry a level"))
        return
    lines = []
    for e in pending:
        pts = [(p[0], p[1]) for p in ring(e)]
        lines.append(shapely.LineString(pts + ([pts[0]] if e.closed else [])))
    tree = STRtree(lines)
    values: dict[int, list[tuple[float, str]]] = {}
    for t in labels:
        best = None
        for a in (t.anchors or [t.xy]):
            pt = shapely.Point(a)
            i = int(tree.nearest(pt))
            d = float(lines[i].distance(pt))
            if d <= label_max_m and (best is None or d < best[0]):
                best = (d, i)
        if best is None:
            out.unused.append((t, "contour label that is not beside a contour"))
        else:
            values.setdefault(best[1], []).append((float(t.text.replace(" ", "")) * factor, t.handle))
    level: dict[int, float] = {}
    conflict: set[int] = set()
    for i, vals in values.items():
        if len({round(v, 6) for v, _ in vals}) == 1:
            level[i] = vals[0][0]
        else:
            conflict.add(i)
        out.label_handles += [h for _, h in vals]
    # Two pieces are one broken contour when an end of each lies straight ahead of
    # the other, across a gap no wider than the label gap, and each is the nearest
    # such end to the other. Nearness alone is not enough: on steep ground the next
    # contour over is closer than the gap left for a label.
    ends = []   # (piece, end point, unit vector pointing out of the line at that end)
    for i, e in enumerate(pending):
        if e.closed:
            continue
        c = list(lines[i].coords)
        for at, back in ((c[0], c[1]), (c[-1], c[-2])):
            run = math.dist(at, back) or 1.0
            ends.append((i, at, ((at[0] - back[0]) / run, (at[1] - back[1]) / run)))
    facing: dict[int, set[int]] = {}
    if len(ends) > 2:
        end_tree = cKDTree([xy for _i, xy, _u in ends])

        def ahead(k: int) -> int | None:
            _i, at, out_k = ends[k]
            best = None
            for j in end_tree.query_ball_point(at, join_gap_m):
                other, there, out_j = ends[j]
                gap = math.dist(at, there)
                if other == ends[k][0] or gap == 0.0:
                    continue
                v = ((there[0] - at[0]) / gap, (there[1] - at[1]) / gap)
                if out_k[0] * v[0] + out_k[1] * v[1] >= 0.7 and -(out_j[0] * v[0] + out_j[1] * v[1]) >= 0.7:
                    if best is None or gap < best[0]:
                        best = (gap, j)
            return None if best is None else best[1]

        for k in range(len(ends)):
            j = ahead(k)
            if j is not None and ahead(j) == k:
                facing.setdefault(ends[k][0], set()).add(ends[j][0])
    changed = True
    while changed:
        changed = False
        for i, others in facing.items():
            if i in level or i in conflict:
                continue
            near = {round(level[j], 6) for j in others if j in level}
            if len(near) == 1:
                level[i] = near.pop()
                changed = True
    for i, e in enumerate(pending):
        if i in conflict:
            out.excluded.append({"handle": e.handle, "reason": "contour carries two different level labels"})
        elif i not in level:
            out.excluded.append({"handle": e.handle, "reason": "contour has no recoverable level"})
        else:
            pts = [(p[0], p[1], level[i]) for p in ring(e)]
            out.contours.append(Line3([e.handle], pts, e.closed, "text", "contour"))
            out.count("text", len(pts))
            out.labelled += 1


def recover(entities: list[Entity], factor: float, text_max_m: float = 2.0, label_max_m: float = 1.0,
            join_gap_m: float = 3.0) -> Levels:
    """Recover levels. `factor` is metres per written unit: it applies to
    levels read from text and block attributes. Levels held in the geometry
    arrive already in metres.

    `spot_level` entities give ground levels and `top_level` entities give
    levels on top of a feature. A marker is paired with a level text on its
    own layer first, since a neighbouring layer's text is often nearer."""
    out = Levels()
    markers: list[Entity] = []
    texts: list[Entity] = []
    flat_contours: list[Entity] = []
    contour_labels: list[Entity] = []
    for ent in entities:
        if ent.cls in ("contour_major", "contour_minor", "breakline"):
            kind = "breakline" if ent.cls == "breakline" else "contour"
            if (kind == "contour" and ent.dxftype in ("TEXT", "MTEXT") and ent.text
                    and NUMBER.match(ent.text.replace(" ", ""))):
                contour_labels.append(ent)
                continue
            if ent.dxftype not in CURVE_TYPES or len(ring(ent)) < 2:
                out.unused.append((ent, f"not a line on a {kind} layer"))
                continue
            hit = _line_level(ent)
            if hit is None and kind == "contour":
                flat_contours.append(ent)
                continue
            if hit is None:
                out.excluded.append({"handle": ent.handle, "reason": f"{kind} has no recoverable level"})
                continue
            pts, enc = hit
            line = Line3([ent.handle], list(pts), ent.closed, enc, kind)
            (out.breaklines if kind == "breakline" else out.contours).append(line)
            out.count(enc, len(pts))
        elif ent.cls in ("spot_level", "top_level"):
            target = out.spots if ent.cls == "spot_level" else out.tops
            if ent.dxftype in ("POINT", "INSERT", "CIRCLE") and ent.points:
                x, y, z = ent.points[0]
                if z != 0.0:
                    target.append(Spot(ent.handle, x, y, z, "3d-geometry", None, ent.layer))
                    out.count("3d-geometry")
                    continue
                if ent.dxftype == "INSERT":
                    level = _attribute_level(ent, factor)
                    if level is not None:
                        target.append(Spot(ent.handle, x, y, level, "block-attribute", None, ent.layer))
                        out.count("block-attribute")
                        continue
                markers.append(ent)
            elif ent.dxftype in ("TEXT", "MTEXT") and ent.text and DECIMAL.match(ent.text.replace(" ", "")):
                texts.append(ent)
            else:
                out.unused.append((ent, "not a level marker or level text"))

    # text beside a marker: same layer first, then whatever is left of the same class
    paired_m: set[str] = set()
    paired_t: set[str] = set()

    def take(ms: list[Entity], ts: list[Entity]) -> None:
        for m, t in _pair([m for m in ms if m.handle not in paired_m],
                          [t for t in ts if t.handle not in paired_t], text_max_m):
            level = float(t.text.replace(" ", "")) * factor
            target = out.spots if m.cls == "spot_level" else out.tops
            target.append(Spot(m.handle, m.xy[0], m.xy[1], level, "text", t.handle, m.layer))
            out.count("text")
            paired_m.add(m.handle)
            paired_t.add(t.handle)

    for layer in sorted({m.layer for m in markers}):
        take([m for m in markers if m.layer == layer], [t for t in texts if t.layer == layer])
    for cls in ("spot_level", "top_level"):
        take([m for m in markers if m.cls == cls], [t for t in texts if t.cls == cls])
    order = {e.handle: i for i, e in enumerate(entities)}
    out.spots.sort(key=lambda s: order[s.handle])
    out.tops.sort(key=lambda s: order[s.handle])
    for m in markers:
        if m.handle not in paired_m:
            out.excluded.append({"handle": m.handle, "reason": "spot level marker has no recoverable level"})
    for t in texts:
        if t.handle not in paired_t:
            out.unused.append((t, "level text with no marker"))
    _label_contours(out, flat_contours, contour_labels, factor, label_max_m, join_gap_m)
    return out


def compare_with_contours(contours: list[Line3], sample, step: float, half_interval: float) -> dict:
    """How far a terrain that was built without the contours lies from them.
    `sample(x, y)` gives the terrain level, or None off the terrain."""
    diffs = []
    compared = 0
    for c in contours:
        got = []
        for x, y, z in resample(c.points, c.closed, step):
            level = sample(x, y)
            if level is not None:
                got.append(level - z)
        compared += bool(got)
        diffs += got
    if not diffs:
        return {"contours": len(contours), "contours_on_terrain": 0, "points": 0}
    n = len(diffs)
    ordered = sorted(abs(d) for d in diffs)
    return {
        "contours": len(contours),
        "contours_on_terrain": compared,
        "points": n,
        "mean_m": round(sum(diffs) / n, 4),
        "rmse_m": round(math.sqrt(sum(d * d for d in diffs) / n), 4),
        "p90_abs_m": round(ordered[int(0.9 * (n - 1))], 4),
        "max_abs_m": round(ordered[-1], 4),
        "share_within_half_interval": round(sum(1 for d in ordered if d <= half_interval) / n, 4),
    }


def check_interval(levels: Levels, interval: float, tol: float) -> None:
    """Move off-interval and mixed-level contours to the excluded list (REQ-025)."""
    kept = []
    for c in levels.contours:
        zs = [p[2] for p in c.points]
        r = zs[0] % interval
        if max(zs) - min(zs) > tol:
            levels.excluded.append({"handle": c.handles[0], "reason": "contour vertices are not at one level"})
        elif min(r, interval - r) > tol:
            levels.excluded.append(
                {"handle": c.handles[0], "reason": f"contour level {zs[0]:.3f} is not on the {interval} m interval"}
            )
        else:
            kept.append(c)
    levels.contours = kept


def join_contours(levels: Levels, gap: float, tol: float) -> None:
    """Join same-level contours whose open ends face each other across a label gap."""
    lines = levels.contours
    changed = True
    while changed:
        changed = False
        ends = []  # (line index, end 0/1, x, y, z)
        for i, c in enumerate(lines):
            if not c.closed:
                ends.append((i, 0, *c.points[0]))
                ends.append((i, 1, *c.points[-1]))
        if len(ends) < 2:
            break
        tree = cKDTree([(e[2], e[3]) for e in ends])
        best: dict[int, int] = {}
        for k, e in enumerate(ends):
            dist, idx = tree.query((e[2], e[3]), k=min(4, len(ends)))
            for d, j in zip(dist, idx):
                if j == k or d > gap or d == 0.0:
                    continue
                if abs(ends[j][4] - e[4]) <= tol:
                    best[k] = j
                    break
        for k, j in sorted(best.items()):
            if best.get(j) != k or k > j:
                continue
            (ia, ea, *_), (ib, eb, *_) = ends[k], ends[j]
            a, b = lines[ia], lines[ib]
            if ia == ib:
                a.closed = True
            else:
                pa = a.points if ea == 1 else a.points[::-1]
                pb = b.points if eb == 0 else b.points[::-1]
                a.points = pa + pb
                a.handles = a.handles + b.handles
                lines.pop(ib)
            levels.joins += 1
            changed = True
            break  # indices moved; rebuild the end list


def resample(points: list, closed: bool, step: float) -> list:
    """Insert points so no segment is longer than `step`. Originals are kept."""
    out = []
    seq = points + ([points[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        out.append(a)
        n = int(math.ceil(math.dist(a[:2], b[:2]) / step))
        for i in range(1, n):
            t = i / n
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])))
    if not closed:
        out.append(seq[-1])
    return out
