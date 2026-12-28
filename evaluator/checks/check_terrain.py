"""Terrain criteria P2, P3, P4, P6, P9, P10, P13, L8, T5. Writes evidence/terrain.json.

Reads intake.json (G4's lists, and G2's status for D9), process.json (X3, X4) and review.json (T8's
confirmed_not_ground) where the Methods name those results.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_terrain.py"
CONTOURS = ("contour_major", "contour_minor")
LEVEL_TEXT = re.compile(r"^[+-]?[0-9]+\.[0-9]+$")

P3_NONE = ("No level was withheld from any build of this job and the contours were not used as a check. This "
           "verdict contains no independent test of terrain accuracy; P2 shows only that the terrain fits the "
           "levels it was built from.")
P3_CONTOUR = ("No level was withheld from any build of this job. The only independent test of the terrain is the "
              "comparison with the contours in P9, which supports no claim of compliance with an accuracy standard.")
P3_VALIDATION = ("Terrain accuracy was measured at withheld levels in round {k}; this build repeats that one with "
                 "every level.")


def within_fraction(d0: float, d1: float, h: float) -> float:
    """Share of a piece along which |d| <= h, d running linearly from d0 to d1."""
    if d0 == d1:
        return 1.0 if abs(d0) <= h else 0.0
    t1, t2 = (-h - d0) / (d1 - d0), (h - d0) / (d1 - d0)
    lo, hi = max(0.0, min(t1, t2)), min(1.0, max(t1, t2))
    return max(0.0, hi - lo)


def other_record(path: Path, cid: str):
    """(record, details) of a criterion in another check's evidence file, or (None, None)."""
    data, _ = C.try_json(path)
    if not isinstance(data, dict):
        return None, None
    rec = next((r for r in data.get("results", []) if r.get("id") == cid), None)
    return rec, (data.get("details") or {}).get(cid)


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx)
    state = {}

    def terrain() -> C.Terrain:
        if "terrain" not in state:
            state["terrain"] = C.Terrain(d.model, d.tol("horizontal_m"))
        return state["terrain"]

    def depend_p6():
        r = state.get("P6")
        if r is None:
            raise C.Unknown("evaluator-environment", "P6, which this criterion depends on, was not decided.")
        if r["status"] != "pass":
            cause = "builder-input" if r["status"] == "fail" else r.get("unknown_cause")
            raise C.Unknown(cause, f"P6 (terrain mesh integrity) did not pass ({r['status']}); zT and the terrain "
                                   "topology of D5 are defined only when it does.")

    def outlines() -> list:
        return [o["trace"] for o in d.index["building_outlines"]]

    def gap() -> float:
        g = ctx.c("terrain.max_level_gap_m")
        if not isinstance(g, (int, float)) or isinstance(g, bool):
            raise C.Unknown("undecidable", "The contract has no terrain.max_level_gap_m.")
        return float(g)

    def deciding() -> dict:
        """P2's deciding set, and what was left out of it by rule."""
        if "deciding" in state:
            return state["deciding"]
        import shapely
        th = d.tol("horizontal_m")
        ground = d.ground_levels()
        out = {"holdout": set(), "contours": set(), "not_ground": set(), "inside": [], "off_site": []}
        off = C.off_site(d)
        if ctx.kind == "validation" and (ctx.c("validation.holdout_fraction") or 0) > 0:
            data, err = C.try_json(ctx.job / "holdout.json")
            if data is None:
                raise C.Unknown("undecidable", f"holdout.json cannot be used: {err}.")
            out["holdout"] = {C.norm_handle(h) for h in (data.get("handles", []) if isinstance(data, dict) else data)}
        if d.contours_shape_terrain() and any(l["role"] == "contour" for l in ground):
            rec, det = other_record(ctx.evidence / "intake.json", "G4")
            if rec is None or det is None or "confirmed_exclusions" not in det:
                raise C.Unknown("evaluator-environment", "G4's list of confirmed exclusions is not available in "
                                                         "evidence/intake.json.")
            out["contours"] = set(det["confirmed_exclusions"])
        if d.stage == 1:
            rec, det = other_record(ctx.evidence / "review.json", "T8")
            if det and isinstance(det.get("confirmed_not_ground"), list):
                out["not_ground"] = {C.norm_handle(h) for h in det["confirmed_not_ground"]}
        polys = [shapely.Polygon(C.trace_coords(o, True)) for o in outlines() if len(o) >= 3]
        keep = []
        for l in ground:
            h = l["handle"]
            if h in out["holdout"] or h in out["contours"]:
                continue
            if h in off:
                out["off_site"].append(h)
                continue
            if h in out["not_ground"]:
                continue
            if polys:
                p = shapely.Point(l["x"], l["y"])
                if any(pg.contains(p) and pg.exterior.distance(p) > th for pg in polys):
                    out["inside"].append(h)
                    continue
            keep.append(l)
        out["levels"] = keep
        state["deciding"] = out
        return out

    def gap_model():
        if "gap_model" not in state:
            dec = deciding()["levels"]
            state["gap_model"] = C.GapModel(np.array([[l["x"], l["y"]] for l in dec], float), gap())
        return state["gap_model"]

    # ------------------------------------------------------------------ P6
    def p6():
        d.need("contract", "model")
        th = d.tol("horizontal_m")
        thr = C.threshold(ctx, "P6", "tolerances.horizontal_m", "class_tags.terrain")
        T = terrain()
        nt = d.model["terrain"]["not_triangles"]
        ents = d.model["entities"]
        n = len(T)
        fails, fb = [], []
        if n < 1 or nt:
            fails.append(1)
            fb.append(f"(1) The terrain holds {n} triangle(s) and {len(nt)} entit(ies) that are not triangles: "
                      + C.few([f"entity {i} ({ents[i]['type']} on {ents[i]['layer']})" for i in nt]) + ".")
        sides = np.stack([np.linalg.norm((T.B - T.A)[:, :2], axis=1), np.linalg.norm((T.C - T.B)[:, :2], axis=1),
                          np.linalg.norm((T.A - T.C)[:, :2], axis=1)], axis=1) if n else np.zeros((0, 3))
        degenerate = np.nonzero(sides.min(1) <= th)[0].tolist() if n else []
        facing_down = np.nonzero(T.area2 <= 0)[0].tolist() if n else []
        covered = []
        pts = [("vertex", i, T.V[i]) for i in range(len(T.V))] + [("centroid", i, T.centroid[i]) for i in range(n)]
        for kind, i, p in pts:
            inside = T.strictly_containing(float(p[0]), float(p[1]))
            if len(inside) >= 2:
                covered.append({"point": kind, "index": i, "at": C.pt(p[:2]), "triangles": inside[:6]})
        hanging = []
        tris = T.T.tolist()
        for v in range(len(T.V)):
            x, y = float(T.V[v, 0]), float(T.V[v, 1])
            for t in T._cands(x, y):
                a, b, c = tris[t]
                if v in (a, b, c):
                    continue
                for u, w in ((a, b), (b, c), (c, a)):
                    ux, uy, wx, wy = T.V[u, 0], T.V[u, 1], T.V[w, 0], T.V[w, 1]
                    if (C.seg_dist(x, y, ux, uy, wx, wy) <= th and math.hypot(x - ux, y - uy) > th
                            and math.hypot(x - wx, y - wy) > th):
                        hanging.append({"vertex": v, "at": C.pt(T.V[v]), "triangle": t})
                        break
                else:
                    continue
                break
        if degenerate:
            fails.append(2)
            fb.append(f"(2) degenerate: {len(degenerate)} triangle(s) have two corners within {th} m of each other "
                      "in plan, at " + C.few([C.en(*T.centroid[i][:2]) + f" (triangle {i})" for i in degenerate], 6)
                      + ".")
        if facing_down:
            fails.append(3)
            fb.append(f"(3) facing_down: {len(facing_down)} triangle(s) do not run counter-clockwise in plan, at "
                      + C.few([C.en(*T.centroid[i][:2]) + f" (triangle {i})" for i in facing_down], 6)
                      + ". Likely cause: faces written clockwise.")
        if covered:
            fails.append(4)
            fb.append(f"(4) covered_twice: {len(covered)} point(s) lie inside more than one triangle, at "
                      + C.few([C.en(*c["at"]) for c in covered], 6) + ".")
        if hanging:
            fails.append(5)
            fb.append(f"(5) hanging_vertices: {len(hanging)} vertex(es) lie on an edge of a triangle they are not a "
                      "corner of, at " + C.few([C.en(*h["at"][:2]) for h in hanging], 6)
                      + ". Likely cause: a line split on one side only.")
        m = {"triangles": n, "vertices": len(T.V), "not_triangles": len(nt), "degenerate": len(degenerate),
             "facing_down": len(facing_down), "covered_twice": len(covered), "hanging_vertices": len(hanging),
             "conditions_failing": fails}
        aff = sorted({f"triangle:{i}" for i in degenerate + facing_down}
                     | {f"triangle:{t}" for c in covered for t in c["triangles"]}
                     | {f"triangle:{h['triangle']}" for h in hanging} | {f"entity:{i}" for i in nt})
        rec = C.record("P6", "fail" if fails else "pass", m, thr, affected=aff, feedback=" ".join(fb))
        state["P6"] = rec
        return rec, {"not_triangles": nt, "degenerate": degenerate, "facing_down": facing_down,
                     "covered_twice": covered, "hanging_vertices": hanging}

    def p6_wrapped():
        try:
            return p6()
        except C.Unknown as u:
            state["P6"] = C.unknown("P6", u.cause, u.reason)
            raise

    # ------------------------------------------------------------------ P2
    def p2():
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "index", "model")
        depend_p6()
        decimated = d.scene["terrain"].get("decimated") is True
        tol_name = "terrain_decimation_m" if decimated else "terrain_fit_m"
        tol = d.tol(tol_name)
        thr = C.threshold(ctx, "P2", "tolerances.terrain_fit_m", "tolerances.terrain_decimation_m",
                          "terrain.max_level_gap_m")
        dec = deciding()
        levels = dec["levels"]
        m = {"inside_buildings": len(dec["inside"]), "off_site": len(dec["off_site"]),
             "confirmed_not_ground_left_out": len(dec["not_ground"]),
             "tolerance_applied": f"tolerances.{tol_name}"}
        if not levels:
            raise C.Unknown("undecidable", "The deciding set is empty: the survey gives no ground level to compare "
                                           "the terrain with.", m)
        T = terrain()
        rows, outside = [], []
        for l in levels:
            z = T.zt(l["x"], l["y"])
            if z is None:
                outside.append(l)
            else:
                rows.append((l, z, z - l["z"]))
        beyond, outside_mesh = [], []
        if outside:
            g = gap()
            xy = np.array([[l["x"], l["y"]] for l in levels], float)
            tree = cKDTree(xy)
            index_of = {id(l): i for i, l in enumerate(levels)}
            for l in outside:
                i = index_of[id(l)]
                near = [k for k in tree.query_ball_point(xy[i], g) if k != i]
                reachable = False
                for a in range(len(near)):
                    da = np.hypot(*(xy[near[a + 1:]] - xy[near[a]]).T) if near[a + 1:] else np.zeros(0)
                    if (da <= g).any():
                        reachable = True
                        break
                (outside_mesh if reachable else beyond).append(l)
        state["beyond_terrain"] = len(beyond)

        def stats(items):
            r = np.array([x[2] for x in items], float)
            return {"n": len(r), "max_abs_residual": C.r6(np.abs(r).max()) if len(r) else None,
                    "rms": C.r6(math.sqrt(float((r * r).mean()))) if len(r) else None}

        by_kind, by_layer = defaultdict(list), defaultdict(list)
        for x in rows:
            by_kind[x[0]["kind"]].append(x)
            by_layer[x[0]["layer"]].append(x)
        viol = [x for x in rows if abs(x[2]) > tol]
        m.update({"fit": stats(rows), "fit_by_kind": {k: stats(v) for k, v in by_kind.items()},
                  "fit_by_layer": {k: stats(v) for k, v in by_layer.items()},
                  "deciding_set": len(levels), "violations": len(viol), "outside_mesh": len(outside_mesh),
                  "beyond_terrain": len(beyond)})
        det = {"violations": [{"handle": l["handle"], "kind": l["kind"], "layer": l["layer"],
                               "at": [l["x"], l["y"]], "survey_level": l["z"], "mesh_level": C.r6(z),
                               "residual": C.r6(r), "encoding": l["encoding"]} for l, z, r in viol],
               "outside_mesh": [{"handle": l["handle"], "layer": l["layer"], "at": [l["x"], l["y"]],
                                 "survey_level": l["z"]} for l in outside_mesh],
               "beyond_terrain": [l["handle"] for l in beyond], "inside_buildings": dec["inside"],
               "off_site": dec["off_site"],
               "left_out_confirmed_not_ground": sorted(dec["not_ground"])}
        fb = []
        if viol or outside_mesh:
            fb.append(f"The tolerance applied is {tol} m (tolerances.{tol_name}); n = {len(rows)} levels measured. "
                      f"{len(viol)} level(s) miss the terrain by more than the tolerance and {len(outside_mesh)} "
                      f"lie outside the mesh. beyond_terrain {len(beyond)}, inside_buildings {len(dec['inside'])}, "
                      f"off_site {len(dec['off_site'])}.")
            if viol:
                signs = {1 if r > 0 else -1 for _, _, r in viol}
                worst = sorted(viol, key=lambda x: -abs(x[2]))
                fb.append("Violating levels: " + C.few(
                    [f"handle {l['handle']} ({l['kind']}, layer {l['layer']}) at {C.en(l['x'], l['y'])}: survey "
                     f"{l['z']:.3f}, mesh {z:.3f}, residual {r:+.4f} m" for l, z, r in worst], 8) + ".")
                fb.append("The residuals share one sign." if len(signs) == 1 else "The residuals have both signs.")
                fw = d.index.get("written_factor")
                for l, z, r in worst[:8]:
                    if l["encoding"] != "text" or not fw:
                        continue
                    best = None
                    for e in d.index["entities"]:
                        if (e["layer"] == l["layer"] and e["type"] in ("TEXT", "MTEXT") and e.get("position")
                                and e["handle"] != l.get("text_handle")
                                and LEVEL_TEXT.match("".join((e.get("text") or "").split()))
                                and abs(float("".join(e["text"].split())) * fw - z) <= tol):
                            dist = math.hypot(e["position"][0] - l["x"], e["position"][1] - l["y"])
                            if best is None or dist < best[0]:
                                best = (dist, e)
                    if best:
                        fb.append(f"For handle {l['handle']} the text '{best[1]['text']}' (handle "
                                  f"{best[1]['handle']}, {best[0]:.2f} m away) matches the mesh: the marker may be "
                                  "paired with another text.")
            if outside_mesh:
                fb.append("Outside the mesh: " + C.few(
                    [f"handle {l['handle']} (layer {l['layer']}) at {C.en(l['x'], l['y'])}, level {l['z']:.3f}"
                     for l in outside_mesh], 8) + ". Likely cause: level left out or mesh trimmed inside the "
                                                  "surveyed area.")
        aff = [f"handle:{l['handle']}" for l, _, _ in viol] + [f"handle:{l['handle']}" for l in outside_mesh]
        return C.record("P2", "fail" if (viol or outside_mesh) else "pass", m, thr, affected=aff,
                        feedback=" ".join(fb)), det

    # ------------------------------------------------------------------ P4
    def p4():
        import shapely
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "index", "model")
        depend_p6()
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        thr = C.threshold(ctx, "P4", "tolerances.flat_gradient", "survey.line_level_reach_m",
                          "tolerances.level_match_m", "tolerances.horizontal_m")
        T = terrain()
        zs = np.stack([T.A[:, 2], T.B[:, 2], T.C[:, 2]], axis=1)
        wlm = int(((zs.max(1) - zs.min(1)) <= lm).sum())
        m = {"triangles": len(T), "within_level_match": wlm}
        fg = ctx.c("tolerances.flat_gradient")
        if not isinstance(fg, (int, float)) or isinstance(fg, bool):
            raise C.Unknown("undecidable", "The contract has no tolerances.flat_gradient, so no slope decides "
                                           "which triangles are flat.", m)
        R, from_field = d.reach()
        slope = np.hypot(T.gx, T.gy)
        flat = np.nonzero(slope <= fg)[0]
        levels = [l for l in d.ground_levels() if l["kind"] in ("spot", "breakline_vertex")]
        tree, xy = C.level_tree(levels)
        lz = np.array([l["z"] for l in levels], float)
        water = [shapely.Polygon(C.trace_coords(e["trace"], True)) for e in d.index["entities"]
                 if e["derived_class"] == "water" and e["usable"] and len(e["trace"]) >= 3]
        off = d.offset
        areas = []
        for a in d.scene["terrain"].get("level_areas") or []:
            p = np.array(a, float).reshape(-1, 3) + off
            if len(p) >= 3:
                areas.append(shapely.Polygon(p[:, :2]))
        unsupported, declared_only = [], []
        for t in flat.tolist():
            ok = False
            if tree is not None:
                for v in T.T[t]:
                    for k in tree.query_ball_point(T.V[v, :2], R):
                        if abs(lz[k] - T.V[v, 2]) <= lm:
                            ok = True
                            break
                    if ok:
                        break
            cen = shapely.Point(T.centroid[t, :2])
            if not ok and any(w.contains(cen) for w in water):
                ok = True
            if not ok:
                unsupported.append(t)
                if any(a.contains(cen) for a in areas):
                    declared_only.append(t)
        # pits
        boundary_v = set()
        for (u, v), ts in T.edge_tris.items():
            if len(ts) == 1:
                boundary_v.update((u, v))
        gtree, _ = C.level_tree(d.ground_levels())
        pits = []
        for v, nb in T.adj.items():
            if v in boundary_v or not nb:
                continue
            if all(T.V[v, 2] < T.V[w, 2] for w in nb):
                if gtree is None or not gtree.query_ball_point(T.V[v, :2], th):
                    pits.append(v)
        area = float(T.plan_area[unsupported].sum()) if unsupported else 0.0
        m.update({"flat": len(flat), "flat_unsupported": len(unsupported), "flat_unsupported_area_m2": C.r6(area),
                  "declared_only": len(declared_only), "pits": len(pits),
                  "R": R, "R_from": "survey.line_level_reach_m" if from_field else "tolerances.horizontal_m"})
        fb = ""
        groups = []
        if unsupported:
            byz = defaultdict(list)
            for t in unsupported:
                byz[round(float(T.centroid[t, 2]), 3)].append(t)
            for z, ts in sorted(byz.items()):
                cen = T.centroid[ts].mean(0)
                groups.append({"level": z, "count": len(ts), "centre": C.pt(cen[:2]),
                               "plan_area_m2": C.r6(T.plan_area[ts].sum())})
            fb = (f"{len(unsupported)} flat triangle(s) (slope at most {fg}), {area:.1f} m2 in plan, lie where the "
                  f"survey declares no level area. By level: " + C.few(
                      [f"{g['count']} at level {g['level']} around {C.en(*g['centre'])}" for g in groups], 8)
                  + f". declared_only {len(declared_only)}. Likely cause: "
                  + ("level area declared without survey support." if declared_only else "cause not determined."))
        return C.record("P4", "fail" if unsupported else "pass", m, thr,
                        affected=[f"triangle:{t}" for t in unsupported], feedback=fb), {
            "flat_unsupported": unsupported, "declared_only": declared_only, "groups": groups,
            "pits": [{"vertex": v, "at": C.pt(T.V[v])} for v in pits]}

    # ------------------------------------------------------------------ P9
    def p9():
        import shapely
        from shapely.strtree import STRtree
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "P9", "survey.contours_use", "survey.contour_interval_m",
                          "tolerances.contour_check_min_share", "tolerances.level_match_m",
                          "tolerances.horizontal_m")
        if d.contours_shape_terrain():
            return C.record("P9", "not_applicable", {"contours_use": ctx.c("survey.contours_use") or "absent"},
                            thr), {}
        zs = defaultdict(list)
        for l in d.index["levels"]:
            if l["role"] == "contour":
                zs[l["handle"]].append(l["z"])
        if zs:
            rec, det = other_record(ctx.evidence / "intake.json", "G4")
            if rec is None:
                raise C.Unknown("evaluator-environment", "G4's result is not available in evidence/intake.json.")
            if rec["status"] == "unknown":
                raise C.Unknown(rec.get("unknown_cause"), "G4, whose interval test P9 uses, is unknown: "
                                + str(rec.get("reason_unknown")))
            bad = set((det or {}).get("off_interval", [])) | set((det or {}).get("mixed", []))
        else:
            bad = set()
        Cset = [d.by_handle[h] for h in zs if h not in bad and d.by_handle[h].get("trace")]
        if not Cset:
            return C.record("P9", "not_applicable", {"contours_compared": 0}, thr), {}
        depend_p6()
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        interval = d.field("survey.contour_interval_m")
        h = interval / 2.0
        min_share = ctx.c("tolerances.contour_check_min_share")
        if not isinstance(min_share, (int, float)) or isinstance(min_share, bool):
            raise C.Unknown("undecidable", "The contract has no tolerances.contour_check_min_share.")
        T = terrain()
        level = {e["handle"]: float(np.mean(zs[e["handle"]])) for e in Cset}
        # (1) contour vertices in the terrain
        lines = [C.line_of(e["trace"], e["closed"]) for e in Cset]
        ctree = STRtree(lines)
        vpts = shapely.points(T.V[:, :2])
        vi, ci = ctree.query(vpts, predicate="dwithin", distance=th)
        gtree, _ = C.level_tree(d.ground_levels())
        fixed = [C.line_of(e["trace"], e["closed"]) for e in d.index["entities"]
                 if e["derived_class"] in C.FIXED_LINE and e["usable"]]
        ftree = STRtree(fixed) if fixed else None
        in_terrain = {}
        for v, c in zip(vi.tolist(), ci.tolist()):
            if v in in_terrain or abs(T.V[v, 2] - level[Cset[c]["handle"]]) > lm:
                continue
            if gtree is not None and gtree.query_ball_point(T.V[v, :2], th):
                continue
            if ftree is not None and len(ftree.query(vpts[v], predicate="dwithin", distance=th)):
                continue
            in_terrain[v] = Cset[c]["handle"]
        claimed = [C.norm_handle(x) for x in (d.scene["terrain"].get("inputs") or {}).get("contours", [])]
        contours_in_terrain = len(in_terrain) + len(claimed)
        # (2) comparison along the contours
        P, Qs, owner = [], [], []
        whole = 0.0
        for k, e in enumerate(Cset):
            c = C.trace_coords(e["trace"], e["closed"])
            if len(c) < 2:
                continue
            P.append(c[:-1])
            Qs.append(c[1:])
            owner += [k] * (len(c) - 1)
            whole += float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum())
        P, Qs = np.vstack(P), np.vstack(Qs)
        params = T.drape_params(P, Qs)
        per = defaultdict(lambda: {"length": 0.0, "within": 0.0, "max": 0.0, "max_at": None, "sum_d": 0.0})
        tot_len = tot_within = sum_d = 0.0
        gmax, gmax_at, gmax_h = 0.0, None, None
        for s in range(len(P)):
            ts = params[s]
            p, q = P[s], Qs[s]
            seg_len = float(np.hypot(*(q - p)))
            if seg_len <= 0:
                continue
            handle = Cset[owner[s]]["handle"]
            lev = level[handle]
            pts = [p + t * (q - p) for t in ts]
            zt = [T.zt(float(x), float(y)) for x, y in pts]
            for a in range(len(ts) - 1):
                mid = (pts[a] + pts[a + 1]) / 2.0
                if T.zt(float(mid[0]), float(mid[1])) is None or zt[a] is None or zt[a + 1] is None:
                    continue
                ln = (ts[a + 1] - ts[a]) * seg_len
                d0, d1 = zt[a] - lev, zt[a + 1] - lev
                w = within_fraction(d0, d1, h) * ln
                row = per[handle]
                row["length"] += ln
                row["within"] += w
                row["sum_d"] += (d0 + d1) / 2.0 * ln
                tot_len += ln
                tot_within += w
                sum_d += (d0 + d1) / 2.0 * ln
                for dv, at in ((d0, pts[a]), (d1, pts[a + 1])):
                    if abs(dv) > row["max"]:
                        row["max"], row["max_at"], row["max_signed"] = abs(dv), C.pt(at), dv
                    if abs(dv) > gmax:
                        gmax, gmax_at, gmax_h = abs(dv), C.pt(at), handle
        m = {"contours": len(Cset), "contours_compared": len(per), "compared_length_m": C.r6(tot_len),
             "compared_length_share": C.r6(tot_len / whole) if whole else None,
             "contours_in_terrain": contours_in_terrain, "h": h}
        if tot_len <= 0:
            raise C.Unknown("undecidable", "No compared piece exists: no part of a contour lies over the terrain.",
                            m)
        share = tot_within / tot_len
        by_contour = {hd: {"share_within": C.r6(r["within"] / r["length"]), "length_m": C.r6(r["length"]),
                           "max_difference_m": C.r6(r["max"]), "max_at": r["max_at"], "level": level[hd]}
                      for hd, r in per.items() if r["length"] > 0}
        below = sorted((hd for hd, r in by_contour.items() if r["share_within"] < min_share),
                       key=lambda hd: by_contour[hd]["share_within"])
        m.update({"share_within": C.r6(share), "max_difference_m": C.r6(gmax), "max_at": gmax_at,
                  "max_contour": f"handle:{gmax_h}" if gmax_h else None, "mean_difference_m": C.r6(sum_d / tot_len),
                  "contours_below_threshold": len(below)})
        fail = share < min_share or contours_in_terrain > 0
        fb = ""
        if fail:
            fb = (f"{share * 100:.1f}% of {tot_len:.1f} m of contour lies within {h} m of the terrain; the contract "
                  f"asks for {min_share * 100:.0f}%. The compared length is {m['compared_length_share'] * 100:.0f}% "
                  f"of the whole contour length. The largest difference is {gmax:.2f} m at "
                  f"{C.en(*gmax_at[:2]) if gmax_at else 'n/a'} on the {level.get(gmax_h)} m contour (handle "
                  f"{gmax_h}). {len(below)} contour(s) fall below the threshold on their own: " + C.few(
                      [f"handle {hd} (level {by_contour[hd]['level']}, share {by_contour[hd]['share_within']}, "
                       f"largest {by_contour[hd]['max_difference_m']} m at {by_contour[hd]['max_at']})"
                       for hd in below], 6) + f". contours_in_terrain {contours_in_terrain}"
                  + (": terrain vertices on a contour at " + C.few(
                      [C.en(*T.V[v][:2]) for v in in_terrain], 6) if in_terrain else "")
                  + (f"; the scene lists {len(claimed)} contour(s) as terrain inputs" if claimed else "")
                  + ". Likely cause: " + ("contours used in a build that should only check against them."
                                          if contours_in_terrain else "cause not determined."))
        aff = [f"handle:{hd}" for hd in below] + sorted({f"handle:{hd}" for hd in in_terrain.values()})
        rec = C.record("P9", "fail" if fail else "pass", m, thr, affected=aff, feedback=fb)
        state["P9"] = rec
        return rec, {"by_contour": by_contour, "contours_in_terrain_vertices": [
            {"vertex": v, "at": C.pt(T.V[v]), "contour": hd} for v, hd in in_terrain.items()],
            "scene_inputs_contours": claimed}

    # ------------------------------------------------------------------ P3
    def p3():
        d.need("contract")
        thr = C.threshold(ctx, "P3", "tolerances.terrain_rmse_m", "tolerances.terrain_max_error_m",
                          "validation.min_checkpoints_for_claim", "validation.holdout_fraction",
                          "tolerances.horizontal_m")
        frac = d.field("validation.holdout_fraction")
        if ctx.kind == "delivery" or frac == 0:
            x4, _ = other_record(ctx.evidence / "process.json", "X4")
            p9r = state.get("P9")
            if x4 is not None and x4.get("status") == "pass":
                test, text = f"validation-round-{ctx.round - 1}", P3_VALIDATION.format(k=ctx.round - 1)
            elif p9r is not None and p9r["status"] in ("pass", "fail"):
                test, text = "contour-check", P3_CONTOUR
            else:
                test, text = "none", P3_NONE
            return C.record("P3", "not_applicable", {"withheld_levels": 0, "independent_accuracy_test": test}, thr,
                            feedback=text), {}
        from scipy.spatial import cKDTree
        d.need("scene", "index", "model")
        depend_p6()
        x3, _ = other_record(ctx.evidence / "process.json", "X3")
        if x3 is None:
            raise C.Unknown("evaluator-environment", "X3's result is not available in evidence/process.json.")
        if x3["status"] != "pass":
            raise C.Unknown("builder-input" if x3["status"] == "fail" else x3.get("unknown_cause"),
                            f"X3 (the withheld levels are the selector's) did not pass ({x3['status']}).")
        data, err = C.try_json(ctx.job / "holdout.json")
        if data is None:
            raise C.Unknown("undecidable", f"holdout.json cannot be used: {err}.")
        held = {C.norm_handle(h) for h in (data.get("handles", []) if isinstance(data, dict) else data)}
        th = d.tol("horizontal_m")
        cps = [l for l in d.index["levels"] if l["handle"] in held]
        n = len(cps)
        if n == 0:
            raise C.Unknown("undecidable", "No level is withheld: holdout.json names no level of the survey.")
        T = terrain()
        # source vertices that are not withheld: every corner and trace point of entities that are not checkpoints
        src = [c[:2] for e in d.index["entities"] if e["handle"] not in held
               for c in (e.get("corners") or []) + (e.get("trace") or [])]
        stree = cKDTree(np.array(src, float)) if src else None
        leaks, errors, outside = [], [], []
        for l in cps:
            if T.kd2.query_ball_point([l["x"], l["y"]], th) and not (
                    stree is not None and stree.query_ball_point([l["x"], l["y"]], th)):
                leaks.append(l["handle"])
            z = T.zt(l["x"], l["y"])
            if z is None:
                outside.append(l["handle"])
            else:
                errors.append((l, z - l["z"]))
        e = np.array([x[1] for x in errors], float)
        rmse = math.sqrt(float((e * e).mean())) if len(e) else None
        mx = float(np.abs(e).max()) if len(e) else None
        t_rmse, t_max = d.tol("terrain_rmse_m"), d.tol("terrain_max_error_m")
        minimum = d.field("validation.min_checkpoints_for_claim")
        indicative = n < minimum
        fail = bool(leaks or outside or (mx is not None and mx > t_max) or (rmse is not None and rmse > t_rmse))
        over = [(l, er) for l, er in errors if abs(er) > t_max]
        m = {"n": n, "rmse": C.r6(rmse) if rmse is not None else None, "max": C.r6(mx) if mx is not None else None,
             "leak_count": len(leaks), "outside_mesh": len(outside), "withheld_levels": n}
        fb = ""
        if fail:
            fb = (f"n = {n} checkpoints; RMSE {rmse} m against {t_rmse} m; MAX {mx} m against {t_max} m; "
                  f"{'indicative' if indicative else 'not indicative'}. Over the maximum: " + C.few(
                      [f"handle {l['handle']} at {C.en(l['x'], l['y'])}: {er:+.3f} m" for l, er in over], 8)
                  + f". Leaks: {leaks or 'none'}. Outside the mesh: {outside or 'none'}.")
        return C.record("P3", "fail" if fail else "pass", m, thr,
                        affected=[f"handle:{l['handle']}" for l, _ in over] + [f"handle:{h}" for h in leaks + outside],
                        feedback=fb, indicative=indicative), {"leaks": leaks, "outside": outside}

    # ------------------------------------------------------------------ P10
    def p10():
        import shapely
        d.need("contract", "index", "model")
        depend_p6()
        g = gap()
        th = d.tol("horizontal_m")
        thr = C.threshold(ctx, "P10", "terrain.max_level_gap_m", "tolerances.horizontal_m")
        T = terrain()
        topo = T.topology(g, outlines())
        state["topology"] = topo
        open_long = np.nonzero(topo["open_long"])[0].tolist()
        lines = [C.line_of(o, True) for o in outlines()]
        holes = []
        for lp in topo["loops"]:
            if not lp["hole"]:
                continue
            pts = [shapely.Point(T.V[v, :2]) for v in lp["vertices"]]
            explained = bool(lines) and all(any(ln.distance(p) <= th for ln in lines) for p in pts)
            if not explained:
                holes.append({"area_m2": C.r6(-lp["area"]), "centre": C.pt(T.V[lp["vertices"], :2].mean(0)),
                              "vertices": len(lp["vertices"])})
        closed_long = np.nonzero(topo["long"] & ~topo["open_long"])[0]
        m = {"g": g, "open_long": len(open_long), "unexplained_holes": len(holes),
             "long_not_open": int(len(closed_long)),
             "long_not_open_area_m2": C.r6(T.plan_area[closed_long].sum()) if len(closed_long) else 0.0,
             "beyond_terrain": state.get("beyond_terrain"), "boundary_loops": len(topo["loops"])}
        try:
            gm = gap_model()
            if gm.ok and len(T):
                cls = gm.classify(T.centroid[:, :2])
                m["area_outside_survey_model"] = C.r6(T.plan_area[cls == "outside"].sum())
        except C.Unknown:
            pass
        groups = C.groups_of_triangles(T, open_long)
        for grp in groups:
            ids = [int(s.split(":")[1]) for s in grp["triangles"]]
            grp["longest_side_m"] = C.r6(topo["longest"][ids].max())
        fb = ""
        if open_long or holes:
            fb = (f"g = {g} m. open_long {len(open_long)}, unexplained_holes {len(holes)}. "
                  + ("Open long triangles: " + C.few(
                      [f"{x['count']} around {C.en(*x['centre'])} (longest side {x['longest_side_m']} m)"
                       for x in groups], 8) + ". " if groups else "")
                  + ("Holes: " + C.few([f"{x['area_m2']} m2 around {C.en(*x['centre'])}" for x in holes], 8) + ". "
                     if holes else "")
                  + f"Long triangles that are not open: {m['long_not_open']} ({m['long_not_open_area_m2']} m2); "
                    f"beyond_terrain {m['beyond_terrain']}; area_outside_survey_model "
                    f"{m.get('area_outside_survey_model')} m2. Likely cause: "
                  + ("the limit of the surveyed ground not applied or applied with another value than the "
                     "contract's." if open_long else "enclosed gaps left open."))
        return C.record("P10", "fail" if (open_long or holes) else "pass", m, thr,
                        affected=[f"triangle:{t}" for t in open_long], feedback=fb), {
            "open_long_groups": groups, "unexplained_holes": holes}

    # ------------------------------------------------------------------ P13
    def p13():
        import shapely
        from shapely.strtree import STRtree
        d.need("contract", "scene", "index", "model")
        t = d.tol("horizontal_m")
        thr = C.threshold(ctx, "P13", "tolerances.horizontal_m", "survey.contours_use",
                          "defaults.wall_thickness_m", "defaults.kerb_width_m")
        T = terrain()
        n = len(T.V)
        shape = d.contours_shape_terrain()
        allowance = 0
        if shape:
            d.need("log")
            st = next((s for s in d.log.get("stages") or [] if isinstance(s, dict) and s.get("stage") == "terrain"),
                      {})
            allowance = int(st.get("repair_points") or 0)
        dec = deciding()["levels"]
        cls = np.full(n, "other", dtype=object)
        ltree, _ = C.level_tree(dec)
        vpts = shapely.points(T.V[:, :2]) if n else []
        if ltree is not None and n:
            hits = ltree.query_ball_point(T.V[:, :2], t)
            for v, hs in enumerate(hits):
                if hs:
                    cls[v] = "level"
        claims = d.claims()
        with_level = {l["handle"] for l in d.index["levels"]}

        def mark(lines, dist, name, only=("other",)):
            if not lines or not n:
                return
            tree = STRtree(lines)
            vi, _ = tree.query(vpts, predicate="dwithin", distance=dist)
            for v in set(vi.tolist()):
                if cls[v] in only:
                    cls[v] = name

        ents = d.index["entities"]
        fixed = [C.line_of(e["trace"], e["closed"]) for e in ents
                 if (e["derived_class"] in C.FIXED_LINE and e["usable"])
                 or (e["derived_class"] == "breakline" and e["handle"] in with_level and e.get("trace"))]
        mark(fixed, t, "fixed_line")

        def half(e, dim, default_field):
            fs = [f for f in claims.get(e["handle"], []) if dim in (f.get("dimensions") or {})]
            v = fs[0]["dimensions"][dim]["value"] if fs else ctx.c("defaults." + default_field)
            if not isinstance(v, (int, float)):
                raise C.Unknown("undecidable", f"The contract has no defaults.{default_field}.")
            return v / 2.0

        by_half = defaultdict(list)
        for e in ents:
            if e["derived_class"] == "retaining_wall" and e["usable"]:
                by_half[half(e, "thickness", "wall_thickness_m")].append(C.line_of(e["trace"], e["closed"]))
        for hw, lines in by_half.items():
            mark(lines, hw + t, "fixed_line")
        if shape:
            mark([C.line_of(e["trace"], e["closed"]) for e in ents
                  if e["derived_class"] in CONTOURS and e["handle"] in with_level and e.get("trace")], t, "contour")
        other = np.nonzero(cls == "other")[0].tolist()
        beside = set()
        by_half = defaultdict(list)
        for e in ents:
            if e["usable"] and e["derived_class"] == "wall":
                by_half[half(e, "thickness", "wall_thickness_m")].append(C.line_of(e["trace"], e["closed"]))
            elif e["usable"] and e["derived_class"] == "kerb":
                by_half[half(e, "width", "kerb_width_m")].append(C.line_of(e["trace"], e["closed"]))
        if other:
            opts = shapely.points(T.V[other, :2])
            for hw, lines in by_half.items():
                oi, _ = STRtree(lines).query(opts, predicate="dwithin", distance=hw + t)
                beside |= {other[i] for i in oi.tolist()}
        counts = Counter(cls.tolist())
        unaccounted = max(0, len(other) - allowance)
        m = {"vertices": n, "triangles": len(T), "level": counts.get("level", 0),
             "fixed_line": counts.get("fixed_line", 0), "contour": counts.get("contour", 0), "other": len(other),
             "other_share": C.r6(len(other) / n) if n else None, "allowance": allowance,
             "allowance_from": "build log repair_points" if shape else "zero: contours do not shape the terrain",
             "unaccounted": unaccounted, "beside_walls": len(beside)}
        rows = []
        if other:
            traced = [e for e in ents if e.get("trace") and e["derived_class"] != "ignore"]
            tree = STRtree([C.line_of(e["trace"], e["closed"]) for e in traced]) if traced else None
            for v in other:
                row = {"vertex": v, "at": C.pt(T.V[v]), "beside_wall": v in beside}
                if tree is not None:
                    k = int(tree.nearest(shapely.Point(T.V[v, :2])))
                    row["nearest_layer"] = traced[k]["layer"]
                    row["nearest_handle"] = traced[k]["handle"]
                    row["distance_m"] = C.r6(tree.geometries[k].distance(shapely.Point(T.V[v, :2])))
                rows.append(row)
        fb = ""
        if unaccounted:
            fb = (f"The terrain has {n} vertices and {len(T)} triangles: level {m['level']}, fixed_line "
                  f"{m['fixed_line']}, contour {m['contour']}, other {len(other)}. The allowance is {allowance} "
                  f"({m['allowance_from']}), so unaccounted is {unaccounted}; beside_walls {len(beside)}. Other "
                  "vertices: " + C.few([f"{C.en(*r['at'][:2])} (nearest source layer {r.get('nearest_layer')}, "
                                        f"{r.get('distance_m')} m)" for r in rows], 10)
                  + ". Likely cause: " + ("wall or kerb faces put into the terrain." if len(beside) * 2 > len(other)
                                          else "cause not determined."))
        return C.record("P13", "fail" if unaccounted else "pass", m, thr, feedback=fb), {"other": rows}

    # ------------------------------------------------------------------ L8
    def l8():
        d.need("contract", "scene", "log", "index", "model")
        depend_p6()
        g = gap()
        lm = d.tol("level_match_m")
        thr = C.threshold(ctx, "L8", "terrain.max_level_gap_m")
        T = terrain()
        topo = state.get("topology") or T.topology(g, outlines())
        long_unmarked = np.nonzero(topo["long"] & ~T.interp)[0].tolist()
        mt = C.match_triangles(d, T, lm)
        listed = set(d.scene["terrain"].get("interpolated_triangles") or [])
        differs = []
        for k in np.nonzero(T.interp)[0].tolist():
            s = mt["drawing_to_scene"][k]
            if s is None or s not in listed:
                differs.append({"drawing_triangle": k, "scene_triangle": s})
        for s in sorted(listed):
            k = mt["scene_to_drawing"][s] if 0 <= s < len(mt["scene_to_drawing"]) else None
            if k is None or not T.interp[k]:
                differs.append({"scene_triangle": s, "drawing_triangle": k})
        n_interp = int(T.interp.sum())
        area = float(T.plan_area[T.interp].sum())
        raw = json.loads((ctx.build / "build-log.json").read_text(encoding="utf-8"), parse_float=Decimal)
        st = next((s for s in raw.get("stages") or [] if isinstance(s, dict) and s.get("stage") == "terrain"), {})
        log_n = st.get("interpolated_triangles", 0)
        log_area = st.get("interpolated_area_m2", 0)
        decimals = -log_area.as_tuple().exponent if isinstance(log_area, Decimal) else 0
        half_unit = 0.5 * 10.0 ** -max(decimals, 0)
        log_differs = (1 if int(log_n) != n_interp else 0) + (1 if abs(float(log_area) - area) > half_unit else 0)
        ents = d.model["entities"]
        tri_ents = set(T.entity)
        foreign = [e["i"] for e in ents if e["layer"].upper() == "3D-TERRAIN-INTERPOLATED" and e["i"] not in tri_ents]
        m = {"interpolated_triangles": n_interp, "interpolated_area_m2": C.r6(area),
             "scene_interpolated_triangles": len(listed), "log_interpolated_triangles": int(log_n),
             "log_interpolated_area_m2": float(log_area), "long_unmarked": len(long_unmarked),
             "scene_differs": len(differs), "log_differs": log_differs, "foreign_entities": len(foreign)}
        try:
            gm = gap_model()
            if gm.ok and len(T):
                cls = gm.classify(T.centroid[:, :2])
                m["unmarked_in_gap"] = int(((cls == "gap") & ~T.interp).sum())
                m["marked_outside_gap"] = int(((cls != "gap") & T.interp & ~topo["long"]).sum())
        except C.Unknown:
            pass
        bad = long_unmarked or differs or log_differs or foreign
        groups = C.groups_of_triangles(T, long_unmarked)
        fb = ""
        if bad:
            fb = (f"The interpolated layer holds {n_interp} triangle(s), {area:.1f} m2 in plan; the scene lists "
                  f"{len(listed)}; the build log states {int(log_n)} and {float(log_area)} m2. long_unmarked "
                  f"{len(long_unmarked)}, scene_differs {len(differs)}, log_differs {log_differs}, foreign_entities "
                  f"{len(foreign)}. " + ("Long unmarked triangles: " + C.few(
                      [f"{x['count']} around {C.en(*x['centre'])}" for x in groups], 8) + ". " if groups else "")
                  + "Likely cause: " + ("interpolated triangles written to the surveyed layer."
                                        if long_unmarked or differs else "cause not determined."))
        if m.get("unmarked_in_gap") or m.get("marked_outside_gap"):
            fb += (f" unmarked_in_gap {m.get('unmarked_in_gap')}, marked_outside_gap {m.get('marked_outside_gap')}, "
                   "by the evaluator's own model of the gaps; a person should look.")
        return C.record("L8", "fail" if bad else "pass", m, thr,
                        affected=[f"triangle:{t}" for t in long_unmarked] + [f"entity:{i}" for i in foreign],
                        feedback=fb.strip()), {"long_unmarked_groups": groups, "scene_differs": differs[:500],
                                               "foreign_entities": foreign}

    # ------------------------------------------------------------------ T5
    def t5():
        d.need("contract", "scene", "index", "model")
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        thr = C.threshold(ctx, "T5", "classification.layer_map", "tolerances.horizontal_m",
                          "tolerances.level_match_m")
        T = terrain()
        confirmed = d.index.get("layer_map_confirmed") is True
        undecided = [e for e in d.index["entities"] if e["derived_class"] == "level_layer"]
        gtree, _ = C.level_tree(d.ground_levels())

        def in_terrain(role):
            out = []
            if T.kd2 is None:
                return out
            for l in d.index["levels"]:
                if l["role"] != role:
                    continue
                hit = [v for v in T.kd2.query_ball_point([l["x"], l["y"]], th) if abs(T.V[v, 2] - l["z"]) <= lm]
                if hit and not (gtree is not None and gtree.query_ball_point([l["x"], l["y"]], th)):
                    out.append(l)
            return out

        top, ign = in_terrain("top"), in_terrain("ignored")
        role_of = defaultdict(set)
        for l in d.index["levels"]:
            role_of[l["handle"]].add(l["role"])
        spots = [C.norm_handle(h) for h in (d.scene["terrain"].get("inputs") or {}).get("spot_levels", [])]
        claimed = sorted(h for h in set(spots) if role_of.get(h) and role_of[h] <= {"top", "ignored"})
        by = Counter((l["layer"], l["role"]) for l in d.index["levels"])
        m = {"layer_map_confirmed": confirmed, "undecided": len(undecided), "top_in_terrain": len(top),
             "ignored_in_terrain": len(ign), "claimed_as_ground": len(claimed),
             "levels_by_layer_and_role": {f"{k[0]} ({k[1]})": v for k, v in sorted(by.items())}}
        bad = (not confirmed) or undecided or top or ign or claimed
        fb = []
        if not confirmed:
            fb.append("(1) The layer map's confirmed key is not true. Likely cause: mapping not confirmed for this "
                      "survey.")
        if undecided:
            fb.append(f"(2) {len(undecided)} entit(ies) are on layers with no role: "
                      + ", ".join(sorted({e['layer'] for e in undecided})) + ".")
        for name, rows in (("top_in_terrain", top), ("ignored_in_terrain", ign)):
            if rows:
                fb.append(f"{name} {len(rows)}: " + C.few(
                    [f"handle {l['handle']} (layer {l['layer']}, role {l['role']}, level {l['z']}) at "
                     f"{C.en(l['x'], l['y'])}" for l in rows], 8) + ".")
        if claimed:
            fb.append(f"claimed_as_ground {len(claimed)}: " + C.few(claimed) + ".")
        aff = [f"handle:{l['handle']}" for l in top + ign] + [f"handle:{h}" for h in claimed]
        return C.record("T5", "fail" if bad else "pass", m, thr, affected=aff, feedback=" ".join(fb)), {
            "undecided_layers": sorted({e["layer"] for e in undecided}),
            "top_in_terrain": [l["handle"] for l in top], "ignored_in_terrain": [l["handle"] for l in ign],
            "claimed_as_ground": claimed}

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {
        "P6": p6_wrapped, "P2": p2, "P4": p4, "P9": p9, "P3": p3, "P10": p10, "P13": p13, "L8": l8, "T5": t5})
    C.write_evidence(ctx, "terrain.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
