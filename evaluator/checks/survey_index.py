"""Step 2 of the evidence pipeline: D2, the survey index.

Reads the survey file itself with ezdxf, the contract and the confirmed layer
map. Never reads scene.json. Writes evidence/survey_index.json, in metres in
the survey frame. Decides nothing.
"""

from __future__ import annotations

import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/survey_index.py"

KNOWN_CLASSES = set(C.FEATURE_CLASSES) | {"contour_major", "contour_minor", "spot_level", "top_level",
                                         "level_layer", "breakline", "note", "ignore"}
CONTOURS = {"contour_major", "contour_minor"}
LEVEL_TEXT = re.compile(r"^[+-]?[0-9]+\.[0-9]+$")
LABEL_TEXT = re.compile(r"^[+-]?[0-9]+(\.[0-9]+)?$")
ATTR_TAGS = {"ELEV", "ELEVATION", "LEVEL", "LVL", "Z", "HEIGHT"}
USABLE = {}
for _k in ("building", "water"):
    USABLE[_k] = ({"LWPOLYLINE", "POLYLINE", "CIRCLE", "ELLIPSE", "SPLINE"}, True)
for _k in ("wall", "retaining_wall", "fence", "hedge", "kerb", "road", "paving", "step", "bank", "boundary"):
    USABLE[_k] = (set(C.LINE_TYPES), False)
for _k in ("tree", "service"):
    USABLE[_k] = ({"INSERT", "POINT", "CIRCLE"}, False)
USABLE["draped"] = (set(C.LINE_TYPES) | {"POINT", "INSERT"}, False)


def norm_name(s) -> str:
    return str(s).upper().replace(" ", "-").replace("_", "-")


class LayerMap:
    def __init__(self, data: dict):
        self.block_rules = self._rules(data.get("block_rules"))
        self.rules = self._rules(data.get("rules"))
        self.confirmed = data.get("confirmed") is True

    @staticmethod
    def _rules(raw) -> list:
        out = []
        for r in raw or []:
            if not isinstance(r, dict):
                continue
            names = []
            for key in ("layers", "names", "any"):
                v = r.get(key)
                if isinstance(v, list):
                    names += [norm_name(n) for n in v]
            out.append((r.get("match"), names, r.get("class")))
        return out

    @staticmethod
    def _apply(rules, name):
        n = norm_name(name)
        for match, names, cls in rules:
            hit = ((match == "exact" and n in names) or (match == "prefix" and any(n.startswith(x) for x in names))
                   or (match == "keyword" and any(x in n for x in names)))
            if hit:
                return cls if cls in KNOWN_CLASSES else "unresolved"
        return None

    def derive(self, layer, block) -> str:
        if block is not None:
            c = self._apply(self.block_rules, block)
            if c is not None:
                return c
        c = self._apply(self.rules, layer)
        return c if c is not None else "unresolved"


# ---------------------------------------------------------------- flattening

def _step(r: float, sag: float) -> float:
    if r <= 0 or sag >= r:
        return math.pi / 2
    return 2.0 * math.acos(1.0 - sag / r)


def arc_points(cx, cy, r, a0, sweep, sag) -> list:
    """Points on an arc from angle a0 over a signed sweep, both ends included, with sag at most `sag`."""
    n = max(1, math.ceil(abs(sweep) / _step(r, sag * 0.98) - 1e-12))
    return [(cx + r * math.cos(a0 + sweep * k / n), cy + r * math.sin(a0 + sweep * k / n)) for k in range(n + 1)]


def bulge_points(p0, p1, b, sag) -> list:
    """Points after p0 up to and including p1 along a bulged polyline segment; all but the last are curve points."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    chord = math.hypot(dx, dy)
    if chord == 0 or b == 0:
        return [p1]
    theta = 4.0 * math.atan(b)
    r = chord / (2.0 * abs(math.sin(theta / 2.0)))
    h = r * math.cos(theta / 2.0) * (1 if b > 0 else -1)
    cx = (p0[0] + p1[0]) / 2.0 - dy / chord * h
    cy = (p0[1] + p1[1]) / 2.0 + dx / chord * h
    a0 = math.atan2(p0[1] - cy, p0[0] - cx)
    pts = arc_points(cx, cy, r, a0, theta, sag)
    return pts[1:-1] + [p1]


def flatten_polyline(verts, bulges, closed, sag):
    """(trace points, is_corner flags) of a 2D polyline with bulges, in its own plane."""
    trace, corner = [], []
    n = len(verts)
    for i in range(n):
        trace.append(verts[i])
        corner.append(True)
        if i == n - 1 and not closed:
            break
        j = (i + 1) % n
        b = bulges[i] if bulges else 0.0
        if b:
            mid = bulge_points(verts[i], verts[j], b, sag)[:-1]
            trace += mid
            corner += [False] * len(mid)
    return trace, corner


# ---------------------------------------------------------------- reading entities

def read_entity(e, fd: float, sag: float, th: float) -> dict:
    """One model-space entity. Coordinates are returned in metres; sag is in drawing units."""
    t = e.dxftype()
    rec = {"handle": C.norm_handle(e.dxf.handle), "type": t, "layer": e.dxf.layer, "block": None, "text": None,
           "attributes": None, "trace": None, "closed": False, "corners": [], "curve_points": []}
    pts3, corner, closed = None, None, False
    raw = {}     # values in drawing units, kept for the level extraction
    try:
        if t == "LINE":
            pts3 = [tuple(e.dxf.start), tuple(e.dxf.end)]
            corner = [True, True]
        elif t == "POINT":
            raw["position"] = tuple(e.dxf.location)
        elif t == "INSERT":
            raw["position"] = tuple(e.ocs().to_wcs(e.dxf.insert))
            rec["block"] = e.dxf.name
            rec["attributes"] = {a.dxf.tag: a.dxf.text for a in e.attribs}
        elif t in ("TEXT", "MTEXT"):
            if t == "TEXT":
                rec["text"] = e.dxf.text
                ocs = e.ocs()
                raw["position"] = tuple(ocs.to_wcs(e.dxf.insert))
                if e.dxf.hasattr("align_point") and (e.dxf.get("halign", 0) or e.dxf.get("valign", 0)):
                    raw["align"] = tuple(ocs.to_wcs(e.dxf.align_point))
            else:
                rec["text"] = e.plain_text()
                raw["position"] = tuple(e.dxf.insert)
        elif t == "LWPOLYLINE":
            ocs = e.ocs()
            elev = float(e.dxf.get("elevation", 0.0))
            data = list(e.get_points("xyb"))
            closed = bool(e.closed)
            tr, corner = flatten_polyline([(p[0], p[1]) for p in data], [p[2] for p in data], closed, sag)
            pts3 = [tuple(ocs.to_wcs((x, y, elev))) for x, y in tr]
            raw["elevation"] = elev
            if e.dxf.hasattr("const_width"):
                raw["const_width"] = float(e.dxf.const_width)
        elif t == "POLYLINE":
            if e.is_3d_polyline:
                pts3 = [tuple(v.dxf.location) for v in e.vertices]
                corner = [True] * len(pts3)
                closed = bool(e.is_closed)
            elif e.is_2d_polyline:
                ocs = e.ocs()
                elev = float(e.dxf.elevation[2]) if e.dxf.hasattr("elevation") else 0.0
                vs = list(e.vertices)
                closed = bool(e.is_closed)
                tr, corner = flatten_polyline([(v.dxf.location[0], v.dxf.location[1]) for v in vs],
                                              [float(v.dxf.get("bulge", 0.0)) for v in vs], closed, sag)
                pts3 = [tuple(ocs.to_wcs((x, y, elev))) for x, y in tr]
                raw["elevation"] = elev
                raw["is_2d"] = True
        elif t in ("ARC", "CIRCLE"):
            ocs = e.ocs()
            cx, cy, cz = e.dxf.center
            r = float(e.dxf.radius)
            if t == "CIRCLE":
                tr = arc_points(cx, cy, r, 0.0, 2.0 * math.pi, sag)[:-1]
                corner = [False] * len(tr)
                closed = True
                rec["centre"] = C.pt(np.array(ocs.to_wcs((cx, cy, cz))) * fd)
                rec["radius"] = C.r6(r * fd)
                raw["position"] = tuple(ocs.to_wcs((cx, cy, cz)))
            else:
                a0 = math.radians(e.dxf.start_angle)
                a1 = math.radians(e.dxf.end_angle)
                sweep = (a1 - a0) % (2.0 * math.pi) or 2.0 * math.pi
                tr = arc_points(cx, cy, r, a0, sweep, sag)
                corner = [True] + [False] * (len(tr) - 2) + [True]
            pts3 = [tuple(ocs.to_wcs((x, y, cz))) for x, y in tr]
        elif t == "ELLIPSE":
            pts3 = [tuple(v) for v in e.flattening(sag * 0.98)]
            full = abs((e.dxf.end_param - e.dxf.start_param) % (2.0 * math.pi)) < 1e-9
            closed = full
            if full and len(pts3) > 1:
                pts3 = pts3[:-1]
            corner = [False] * len(pts3)
            if not full and pts3:
                corner[0] = corner[-1] = True
        elif t == "SPLINE":
            pts3 = [tuple(v) for v in e.flattening(sag * 0.98)]
            closed = bool(e.closed)
            corner = [False] * len(pts3)
            if not closed and pts3:
                corner[0] = corner[-1] = True
    except Exception as exc:     # an entity that cannot be read has no trace; it is still listed
        rec["read_error"] = f"{type(exc).__name__}: {exc}"
        pts3 = None
    if "position" in raw:
        rec["position"] = C.pt(np.array(raw["position"], float) * fd)
        if t in ("POINT", "INSERT"):
            rec["corners"] = [rec["position"]]
    if pts3 is not None and len(pts3) >= 1:
        P = np.array(pts3, float).reshape(-1, 3) * fd
        if not closed and len(P) > 2 and math.hypot(*(P[0, :2] - P[-1, :2])) <= th:
            closed = True
        rec["trace"] = [[C.r6(p[0]), C.r6(p[1])] for p in P]
        rec["closed"] = closed
        rec["corners"] = [C.pt(p) for p, c in zip(P, corner) if c]
        rec["curve_points"] = [[C.r6(p[0]), C.r6(p[1])] for p, c in zip(P, corner) if not c]
    rec["_raw"] = raw
    return rec


def is_usable(rec: dict) -> bool:
    rule = USABLE.get(rec["derived_class"])
    if rule is None or rec["type"] not in rule[0]:
        return False
    if rec["type"] in C.LINE_TYPES:
        if not rec.get("trace") or len(rec["trace"]) < 2:
            return False
        if rule[1] and not rec["closed"]:
            return False
    return True


# ---------------------------------------------------------------- levels

def attribute_level(attrs: dict):
    """D2 block-attribute: the written number, or None."""
    if not attrs:
        return None
    tagged = [(k, v) for k, v in attrs.items() if str(k).upper() in ATTR_TAGS]
    if tagged:
        nums = []
        for _, v in tagged:
            try:
                nums.append(float(str(v).strip()))
            except ValueError:
                pass
        return nums[0] if len(tagged) == 1 and len(nums) == 1 else None
    dec = [v for v in attrs.values() if LEVEL_TEXT.match("".join(str(v).split()))]
    return float("".join(str(dec[0]).split())) if len(dec) == 1 else None


def pair_mutual(markers: list, texts: list) -> list:
    """Pairs (marker, text) in which each is the other's nearest candidate (D2)."""
    from scipy.spatial import cKDTree
    if not markers or not texts:
        return []
    M = np.array([m["_raw"]["position"][:2] for m in markers], float)
    T1 = np.array([t["_raw"]["position"][:2] for t in texts], float)
    T2 = np.array([(t["_raw"].get("align") or t["_raw"]["position"])[:2] for t in texts], float)
    mt = cKDTree(M)
    d1, i1 = mt.query(T1)
    d2, i2 = mt.query(T2)
    text_to_marker = np.where(d2 < d1, i2, i1)
    ta, tb = cKDTree(T1), cKDTree(T2)
    e1, j1 = ta.query(M)
    e2, j2 = tb.query(M)
    marker_to_text = np.where(e2 < e1, j2, j1)
    return [(markers[m], texts[int(t)]) for m, t in enumerate(marker_to_text) if int(text_to_marker[int(t)]) == m]


def extract_levels(entities: list, fd: float, fw, lm: float):
    levels = []
    conflicting, without = [], []
    need_written = [0]
    markers, texts = [], []
    contour_nolevel, labels = [], []

    def add(e, role, kind, x, y, z, enc, text_handle=None):
        levels.append({"handle": e["handle"], "text_handle": text_handle, "role": role, "kind": kind,
                       "layer": e["layer"], "x": C.r6(x), "y": C.r6(y), "z": C.r6(z), "encoding": enc})

    for e in entities:
        cls = e["derived_class"]
        role = C.ROLE_OF_CLASS.get(cls)
        if role is None:
            continue
        raw = e["_raw"]
        t = e["type"]
        line_class = cls in CONTOURS or cls == "breakline"
        if t in ("TEXT", "MTEXT"):
            content = "".join((e["text"] or "").split())
            if "position" not in raw:
                continue
            if line_class:
                if cls in CONTOURS and LABEL_TEXT.match(content):
                    labels.append(e)
            elif LEVEL_TEXT.match(content):
                texts.append(e)
            continue
        if not line_class:
            if t not in ("POINT", "INSERT", "CIRCLE") or "position" not in raw:
                continue
            x, y, z = raw["position"]
            if z != 0:
                add(e, role, "spot", x * fd, y * fd, z * fd, "3d-geometry")
                continue
            a = attribute_level(e["attributes"]) if t == "INSERT" else None
            if a is not None and a != 0:
                if fw is None:
                    need_written[0] += 1
                else:
                    add(e, role, "spot", x * fd, y * fd, a * fw, "block-attribute")
                continue
            markers.append(e)
            continue
        # contour or breakline: a line entity gives a level at each of its vertices
        if t not in C.LINE_TYPES or not e.get("trace"):
            continue
        kind = "contour_vertex" if cls in CONTOURS else "breakline_vertex"
        verts = e["corners"] if e["corners"] else [[p[0], p[1], 0.0] for p in e["trace"]]
        got = False
        if t == "LWPOLYLINE" or raw.get("is_2d"):
            if raw.get("elevation", 0.0) != 0:
                for v in verts:
                    add(e, role, kind, v[0], v[1], v[2], "elevation-property")
                got = True
        else:
            for v in verts:
                if v[2] != 0:
                    add(e, role, kind, v[0], v[1], v[2], "3d-geometry")
                    got = True
        if not got and cls in CONTOURS:
            contour_nolevel.append(e)

    # level texts for markers: within one layer, then within one derived class
    def run(groups):
        for key in sorted(groups):
            ms = [m for m in groups[key][0] if not m.get("_paired")]
            ts = [t for t in groups[key][1] if not t.get("_paired")]
            for m, t in pair_mutual(ms, ts):
                m["_paired"] = t["_paired"] = True
                if fw is None:
                    need_written[0] += 1
                    continue
                value = float("".join(t["text"].split()))
                if value == 0:
                    continue
                x, y, _ = m["_raw"]["position"]
                add(m, C.ROLE_OF_CLASS[m["derived_class"]], "spot", x * fd, y * fd, value * fw, "text", t["handle"])

    by_layer = defaultdict(lambda: ([], []))
    by_class = defaultdict(lambda: ([], []))
    for m in markers:
        by_layer[(m["derived_class"], m["layer"])][0].append(m)
        by_class[m["derived_class"]][0].append(m)
    for t in texts:
        by_layer[(t["derived_class"], t["layer"])][1].append(t)
        by_class[t["derived_class"]][1].append(t)
    run(by_layer)
    run(by_class)
    unpaired_markers = [{"handle": m["handle"], "layer": m["layer"], "type": m["type"],
                         "derived_class": m["derived_class"]} for m in markers if not m.get("_paired")]
    unpaired_texts = [{"handle": t["handle"], "layer": t["layer"], "derived_class": t["derived_class"]}
                      for t in texts if not t.get("_paired")]

    # labels for contours with no level in their geometry
    if contour_nolevel:
        import shapely
        from shapely.strtree import STRtree
        tree = STRtree([C.line_of(c["trace"], c["closed"]) for c in contour_nolevel])
        got = defaultdict(list)
        for lab in labels:
            p = shapely.Point(np.array(lab["_raw"]["position"][:2]) * fd)
            got[int(tree.nearest(p))].append(lab)
        for i, c in enumerate(contour_nolevel):
            labs = got.get(i, [])
            vals = [float("".join(l["text"].split())) for l in labs]
            vals = [v for v in vals if v != 0]
            entry = {"handle": c["handle"], "layer": c["layer"]}
            if not vals:
                without.append(entry)
            elif fw is None:
                need_written[0] += 1
                without.append(entry)
            elif (max(vals) - min(vals)) * fw > lm:
                conflicting.append({**entry, "labels": [l["handle"] for l in labs],
                                    "values": [C.r6(v * fw) for v in vals]})
            else:
                verts = c["corners"] if c["corners"] else c["trace"]
                for v in verts:
                    add(c, "contour", "contour_vertex", v[0], v[1], vals[0] * fw, "text", labs[0]["handle"])
    return levels, unpaired_markers, unpaired_texts, conflicting, without, need_written[0]


# ---------------------------------------------------------------- main

def fail(ctx, cause, reason, extra=None) -> None:
    out = {"script": SCRIPT, "command": ctx.command, "spec_version": C.spec()["version"], "usable": False,
           "unusable_cause": cause, "unusable_reason": reason, "entities": [], "levels": [],
           "building_outlines": [], "encodings": [], "unpaired_markers": [], "unpaired_texts": [],
           "contours_conflicting_labels": [], "contours_without_level": []}
    out.update(extra or {})
    C.write_json(ctx.evidence / "survey_index.json", out)
    print(f"{SCRIPT}: index not usable: {reason}")


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    ctx.evidence.mkdir(parents=True, exist_ok=True)
    if ctx.contract is None:
        return fail(ctx, "undecidable", f"The contract cannot be used: {ctx.contract_error}.")
    name = ctx.c("survey.file")
    if not isinstance(name, str):
        return fail(ctx, "undecidable", "The contract names no survey file.")
    survey = ctx.resolve(name)
    if not survey.is_file():
        return fail(ctx, "undecidable", f"The survey file {name} is missing.")
    ext = survey.suffix.lower()
    if ext == ".pdf":
        return fail(ctx, "undecidable", "The survey is a PDF, which cannot be indexed in this version (D2).")
    if ext == ".dwg":
        return fail(ctx, "evaluator-environment", "The survey is a DWG and the evaluator has no converter to DXF.")
    lm_name = ctx.c("classification.layer_map")
    lm_path = ctx.resolve(lm_name) if isinstance(lm_name, str) else None
    if lm_path is None or not lm_path.is_file():
        return fail(ctx, "undecidable", "The confirmed layer map is missing.")
    try:
        import yaml
        lm_data = yaml.safe_load(lm_path.read_text(encoding="utf-8"))
        assert isinstance(lm_data, dict)
    except Exception as exc:
        return fail(ctx, "undecidable", f"The confirmed layer map cannot be read: {exc}.")
    lmap = LayerMap(lm_data)

    import ezdxf
    try:
        doc = ezdxf.readfile(str(survey))
    except Exception:
        try:
            from ezdxf import recover
            doc, _ = recover.readfile(str(survey))
        except Exception as exc:
            return fail(ctx, "undecidable", f"The survey file cannot be read: {type(exc).__name__}: {exc}.")
    try:
        insunits = int(doc.header.get("$INSUNITS", 0))
    except (TypeError, ValueError):
        insunits = None
    units = C.units_of(ctx.contract, insunits)
    base = {"survey_file": survey.as_posix(), "layer_map_confirmed": lmap.confirmed, **units}
    if units["drawing_unit"] is None:
        return fail(ctx, "undecidable", "The drawing unit is undetermined (D1): survey.drawing_units is null and "
                                        f"the survey's $INSUNITS is {insunits}.", base)
    th = ctx.c("tolerances.horizontal_m")
    lm = ctx.c("tolerances.level_match_m")
    if not isinstance(th, (int, float)) or not isinstance(lm, (int, float)) or th <= 0:
        return fail(ctx, "undecidable", "The contract has no tolerances.horizontal_m or tolerances.level_match_m.",
                    base)
    fd = C.UNIT_FACTORS[units["drawing_unit"]]
    fw = C.UNIT_FACTORS[units["written_unit"]] if units["written_unit"] else None

    entities = []
    for e in doc.modelspace():
        rec = read_entity(e, fd, th / fd, th)
        rec["derived_class"] = lmap.derive(rec["layer"], rec["block"])
        rec["usable"] = is_usable(rec)
        entities.append(rec)

    levels, um, ut, conflicting, without, need_written = extract_levels(entities, fd, fw, lm)
    for rec in entities:
        raw = rec.pop("_raw")
        rec.pop("_paired", None)
        if "const_width" in raw:     # a dimension source T2 verifies
            rec["const_width"] = C.r6(raw["const_width"] * fd)
    outlines = [{"handle": e["handle"], "trace": e["trace"]} for e in entities
                if e["derived_class"] == "building" and e["usable"]]
    encodings = sorted({l["encoding"] for l in levels if l["role"] in ("ground", "contour")})
    out = {
        "script": SCRIPT, "command": ctx.command, "spec_version": C.spec()["version"], "usable": True,
        **base, "drawing_factor": fd, "written_factor": fw,
        "entity_count": len(entities), "entities": entities, "building_outlines": outlines,
        "levels": levels, "unpaired_markers": um, "unpaired_texts": ut,
        "contours_conflicting_labels": conflicting, "contours_without_level": without,
        "levels_needing_written_unit": need_written, "encodings": encodings,
    }
    C.write_json(ctx.evidence / "survey_index.json", out)
    print(f"{SCRIPT}: {len(entities)} entities, {len(levels)} levels, wrote {ctx.evidence / 'survey_index.json'}")


if __name__ == "__main__":
    C.main_guard(main)
