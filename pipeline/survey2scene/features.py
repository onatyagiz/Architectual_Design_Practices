"""Feature lifting and stitching (REQ-030 to REQ-038, REQ-040).

Each classified entity becomes one feature with plan geometry, levels taken
from the terrain, and dimensions that say whether they were measured or
assumed. Stitched classes also put their outlines into the terrain as
constraints, so the object and the ground share edges. The terrain itself is
never moved to suit a feature, except at retaining walls.
"""

from __future__ import annotations

import csv
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import shapely
from scipy.spatial import cKDTree

from .intake import CURVE_TYPES, Entity, ring
from .levels import resample
from .params import Params
from .tin import Constraints, PointStore, Tin

STITCHED_OUTLINE = {"building", "road", "paving"}   # outline goes into the terrain
THICK_STITCHED = {"wall", "retaining_wall", "kerb"}  # both faces go into the terrain
PLACED_LINES = {"fence", "hedge", "boundary"}
POLYGON_CLASSES = {"building", "water"}
HEIGHT_TEXT = re.compile(r"(?i)\b(?:H|HT|HGT|HEIGHT)\s*[=:]?\s*([0-9]+(?:\.[0-9]+)?)")
NUMBER = re.compile(r"[-+]?[0-9]+(?:\.[0-9]+)?")

HEIGHT_TAGS = {"HEIGHT", "HT", "H", "HGT"}
CROWN_TAGS = {"SPREAD", "CROWN", "CANOPY", "CROWNSPREAD", "CROWNDIAMETER"}
STEM_TAGS = {"DBH", "STEM", "STEMDIA", "STEMDIAMETER", "TRUNK"}
GIRTH_TAGS = {"GIRTH"}
NUMBER_TAGS = {"NO", "NUM", "NUMBER", "TREE", "TREENO", "REF", "ID", "TAG"}

# class -> (dimension, contract default) for dimensions that always exist
DEFAULT_DIMENSIONS = {
    "building": [("height", "building_height_m")],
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


def collect(entities: list[Entity], contract: dict, params: Params, factor: float,
            schedule: dict) -> tuple[list[Feature], list[tuple[Entity, str]], list[str]]:
    """Turn classified entities into features. Returns features, entities that
    could not be used (with the reason) and problems for the build log."""
    defaults = contract["defaults"]
    unused: list[tuple[Entity, str]] = []
    problems: list[str] = []
    feats: list[Feature] = []
    by_class: dict[str, list[Entity]] = {}
    for e in entities:
        by_class.setdefault(e.cls, []).append(e)

    def new(e: Entity, gtype: str, plan, closed=False, follows=False) -> Feature:
        f = Feature(f"{e.cls}-{e.handle}", e.cls, [e.handle], e.layer, e.rule, e.confidence,
                    gtype, plan, closed, follows)
        feats.append(f)
        return f

    # buildings and their height notes
    notes = []
    for e in by_class.get("building", []):
        if e.dxftype in CURVE_TYPES:
            plan, closed = _outline(e, params.close_gap_m)
            if closed and len(plan) >= 3:
                new(e, "polygon", plan, True, True)
            else:
                unused.append((e, "open outline on a building layer"))
        elif e.dxftype in ("TEXT", "MTEXT"):
            notes.append(e)
        else:
            unused.append((e, "not an outline on a building layer"))
    buildings = [(f, shapely.Polygon(f.plan)) for f in feats if f.cls == "building"]
    for t in notes:
        m = HEIGHT_TEXT.search(t.text or "")
        host = next((f for f, poly in buildings if poly.contains(shapely.Point(t.xy))), None) if m else None
        if host is None or "height" in host.dims:
            unused.append((t, "text on a building layer that is not a height note inside an outline"))
            continue
        host.dims["height"] = _measured(float(m.group(1)) * factor, f"handle:{t.handle}")
        host.handles.append(t.handle)

    # linear classes
    for cls in ("wall", "retaining_wall", "kerb", "fence", "hedge", "boundary"):
        for e in by_class.get(cls, []):
            if e.dxftype not in CURVE_TYPES or len(ring(e)) < 2:
                unused.append((e, f"not a line on a {cls} layer"))
                continue
            plan, closed = _outline(e, params.close_gap_m)
            f = new(e, "polyline", plan, closed, True)
            if e.const_width:
                dim = "width" if cls in ("kerb", "hedge") else "thickness"
                if cls != "boundary":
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

    for f in feats:
        _fill_defaults(f, defaults)
    return feats, unused, problems


def stitch(feats: list[Feature], base: Tin, store: PointStore, constraints: Constraints,
           params: Params, problems: list[str]) -> list[Breakline]:
    """Put stitched outlines and wall faces into the terrain as constraints."""
    breaklines: list[Breakline] = []

    def add_draped(plan, closed: bool, who: str) -> list[int]:
        pts, outside = base.drape(plan, closed)
        if outside:
            problems.append(f"{who}: {outside} point(s) lie outside the surveyed terrain; "
                            "their level is copied from the nearest terrain point")
        chain = [store.add(x, y, z, "derived") for x, y, z in pts]
        constraints.add_chain(chain, 0, closed)
        return chain

    for f in feats:
        if f.cls in STITCHED_OUTLINE:
            f.chain = add_draped(f.plan, f.closed, f.id)
        elif f.cls in THICK_STITCHED:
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
                    breaklines.append(Breakline("soft", f.handles, add_draped(plan, False, f.id)))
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
            if outside:
                problems.append(f"{f.id}: {outside} point(s) lie outside the surveyed terrain; "
                                "their level is copied from the nearest terrain point")
            if f.cls == "water":
                z = f.fixed_z if f.fixed_z is not None else min(p[2] for p in pts)
                pts = [(x, y, z) for x, y in f.plan]
            elif f.closed and f.gtype == "polyline":
                pts = pts + [pts[0]]
            f.points = pts
