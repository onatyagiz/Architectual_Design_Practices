"""Step 3 of the evidence pipeline, stage 1: D3, the model reading.

Reads the copy of model.dxf in round-<n>/eval/ with ezdxf, joins its entities
to the scene features by geometry and writes evidence/model.json, in metres
in the survey frame. Decides nothing.
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/read_model.py"
TERRAIN_LAYER = "3D-TERRAIN"
INTERPOLATED_LAYER = "3D-TERRAIN-INTERPOLATED"
TOP_LEVELS_LAYER = "3D-TOP-LEVELS"


def layer_class(name: str):
    """(layer class or None, assumed flag) of a drawing layer name (D3)."""
    u = str(name).upper()
    if u in (TERRAIN_LAYER, INTERPOLATED_LAYER):
        return "terrain", False
    if u == TOP_LEVELS_LAYER:
        return "top_levels", False
    best, best_pre = None, ""
    for k in C.FEATURE_CLASSES:
        pre = "3D-" + k.upper().replace("_", "-")
        if (u == pre or u.startswith(pre + "-")) and len(pre) > len(best_pre):
            best, best_pre = k, pre
    if best is None:
        return None, False
    return best, "ASSUMED" in u[len(best_pre):]


def fail(ctx, cause, reason) -> None:
    C.write_json(ctx.evidence / "model.json", {
        "script": SCRIPT, "command": ctx.command, "spec_version": C.spec()["version"], "usable": False,
        "unusable_cause": cause, "unusable_reason": reason})
    print(f"{SCRIPT}: model not usable: {reason}")


def merge_vertices(P: np.ndarray, th: float, lm: float):
    """Merge points within th in plan and lm in Z. Returns (merged points, index of each input point)."""
    from scipy.spatial import cKDTree
    n = len(P)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    if n:
        for a, b in cKDTree(P[:, :2]).query_pairs(th):
            if abs(P[a, 2] - P[b, 2]) <= lm:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
    roots = [find(i) for i in range(n)]
    order = {}
    for r in roots:
        if r not in order:
            order[r] = len(order)
    merged = np.zeros((len(order), 3))
    for r, k in order.items():
        merged[k] = P[r]
    return merged, [order[r] for r in roots]


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    ctx.evidence.mkdir(parents=True, exist_ok=True)
    inputs, err = C.try_json(ctx.evidence / "inputs.json")
    if inputs is None:
        return fail(ctx, "evaluator-environment", f"evidence/inputs.json is not available: {err}.")
    if inputs.get("stage") != 1:
        return fail(ctx, "evaluator-environment", "read_model.py reads a stage 1 drawing; this job is stage 2.")
    if ctx.contract is None:
        return fail(ctx, "undecidable", f"The contract cannot be used: {ctx.contract_error}.")
    th, lm = ctx.c("tolerances.horizontal_m"), ctx.c("tolerances.level_match_m")
    if not isinstance(th, (int, float)) or not isinstance(lm, (int, float)):
        return fail(ctx, "undecidable", "The contract has no tolerances.horizontal_m or tolerances.level_match_m.")
    unit = (inputs.get("units") or {}).get("drawing_unit")
    if unit is None:
        return fail(ctx, "undecidable", "The drawing unit is undetermined (D1), so the drawing cannot be moved to "
                                        "the survey frame.")
    fd = C.UNIT_FACTORS[unit]
    copy = ctx.eval / "model.dxf"
    if not copy.is_file():
        return fail(ctx, "builder-input", "The delivered model round-<n>/build/model.dxf is missing.")
    import ezdxf
    try:
        doc = ezdxf.readfile(str(copy))
    except Exception as exc:
        return fail(ctx, "builder-input", f"The delivered model cannot be read: {type(exc).__name__}: {exc}.")

    entities, by_layer = [], defaultdict(Counter)
    for i, e in enumerate(doc.modelspace()):
        t = e.dxftype()
        layer = e.dxf.layer
        by_layer[layer][t] += 1
        cls, assumed = layer_class(layer)
        rec = {"i": i, "type": t, "layer": layer, "layer_class": cls, "assumed": assumed, "vertices": [],
               "closed": False, "feature_id": None, "belongs_to": [], "class_match": None}
        if t == "3DFACE":
            raw = [tuple(e.dxf.get(k)) for k in ("vtx0", "vtx1", "vtx2", "vtx3") if e.dxf.hasattr(k)]
            pts = []
            for p in raw:
                if not pts or p != pts[-1]:
                    pts.append(p)
            rec["vertices"] = [C.pt(np.array(p) * fd) for p in pts]
        elif t == "POLYLINE":
            rec["vertices"] = [C.pt(np.array(v.dxf.location) * fd) for v in e.vertices]
            rec["closed"] = bool(e.is_closed)
        elif t == "POINT":
            rec["vertices"] = [C.pt(np.array(e.dxf.location) * fd)]
        else:
            rec["unsupported"] = True
        entities.append(rec)

    # terrain
    tri_ents, not_triangles, corners = [], [], []
    for rec in entities:
        if rec["layer_class"] != "terrain":
            continue
        v = rec["vertices"]
        if rec["type"] == "3DFACE" and len(v) == 3 and len({tuple(p) for p in v}) == 3:
            tri_ents.append(rec)
            corners += v
        else:
            not_triangles.append(rec["i"])
    merged, idx = merge_vertices(np.array(corners, float).reshape(-1, 3), th, lm)
    triangles = []
    for k, rec in enumerate(tri_ents):
        triangles.append({"v": idx[3 * k: 3 * k + 3], "interpolated": rec["layer"].upper() == INTERPOLATED_LAYER,
                          "entity": rec["i"]})

    # belonging
    scene, scene_err = C.try_json(ctx.build / "scene.json")
    features_E = {}
    joined = False
    if isinstance(scene, dict) and isinstance(scene.get("features"), list) and "origin_offset" in scene:
        import shapely
        from shapely.strtree import STRtree
        try:
            off = np.array(scene["origin_offset"], float)
            feats = [f for f in scene["features"] if isinstance(f, dict)]
            geoms, kinds = [], []
            for f in feats:
                pts = np.array(f["geometry"]["points"], float).reshape(-1, 3) + off
                gtype = f["geometry"]["type"]
                kinds.append(gtype)
                if gtype == "point":
                    geoms.append(shapely.MultiPoint(pts[:, :2]) if len(pts) > 1 else shapely.Point(pts[0, :2]))
                else:
                    geoms.append(C.line_of(pts, gtype == "polygon"))
            tree = STRtree(geoms) if geoms else None
            cand = [r for r in entities if r["layer_class"] not in ("terrain", "top_levels") and r["vertices"]]
            if tree is not None and cand:
                mps = [shapely.MultiPoint(np.array(r["vertices"])[:, :2]) for r in cand]
                ei, fi = tree.query(mps, predicate="dwithin", distance=th)
                order = np.lexsort((fi, ei))
                for k in order:
                    r, f = cand[ei[k]], feats[fi[k]]
                    if (r["type"] == "POINT") != (kinds[fi[k]] == "point"):
                        continue
                    pts = shapely.points(np.array(r["vertices"])[:, :2])
                    if float(np.max(shapely.distance(geoms[fi[k]], pts))) <= th:
                        r["belongs_to"].append(f["id"])
            fclass = {f["id"]: f.get("class") for f in feats}
            features_E = {f["id"]: [] for f in feats}
            for r in entities:
                if not r["belongs_to"]:
                    continue
                same = sorted(b for b in r["belongs_to"] if fclass[b] == r["layer_class"])
                r["feature_id"] = same[0] if same else sorted(r["belongs_to"])[0]
                r["class_match"] = bool(same)
                for b in r["belongs_to"]:
                    if fclass[b] == r["layer_class"] or not same:
                        features_E[b].append(r["i"])
            # top levels
            tops = scene.get("top_levels") if isinstance(scene.get("top_levels"), list) else []
            tp = np.array([t["point"] for t in tops], float).reshape(-1, 3) + off if tops else np.zeros((0, 3))
            for r in entities:
                if r["layer_class"] == "top_levels":
                    r["top_level"] = None
                    for v in r["vertices"][:1]:
                        for k in range(len(tp)):
                            if np.hypot(*(tp[k, :2] - v[:2])) <= th and abs(tp[k, 2] - v[2]) <= lm:
                                r["top_level"] = k
                                break
            joined = True
        except Exception as exc:
            scene_err = f"scene.json could not be joined to the drawing: {type(exc).__name__}: {exc}"
            for r in entities:
                r["belongs_to"], r["feature_id"], r["class_match"] = [], None, None
            features_E = {}

    faces = [r for r in entities if r["type"] == "3DFACE"]
    out = {
        "script": SCRIPT, "command": ctx.command, "spec_version": C.spec()["version"], "usable": True,
        "drawing_unit": unit, "insunits": doc.header.get("$INSUNITS"), "dxf_version": doc.dxfversion,
        "by_layer": {k: dict(v) for k, v in sorted(by_layer.items())},
        "scene_joined": joined, "scene_error": None if joined else scene_err,
        "entities": entities,
        "terrain": {"vertices": [C.pt(p) for p in merged], "triangles": triangles, "not_triangles": not_triangles},
        "features": features_E,
        "faces_total": {"total": len(faces),
                        "by_layer_class": dict(Counter(str(r["layer_class"]) for r in faces))},
    }
    C.write_json(ctx.evidence / "model.json", out)
    print(f"{SCRIPT}: {len(entities)} entities, {len(triangles)} terrain triangles, wrote "
          f"{ctx.evidence / 'model.json'}")


if __name__ == "__main__":
    C.main_guard(main)
