"""Feature lifting and stitching (REQ-030 to REQ-038, REQ-040).

Each classified entity becomes one feature with plan geometry, levels taken
from the terrain, and dimensions that say whether they were measured or
assumed. Stitched classes also put their outlines into the terrain as
constraints, so the object and the ground share edges.

Three things set the level of a line:

- A lifted outline (building, road, paving, step, bank) takes the levels the
  survey marks on it. Between its first and last marked level it is a fixed
  line in the terrain at those levels. Beyond them, and where it has no
  marked level at all, it is laid on the terrain built from everything else.
- A placed line (fence, hedge, boundary) and anything on a draped layer is
  laid on the finished terrain and changes nothing in it.
- A retaining wall puts both its faces into the terrain, each at the level of
  the ground on its own side.
- A wall or kerb is laid on the finished terrain like a placed line. Its
  faces would take their levels from the terrain, so putting them in changes
  the triangles and not the ground; `wall_faces_in_terrain` puts them in.

A building is not a solid. Its outline is a lifted outline, the terrain
inside it is cut away, and the ground inside is one flat level: the lowest
level on the outline.
"""

from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.strtree import STRtree

from .intake import CURVE_TYPES, TEXT_TYPES, Entity, ring
from .labels import HEIGHT_TAGS, HOSTS, Match, match, tops
from .levels import Spot, resample
from .params import Params
from .tin import Constraints, PointStore, Tin, straight_runs

LIFTED_OUTLINE = {"building", "road", "paving", "step", "bank"}   # outline goes into the terrain
THICK_STITCHED = {"wall", "retaining_wall", "kerb"}  # both faces can go into the terrain
PLACED_LINES = {"fence", "hedge", "boundary"}
POLYGON_CLASSES = {"building", "water"}
NUMBER = re.compile(r"[-+]?[0-9]+(?:\.[0-9]+)?")
CROWN_TAGS = {"SPREAD", "CROWN", "CANOPY", "CROWNSPREAD", "CROWNDIAMETER"}
STEM_TAGS = {"DBH", "STEM", "STEMDIA", "STEMDIAMETER", "TRUNK"}
GIRTH_TAGS = {"GIRTH"}
NUMBER_TAGS = {"NO", "NUM", "NUMBER", "TREE", "TREENO", "REF", "ID", "TAG"}

# class -> (dimension, contract default) for dimensions that always exist
DEFAULT_DIMENSIONS = {
    "wall": [("height", "wall_height_m"), ("thickness", "wall_thickness_m")],
    "retaining_wall": [("height", "wall_height_m"), ("thickness", "wall_thickness_m")],
    "fence": [("height", "fence_height_m"), ("thickness", "fence_thickness_m")],
    "hedge": [("height", "hedge_height_m"), ("width", "hedge_width_m")],
    "kerb": [("width", "kerb_width_m")],
    "tree": [("height", "tree_height_m"), ("crown_diameter", "tree_crown_diameter_m")],
}


@dataclass
class Feature:
    id: str
    cls: str
    handles: list[str]
    layer: str
    rule: str
    confidence: float
    gtype: str                       # point, polyline, polygon
    plan: list[tuple[float, float]]
    closed: bool = False
    follows: bool = False
    chain: list[int] | None = None   # terrain point indices, for stitched outlines
    points: list[tuple[float, float, float]] = field(default_factory=list)
    dims: dict[str, dict] = field(default_factory=dict)
    fixed_z: float | None = None
    # lifted outlines: in order along the line, ("core", terrain point indices) for a
    # stretch fixed by surveyed levels and ("drape", plan points) for the rest
    pieces: list[tuple[str, list]] = field(default_factory=list)
    stations: list[tuple[float, str]] = field(default_factory=list)   # (level, spot handle)
    outside: bool = False            # part of it lies beyond the surveyed ground
    # heights written beside the line: the labels matched to it in plan, then, once the line is on
    # the ground, the level of its top at each point and a record of each label used
    marks: list[Match] = field(default_factory=list)
    tops: list[float] | None = None
    height_marks: list[dict] = field(default_factory=list)
    height_run: list[str] | None = None   # the features of its run, in order, when the run has several


@dataclass
class Breakline:
    kind: str
    handles: list[str]
    chain: list[int]


def _measured(value: float, source: str) -> dict:
    return {"value": round(value, 6), "provenance": "measured", "source": source}


def _fill_defaults(f: Feature, defaults: dict) -> None:
    for dim, key in DEFAULT_DIMENSIONS.get(f.cls, []):
        if dim not in f.dims:
            f.dims[dim] = {"value": defaults[key], "provenance": "assumed", "source": f"contract:defaults.{key}"}


def _outline(e: Entity, close_gap: float) -> tuple[list[tuple[float, float]], bool]:
    pts = [(p[0], p[1]) for p in ring(e)]
    closed = e.closed
    if not closed and len(pts) > 3 and math.dist(pts[0], pts[-1]) <= close_gap:
        pts, closed = pts[:-1], True
    return pts, closed


def load_schedule(path: Path | None) -> dict[str, dict[str, str]]:
    """Tree schedule keyed by tree number. Column names are documented in
    pipeline/README.md."""
    if path is None:
        return {}
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    out = {}
    for row in rows:
        clean = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        key = next((clean[c] for c in ("tree", "tree_no", "number", "no", "ref", "id") if clean.get(c)), None)
        if key:
            out[key.upper()] = clean
    return out


def _tree_dimensions(f: Feature, anchor: Entity | None, circles: list[Entity], schedule: dict,
                     factor: float, params: Params) -> None:
    stem_unit = {"mm": 0.001, "cm": 0.01, "m": 1.0}[params.stem_attribute_unit]
    number = None
    if anchor is not None:
        for tag, raw in anchor.attribs.items():
            key = re.sub(r"[^A-Z0-9]", "", tag)
            m = NUMBER.search(raw)
            if key in NUMBER_TAGS and raw:
                number = raw.upper()
            if not m:
                continue
            v, src = float(m.group()), f"handle:{anchor.handle}"
            if key in HEIGHT_TAGS:
                f.dims["height"] = _measured(v * factor, src)
            elif key in CROWN_TAGS:
                f.dims["crown_diameter"] = _measured(v * factor, src)
            elif key in STEM_TAGS:
                f.dims["stem_diameter"] = _measured(v * stem_unit, src)
            elif key in GIRTH_TAGS:
                f.dims["stem_diameter"] = _measured(v * stem_unit / math.pi, src)
    row = schedule.get(number) if number else None
    if row:
        def cell(col: str) -> float | None:
            m = NUMBER.search(row.get(col, ""))
            return float(m.group()) if m else None

        def put(dim: str, value: float | None, col: str) -> None:
            if value is not None and dim not in f.dims:
                f.dims[dim] = _measured(value, f"schedule:{number}:{col}")

        put("height", cell("height_m"), "height_m")
        put("crown_diameter", cell("crown_diameter_m"), "crown_diameter_m")
        radii = [cell(c) for c in ("crown_n_m", "crown_e_m", "crown_s_m", "crown_w_m")]
        if all(r is not None for r in radii):
            put("crown_diameter", 2 * sum(radii) / 4, "crown_n_m")
        put("stem_diameter", cell("stem_diameter_m"), "stem_diameter_m")
        mm = cell("stem_diameter_mm")
        put("stem_diameter", None if mm is None else mm / 1000, "stem_diameter_mm")
    by_radius = sorted(circles, key=lambda c: c.radius)
    if by_radius:
        small, large = by_radius[0], by_radius[-1]
        if small.radius <= params.trunk_max_radius_m and "stem_diameter" not in f.dims:
            f.dims["stem_diameter"] = _measured(2 * small.radius, f"handle:{small.handle}")
        if large.radius > params.trunk_max_radius_m and "crown_diameter" not in f.dims:
            f.dims["crown_diameter"] = _measured(2 * large.radius, f"handle:{large.handle}")


def _trees(ents: list[Entity], schedule: dict, factor: float, params: Params, unused: list) -> list[Feature]:
    anchors = [e for e in ents if e.dxftype in ("INSERT", "POINT") and e.points]
    circles = [e for e in ents if e.dxftype == "CIRCLE"]
    for e in ents:
        if e not in anchors and e not in circles:
            unused.append((e, "not a tree marker or circle"))
    owned: dict[str, list[Entity]] = {a.handle: [] for a in anchors}
    free: list[Entity] = []
    tree = cKDTree([a.xy for a in anchors]) if anchors else None
    for c in circles:
        if tree is not None:
            d, i = tree.query(c.xy)
            if d <= c.radius:
                owned[anchors[i].handle].append(c)
                continue
        free.append(c)
    groups: list[tuple[Entity | None, list[Entity]]] = [(a, owned[a.handle]) for a in anchors]
    free.sort(key=lambda c: (c.radius, c.handle))
    taken: set[str] = set()
    for seed in free:
        if seed.handle in taken:
            continue
        members = [c for c in free if c.handle not in taken and math.dist(c.xy, seed.xy) < c.radius]
        taken.update(c.handle for c in members)
        groups.append((None, members))
    out = []
    for anchor, members in groups:
        lead = anchor or members[0]
        f = Feature(
            id=f"tree-{lead.handle}", cls="tree",
            handles=[e.handle for e in ([anchor] if anchor else []) + members],
            layer=lead.layer, rule=lead.rule, confidence=lead.confidence,
            gtype="point", plan=[lead.xy],
        )
        _tree_dimensions(f, anchor, members, schedule, factor, params)
        out.append(f)
    return out


def collect(entities: list[Entity], contract: dict, params: Params, factor: float, schedule: dict,
            other_texts: list[Entity] = ()) -> tuple[list[Feature], list[tuple[Entity, str]], list[str], list[Entity]]:
    """Turn classified entities into features. `factor` is metres per written
    unit. `other_texts` are texts another stage could not use, such as a text
    on a level layer that is not a level; one that states a height beside a
    wall, fence or hedge is matched to it like any other. Returns features,
    entities that could not be used (with the reason), problems for the build
    log, and the annotations on note layers, which are not modelled by
    design."""
    defaults = contract["defaults"]
    unused: list[tuple[Entity, str]] = []
    problems: list[str] = []
    annotations: list[Entity] = []
    feats: list[Feature] = []
    by_class: dict[str, list[Entity]] = {}
    for e in entities:
        by_class.setdefault(e.cls, []).append(e)

    def new(e: Entity, gtype: str, plan, closed=False, follows=False) -> Feature:
        f = Feature(f"{e.cls}-{e.handle}", e.cls, [e.handle], e.layer, e.rule, e.confidence,
                    gtype, plan, closed, follows)
        feats.append(f)
        return f

    # buildings: an outline only (no solid, so no height)
    for e in by_class.get("building", []):
        if e.dxftype in CURVE_TYPES:
            plan, closed = _outline(e, params.close_gap_m)
            if closed and len(plan) >= 3:
                new(e, "polygon", plan, True, True)
            else:
                unused.append((e, "open outline on a building layer"))
        else:
            unused.append((e, "not an outline on a building layer"))

    # linear classes
    for cls in ("wall", "retaining_wall", "kerb", "fence", "hedge", "boundary", "step", "bank"):
        for e in by_class.get(cls, []):
            if e.dxftype not in CURVE_TYPES or len(ring(e)) < 2:
                unused.append((e, f"not a line on a {cls} layer"))
                continue
            plan, closed = _outline(e, params.close_gap_m)
            f = new(e, "polyline", plan, closed, True)
            if e.const_width and cls not in ("boundary", "step", "bank"):
                dim = "width" if cls in ("kerb", "hedge") else "thickness"
                f.dims[dim] = _measured(e.const_width, f"handle:{e.handle}")

    # surfaces
    for cls in ("road", "paving"):
        for e in by_class.get(cls, []):
            if e.dxftype not in CURVE_TYPES or len(ring(e)) < 2:
                unused.append((e, f"not a line on a {cls} layer"))
                continue
            plan, closed = _outline(e, params.close_gap_m)
            new(e, "polygon" if closed and len(plan) >= 3 else "polyline", plan, closed and len(plan) >= 3, True)
    for e in by_class.get("water", []):
        plan, closed = _outline(e, params.close_gap_m) if e.dxftype in CURVE_TYPES else ([], False)
        if not closed or len(plan) < 3:
            unused.append((e, "not a closed outline on a water layer"))
            continue
        f = new(e, "polygon", plan, True, False)
        zs = {round(p[2], 6) for p in ring(e)}
        if len(zs) == 1 and zs != {0.0}:
            f.fixed_z = zs.pop()
            f.dims["water_level"] = _measured(f.fixed_z, f"handle:{e.handle}")
        else:
            problems.append(f"{f.id}: the survey gives no water level; the surface is placed at the lowest bank level")

    feats.extend(_trees(by_class.get("tree", []), schedule, factor, params, unused))
    for e in by_class.get("service", []):
        if e.dxftype in ("INSERT", "POINT", "CIRCLE") and e.points:
            new(e, "point", [e.xy])
        else:
            unused.append((e, "not a marker on a service layer"))

    # draped layers: laid on the finished terrain as they are drawn
    for e in by_class.get("draped", []):
        if e.dxftype in CURVE_TYPES and len(ring(e)) >= 2:
            plan, closed = _outline(e, params.close_gap_m)
            new(e, "polyline", plan, closed, True)
        elif e.dxftype in ("POINT", "INSERT") and e.points:
            new(e, "point", [e.xy])
        else:
            unused.append((e, "not a point or a line on a draped layer"))

    # A height written beside a fence, hedge or wall is read whatever layer it is on: a note layer,
    # a text another layer could not use, a text on a layer with no class, a text on a level layer
    # that is not a level. Every label
    # within reach of a line marks a height on it, so one line can carry several. What each number
    # is, and the top it gives, is settled once the line is on the ground (`label_heights`).
    notes = by_class.get("note", [])
    left_over = [e for e, _why in unused if e.dxftype in TEXT_TYPES and e.text]
    left_over += [e for e in by_class.get("unresolved", []) if e.dxftype in TEXT_TYPES and e.text]
    hosts = [f for f in feats if f.cls in HOSTS and len(f.plan) >= 2]
    lines = [shapely.LineString(f.plan + ([f.plan[0]] if f.closed else [])) for f in hosts]
    found, alone = match(notes + left_over + list(other_texts), lines, [f.cls for f in hosts],
                         params.height_label_reach_m, factor)
    for m in found:
        hosts[m.host].marks.append(m)
    labelled = {id(m.text) for m in found}
    stating = {id(t) for t in alone}
    unused = [(e, why) for e, why in unused if id(e) not in labelled]
    for e in notes:
        if id(e) in stating:
            unused.append((e, "height note with no fence, hedge or wall beside it"))
        elif id(e) not in labelled:
            annotations.append(e)

    for f in feats:
        _fill_defaults(f, defaults)
    return feats, unused, problems, annotations


def lift_lines(feats: list[Feature], spots: list[Spot], spot_index: dict[str, int], store: PointStore,
               constraints: Constraints, params: Params, problems: list[str], level_match: float) -> None:
    """Before the first triangulation: give every lifted outline the levels the
    survey marks on it, and fix into the terrain each stretch that runs between
    two marked levels.

    A level marker within `line_level_snap_m` of the line marks a level at the
    nearest point of the line. Between two marked levels no further apart
    along the line than `line_level_max_gap_m`, the line rises or falls evenly
    and becomes a fixed line in the terrain. Where the marked levels are
    further apart, or there is only one, nothing is known about the line in
    between that the surrounding ground does not say better, so that stretch
    is laid on the terrain later, in `stitch`.

    Each feature gets `pieces`: in order along the line, ("core", terrain
    point indices) for a fixed stretch and ("drape", plan points) for the rest."""
    spots = [s for s in spots if s.handle in spot_index]
    if not spots:
        return
    pts = shapely.points([(s.x, s.y) for s in spots])
    tree = STRtree(pts)
    snap, merge, max_gap = params.line_level_snap_m, params.line_level_merge_m, params.line_level_max_gap_m
    for f in feats:
        if f.cls not in LIFTED_OUTLINE or len(f.plan) < 2:
            continue
        line = shapely.LineString(f.plan + ([f.plan[0]] if f.closed else []))
        length = float(line.length)
        if length <= merge:
            continue
        found = []
        for i in sorted(tree.query(line, predicate="dwithin", distance=snap).tolist()):
            at = float(line.project(pts[i]))
            if f.closed and length - at < merge:
                at = 0.0
            found.append((at, float(line.distance(pts[i])), spots[i].handle, i))
        found.sort()
        stations: list[tuple[float, float, str, int]] = []
        for st in found:
            if stations and st[0] - stations[-1][0] <= merge:
                if abs(spots[st[3]].z - spots[stations[-1][3]].z) > level_match:
                    problems.append(f"{f.id}: two different levels are marked at one place on the line; "
                                    "the nearer marker is used")
                if st[1] < stations[-1][1]:
                    stations[-1] = st
                continue
            stations.append(st)
        n = len(stations)
        if n < 2:
            continue
        # which neighbouring marked levels are close enough to fix the line between them
        linked = [stations[i + 1][0] - stations[i][0] <= max_gap for i in range(n - 1)]
        wraps = f.closed and (length - stations[-1][0] + stations[0][0]) <= max_gap
        if not any(linked) and not wraps:
            continue
        f.stations = [(spots[i].z, h) for _at, _d, h, i in stations]

        # plan vertices by chainage
        vertices, chainage = [], 0.0
        for k, (x, y) in enumerate(f.plan):
            if k:
                chainage += math.dist(f.plan[k - 1], (x, y))
            vertices.append((chainage, x, y))

        def station_point(st) -> tuple[float, float, int | None]:
            a, d, _h, i = st
            if d <= merge:   # the marker is on the line: it is the line's own point
                return spots[i].x, spots[i].y, spot_index[spots[i].handle]
            q = line.interpolate(a)
            return float(q.x), float(q.y), None

        def core(run: list[int], closing: bool = False) -> list[int]:
            """Terrain points for the stretch through stations `run` (indices)."""
            at = [stations[i][0] for i in run]
            zs = [spots[stations[i][3]].z for i in run]
            if closing:   # the whole loop: levels are periodic along it
                span = lambda c: True
                level = lambda c: float(np.interp(c, at, zs, period=length))
            else:
                at = list(np.unwrap(np.array(at) * 2 * math.pi / length) * length / (2 * math.pi)) if f.closed else at
                lo, hi = at[0], at[-1]
                span = lambda c: lo < c < hi
                level = lambda c: float(np.interp(c, at, zs))
            items = []
            for i, a in zip(run, at):
                x, y, index = station_point(stations[i])
                items.append((a, x, y, float(spots[stations[i][3]].z), index, True))
            marks = np.array(at)
            for c, x, y in vertices:
                for cc in ((c, c + length, c - length) if f.closed and not closing else (c,)):
                    if span(cc) and float(np.abs(marks - cc).min()) > merge:
                        items.append((cc, x, y, level(cc), None, False))
            items.sort(key=lambda it: it[0])
            return [index if index is not None else store.add(x, y, z, "spot" if marked else "hard")
                    for _a, x, y, z, index, marked in items]

        def between(a0: float, a1: float) -> list[tuple[float, float]]:
            """Plan points of the line from chainage a0 to a1 (a1 may pass the end of a closed line)."""
            out = [tuple(line.interpolate(a0 % length if f.closed else a0).coords[0])]
            for c, x, y in vertices + ([(c + length, x, y) for c, x, y in vertices] if f.closed else []):
                if a0 + merge < c < a1 - merge:
                    out.append((x, y))
            out.append(tuple(line.interpolate(a1 % length if f.closed else a1).coords[0]))
            return out

        if f.closed and all(linked) and wraps:
            chain = core(list(range(n)), closing=True)
            constraints.add_chain(chain, 3, True)
            f.pieces = [("core", chain)]
            continue
        # runs of stations joined by short gaps; on a closed line start after a long gap
        order = list(range(n))
        gaps = linked + [wraps]
        if f.closed:
            start = next(i for i in range(n) if not gaps[i - 1])
            order = order[start:] + order[:start]
            gaps = gaps[start:] + gaps[:start]
        runs, run = [], [order[0]]
        for pos in range(1, n):
            if gaps[pos - 1]:
                run.append(order[pos])
            else:
                runs.append(run)
                run = [order[pos]]
        runs.append(run)
        pieces: list[tuple[str, list]] = []
        cursor = None if f.closed else 0.0           # chainage reached so far
        first_at = None
        for run in runs:
            a0, a1 = stations[run[0]][0], stations[run[-1]][0]
            if f.closed and cursor is not None and a0 < cursor:
                a0, a1 = a0 + length, a1 + length
            if a1 < a0:
                a1 += length
            if first_at is None:
                first_at = a0
            if cursor is not None and a0 - cursor > merge:
                pieces.append(("drape", between(cursor, a0)))
            if len(run) > 1:
                chain = core(run)
                constraints.add_chain(chain, 3, False)
                pieces.append(("core", chain))
                cursor = a1
            else:
                cursor = a0 if cursor is None else cursor   # a lone level fixes nothing; keep draping
                if cursor == a0 and not pieces:
                    first_at = a0
        end = (first_at + length) if f.closed else length
        if end - cursor > merge:
            pieces.append(("drape", between(cursor, end)))
        if any(kind == "core" for kind, _ in pieces):
            f.pieces = pieces
        else:
            f.stations = []


def stitch(feats: list[Feature], base: Tin, store: PointStore, constraints: Constraints,
           params: Params, problems: list[str]) -> list[Breakline]:
    """Put stitched outlines and wall faces into the terrain as constraints.

    Only the part of a line that lies on surveyed ground goes into the
    terrain. A line that runs on beyond the survey is kept as a feature, but
    the terrain is not stretched out to reach it."""
    breaklines: list[Breakline] = []
    beyond: set[str] = set()

    def add_draped(plan, closed: bool, who: str) -> tuple[list[list[int]], bool]:
        """Lay a plan line on the base terrain and constrain the runs that lie
        on it. Returns the runs and whether the whole line lies on it."""
        if len(plan) < 2:
            return [], True
        pts, inside = base.drape_flags(plan, closed)
        # a point added where the line crosses a terrain edge can fall within the tolerance of a vertex
        # of the line; of such a pair only one goes into the terrain
        keep = straight_runs(pts, store.snap, [not flag for flag in inside], store.level_match)
        seq = [(pts[k], inside[k]) for k in keep]
        if closed:
            seq.append(seq[0])
        runs: list[list[int]] = []
        run: list[int] = []
        whole = True
        for (p, p_in), (q, q_in) in zip(seq, seq[1:]):
            on_ground = p_in and q_in and base.sample((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) is not None
            if not on_ground:
                whole = False
                if len(run) > 1:
                    runs.append(run)
                run = []
                continue
            if not run:
                run = [store.add(p[0], p[1], p[2], "derived")]
            run.append(store.add(q[0], q[1], q[2], "derived"))
        if len(run) > 1:
            runs.append(run)
        if whole and closed and runs:
            runs = [runs[0][:-1]]
        for r in runs:
            constraints.add_chain(r, 0, closed and whole)
        if not whole and who not in beyond:
            beyond.add(who)
            problems.append(f"{who}: part of it lies beyond the surveyed ground; that part is not put into the "
                            "terrain and takes the level of the nearest terrain point")
        return runs, whole

    for f in feats:
        if f.cls in LIFTED_OUTLINE:
            if not f.pieces:
                runs, whole = add_draped(f.plan, f.closed, f.id)
                f.chain, f.outside = (runs[0] if whole and runs else None), not whole
                continue
            chain: list[int] = []
            whole = True
            for kind, part in f.pieces:
                if kind == "drape":
                    runs, ok = add_draped(part, False, f.id)
                    whole &= ok and bool(runs)
                    part = runs[0] if ok and runs else []
                chain += [i for i in part if not chain or i != chain[-1]]
            if f.closed and len(f.pieces) > 1 and len(chain) > 1 and chain[0] == chain[-1]:
                chain.pop()
            f.chain, f.outside = (chain if whole else None), not whole
        elif f.cls == "retaining_wall" or (f.cls in THICK_STITCHED and params.wall_faces_in_terrain):
            dim = "width" if f.cls == "kerb" else "thickness"
            half = f.dims[dim]["value"] / 2
            centre = shapely.LineString(f.plan + ([f.plan[0]] if f.closed else []))
            for side in (1, -1):
                edge = centre.offset_curve(side * half, join_style="mitre", mitre_limit=5.0)
                if edge.is_empty or edge.geom_type != "LineString":
                    problems.append(f"{f.id}: one face could not be offset from the centre line; "
                                    "it is not stitched to the terrain")
                    continue
                plan = [(x, y) for x, y in edge.coords]
                if f.cls != "retaining_wall":
                    runs, _whole = add_draped(plan, False, f.id)
                    breaklines.extend(Breakline("soft", f.handles, r) for r in runs)
                    continue
                # each face takes its level from the ground on its own side
                chain = []
                for x, y, _ in resample([(x, y, 0.0) for x, y in plan], False, params.contour_resample_m):
                    foot = centre.interpolate(centre.project(shapely.Point(x, y)))
                    d = math.hypot(x - foot.x, y - foot.y) or 1.0
                    k = params.retaining_wall_sample_offset_m / d
                    z, _inside = base.level(x + (x - foot.x) * k, y + (y - foot.y) * k)
                    chain.append(store.add(x, y, z, "hard"))
                constraints.add_chain(chain, 3, False)
                breaklines.append(Breakline("hard", f.handles, chain))
    return breaklines


def runs(feats: list[Feature], snap: float) -> list[list[tuple[Feature, bool]]]:
    """The walls, fences and hedges as they run on the ground. A surveyor
    draws one wall as several lines end to end. Lines of one class whose ends
    meet within `snap`, where no third line of that class ends, are one run.
    Each run is its lines in order, each with whether it is walked backwards.
    A line that closes on itself is a run alone."""
    hosts = [f for f in feats if f.cls in HOSTS and f.gtype != "point" and len(f.points) >= 2]
    out: list[list[tuple[Feature, bool]]] = []
    for cls in sorted({f.cls for f in hosts}):
        group = [f for f in hosts if f.cls == cls]
        ends = [(f.points[k][0], f.points[k][1]) for f in group for k in (0, -1)]
        node = list(range(len(ends)))

        def root(i: int) -> int:
            while node[i] != i:
                node[i] = node[node[i]]
                i = node[i]
            return i

        for i, j in sorted(cKDTree(ends).query_pairs(snap)):
            node[root(j)] = root(i)
        at: dict[int, list[int]] = defaultdict(list)       # node -> line ends there (line index * 2 + end)
        for e in range(len(ends)):
            at[root(e)].append(e)

        def onward(e: int) -> int | None:
            """The end of another line that meets end e, where just the two meet."""
            here = at[root(e)]
            return next(x for x in here if x != e) if len(here) == 2 and here[0] // 2 != here[1] // 2 else None

        seen: set[int] = set()
        for start in sorted(range(len(ends)), key=lambda e: (onward(e) is not None, e)):
            if start // 2 in seen:
                continue
            run, e = [], start
            while e is not None and e // 2 not in seen:
                seen.add(e // 2)
                run.append((group[e // 2], e % 2 == 1))       # entered at its last point: walked backwards
                e = onward(e ^ 1)
            out.append(run)
    return out


def label_heights(feats: list[Feature], max_height: float, snap: float,
                  problems: list[str]) -> list[tuple[Entity, str]]:
    """Once every line is on the ground: give each run of wall, fence or
    hedge the top its labels state (`labels.tops`), over all the lines of the
    run. A feature in a run with a label that could be used no longer takes a
    height from the contract defaults. Returns the labels that could not be
    used, with the reason."""
    unread: list[tuple[Entity, str]] = []
    for run in runs(feats, snap):
        marks = [m for f, _back in run for m in f.marks]
        if not marks:
            continue
        points: list[tuple[float, float, float]] = []
        spans: list[tuple[float, float]] = []          # where each line of the run starts and ends along it
        length = 0.0
        for f, back in run:
            own = f.points[::-1] if back else f.points
            start = length
            length += sum(math.dist(a[:2], b[:2]) for a, b in zip(own, own[1:]))
            spans.append((start, length))
            points += own[1:] if points else own
        points, top, chain, record, not_used, notes = tops(points, marks, max_height, snap)
        unread += not_used
        problems += [f"{run[0][0].id}: {note}" for note in notes]
        if top is None:
            continue
        ids = [f.id for f, _back in run]
        for (f, back), (a, b) in zip(run, spans):
            rows = [k for k, c in enumerate(chain) if a - snap <= c <= b + snap]
            if back:
                rows.reverse()
            if len(rows) >= 2:
                f.points, f.tops = [points[k] for k in rows], [top[k] for k in rows]
            else:   # a line with no length in plan keeps its points, at the top the run has there
                f.tops = [top[rows[0]] - points[rows[0]][2] + p[2] for p in f.points]
            f.dims.pop("height", None)
            f.height_run = ids if len(ids) > 1 else None
            f.height_marks = []
        for r in record:
            s = r.pop("s")
            f = next(f for (f, _back), (a, b) in zip(run, spans) if a - snap <= s <= b + snap)
            f.height_marks.append(r)
            f.handles.append(r["handle"])
    return unread


def finish(feats: list[Feature], final: Tin, store: PointStore, constraints: Constraints,
           problems: list[str]) -> None:
    """Give every feature its final 3D points from the finished terrain."""
    for f in feats:
        if f.chain is not None:
            f.points = [(store.x[i], store.y[i], store.z[i]) for i in constraints.expand(f.chain, f.closed)]
        elif f.gtype == "point":
            x, y = f.plan[0]
            z, inside = final.level(x, y)
            if not inside:
                problems.append(f"{f.id}: outside the surveyed terrain; level copied from the nearest terrain point")
            f.points = [(x, y, z)]
        else:
            pts, outside = final.drape(f.plan, f.closed)
            if outside and not f.outside:
                problems.append(f"{f.id}: {outside} point(s) lie outside the surveyed terrain; "
                                "their level is copied from the nearest terrain point")
            if f.cls == "water":
                z = f.fixed_z if f.fixed_z is not None else min(p[2] for p in pts)
                pts = [(x, y, z) for x, y in f.plan]
            elif f.closed and f.gtype == "polyline":
                pts = pts + [pts[0]]
            f.points = pts
        if f.cls == "building":
            # the ground inside the outline is flat, at the lowest level on the outline
            if f.stations:
                z, handle = min(f.stations)
                f.dims["pad_level"] = _measured(z, f"handle:{handle}")
            else:
                f.dims["pad_level"] = {"value": round(min(p[2] for p in f.points), 6), "provenance": "derived",
                                       "source": "terrain:lowest-level-on-outline"}
