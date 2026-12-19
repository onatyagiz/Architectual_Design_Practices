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

from scipy.spatial import cKDTree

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
    contours: list[Line3] = field(default_factory=list)
    breaklines: list[Line3] = field(default_factory=list)
    excluded: list[dict] = field(default_factory=list)    # {handle, reason}
    unused: list[tuple[Entity, str]] = field(default_factory=list)  # (entity, reason)
    encodings: dict[str, int] = field(default_factory=dict)
    joins: int = 0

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


def recover(entities: list[Entity], factor: float) -> Levels:
    out = Levels()
    markers: list[Entity] = []
    texts: list[Entity] = []
    for ent in entities:
        if ent.cls in ("contour_major", "contour_minor", "breakline"):
            kind = "breakline" if ent.cls == "breakline" else "contour"
            if ent.dxftype not in CURVE_TYPES or len(ring(ent)) < 2:
                out.unused.append((ent, f"not a line on a {kind} layer"))
                continue
            hit = _line_level(ent)
            if hit is None:
                out.excluded.append({"handle": ent.handle, "reason": f"{kind} has no recoverable level"})
                continue
            pts, enc = hit
            line = Line3([ent.handle], list(pts), ent.closed, enc, kind)
            (out.breaklines if kind == "breakline" else out.contours).append(line)
            out.count(enc, len(pts))
        elif ent.cls == "spot_level":
            if ent.dxftype in ("POINT", "INSERT", "CIRCLE") and ent.points:
                x, y, z = ent.points[0]
                if z != 0.0:
                    out.spots.append(Spot(ent.handle, x, y, z, "3d-geometry"))
                    out.count("3d-geometry")
                    continue
                if ent.dxftype == "INSERT":
                    level = _attribute_level(ent, factor)
                    if level is not None:
                        out.spots.append(Spot(ent.handle, x, y, level, "block-attribute"))
                        out.count("block-attribute")
                        continue
                markers.append(ent)
            elif ent.dxftype in ("TEXT", "MTEXT") and ent.text and DECIMAL.match(ent.text.replace(" ", "")):
                texts.append(ent)
            else:
                out.unused.append((ent, "not a level marker or level text"))

    # text beside a marker: each must be the other's nearest candidate in plan
    paired_m: set[str] = set()
    paired_t: set[str] = set()
    if markers and texts:
        mt = cKDTree([m.xy for m in markers])
        tt = cKDTree([t.xy for t in texts])
        _, nearest_t = tt.query([m.xy for m in markers])
        _, nearest_m = mt.query([t.xy for t in texts])
        for mi, ti in enumerate(nearest_t):
            if nearest_m[ti] == mi:
                m, t = markers[mi], texts[ti]
                level = float(t.text.replace(" ", "")) * factor
                out.spots.append(Spot(m.handle, m.xy[0], m.xy[1], level, "text", t.handle))
                out.count("text")
                paired_m.add(m.handle)
                paired_t.add(t.handle)
    for m in markers:
        if m.handle not in paired_m:
            out.excluded.append({"handle": m.handle, "reason": "spot level marker has no recoverable level"})
    for t in texts:
        if t.handle not in paired_t:
            out.unused.append((t, "level text with no marker"))
    return out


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
