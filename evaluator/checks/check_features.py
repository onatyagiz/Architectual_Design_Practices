"""Feature criteria P1, P5, P7, P8, P11, P12, T2, T7. Writes evidence/features.json.

Reads completeness.json (C1's found entities) and terrain.json (P6's result)
where the Methods name those results.
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_features.py"
NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")
T7_NA = ("The layer map identifies no coping height on a wall. Wall tops were not compared with the survey; T2 "
         "lists the walls whose height is assumed.")


def other_record(path: Path, cid: str):
    data, _ = C.try_json(path)
    if not isinstance(data, dict):
        return None, None
    rec = next((r for r in data.get("results", []) if r.get("id") == cid), None)
    return rec, (data.get("details") or {}).get(cid)


def entity_segments(e: dict) -> list:
    """Index pairs of consecutive corners of a drawing entity (cyclic for a face or a closed polyline)."""
    n = len(e["vertices"])
    if n < 2:
        return []
    pairs = [(i, i + 1) for i in range(n - 1)]
    if n > 2 and (e["type"] == "3DFACE" or e.get("closed")):
        pairs.append((n - 1, 0))
    return pairs


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx)
    state = {}

    def terrain() -> C.Terrain:
        if "terrain" not in state:
            state["terrain"] = C.Terrain(d.model, d.tol("horizontal_m"))
        return state["terrain"]

    def depend_p6():
        rec, _ = other_record(ctx.evidence / "terrain.json", "P6")
        if rec is None:
            raise C.Unknown("evaluator-environment", "P6's result is not available in evidence/terrain.json.")
        if rec["status"] != "pass":
            cause = "builder-input" if rec["status"] == "fail" else rec.get("unknown_cause")
            raise C.Unknown(cause, f"P6 (terrain mesh integrity) did not pass ({rec['status']}); zT and the terrain "
                                   "edges of D5 are defined only when it does.")

    def found() -> dict:
        """C1's found entities: handle -> id of the feature that claims it."""
        if "found" not in state:
            rec, det = other_record(ctx.evidence / "completeness.json", "C1")
            if rec is None:
                raise C.Unknown("evaluator-environment", "C1's result is not available in "
                                                         "evidence/completeness.json.")
            if rec["status"] == "unknown":
                raise C.Unknown(rec.get("unknown_cause"), "C1, which finds the source entities, is unknown: "
                                + str(rec.get("reason_unknown")))
            state["found"] = (det or {}).get("found", {})
        return state["found"]

    def feature_by_id() -> dict:
        if "fid" not in state:
            state["fid"] = {f["id"]: f for f in d.features()}
        return state["fid"]

    def found_of_class(classes) -> list:
        """(source entity, feature) for every found entity of the given classes."""
        fid = feature_by_id()
        out = []
        for h, f_id in found().items():
            e = d.by_handle.get(h)
            if e is not None and e["derived_class"] in classes and f_id in fid:
                out.append((e, fid[f_id]))
        return out

    # ------------------------------------------------------------------ P1
    def p1():
        import shapely
        d.need("contract", "scene", "index", "model")
        t, cc = d.tol("horizontal_m"), d.tol("curve_chord_m")
        thr = C.threshold(ctx, "P1", "tolerances.horizontal_m", "tolerances.curve_chord_m")
        fnd = found()
        if not fnd:
            return C.record("P1", "not_applicable", {"found_entities": 0}, thr), {}
        fid = feature_by_id()
        per_feature = defaultdict(list)
        for h, f_id in fnd.items():
            if f_id in fid and h in d.by_handle:
                per_feature[f_id].append(d.by_handle[h])
        corners_off, vertices_off, sag_fail = [], [], []
        by_class = defaultdict(lambda: Counter())
        max_sag, n_sag, n_corners, n_vertices = 0.0, 0, 0, 0
        for f_id, sources in per_feature.items():
            f = fid[f_id]
            E = d.E(f)
            segs, pts = [], []
            for e in E:
                v = e["vertices"]
                if e["type"] == "POINT":
                    pts.append(v[0][:2])
                for i, j in entity_segments(e):
                    segs.append([v[i][:2], v[j][:2]])
                if len(v) == 1 and e["type"] != "POINT":
                    pts.append(v[0][:2])
            geoms = []
            if segs:
                geoms.append(shapely.multilinestrings([segs])[0])
            if pts:
                geoms.append(shapely.MultiPoint(pts))
            M = shapely.GeometryCollection(geoms) if len(geoms) != 1 else geoms[0]
            point_geom = shapely.MultiPoint([e["vertices"][0][:2] for e in E if e["type"] == "POINT"]) \
                if any(e["type"] == "POINT" for e in E) else None
            marker = None
            if f["geometry"]["type"] == "point":
                claimed = [d.by_handle[C.norm_handle(h)] for h in f["source"]["handles"]
                           if C.norm_handle(h) in d.by_handle]
                ip = [e for e in claimed if e["type"] in ("INSERT", "POINT")]
                circ = sorted((e for e in claimed if e["type"] == "CIRCLE"), key=lambda e: e.get("radius", 0))
                marker = ip[0] if ip else (circ[0] if circ else None)
            marker_pos = None
            if marker is not None:
                marker_pos = (marker.get("centre") if marker["type"] == "CIRCLE" else marker.get("position"))
            name = f"{f['class']}:{f_id}"
            for e in sources:
                if marker is not None and e["handle"] == marker["handle"]:
                    n_corners += 1
                    dist = point_geom.distance(shapely.Point(marker_pos[:2])) if point_geom is not None else None
                    if dist is None or dist > t:
                        corners_off.append({"object": name, "handle": e["handle"], "what": "marker",
                                            "distance_m": None if dist is None else C.r6(dist),
                                            "at": marker_pos[:2]})
                        by_class[f["class"]]["corners_off"] += 1
                    continue
                cs = [c[:2] for c in e.get("corners") or []]
                if cs:
                    n_corners += len(cs)
                    dist = shapely.distance(M, shapely.points(np.array(cs, float)))
                    for k in np.nonzero(dist > t)[0]:
                        corners_off.append({"object": name, "handle": e["handle"], "what": "corner",
                                            "distance_m": C.r6(dist[k]), "at": cs[int(k)]})
                        by_class[f["class"]]["corners_off"] += 1
                cp = e.get("curve_points") or []
                if cp:
                    dist = shapely.distance(M, shapely.points(np.array(cp, float)))
                    k = int(np.argmax(dist))
                    n_sag += 1
                    max_sag = max(max_sag, float(dist[k]))
                    if dist[k] > cc:
                        sag_fail.append({"object": name, "handle": e["handle"], "sag_m": C.r6(dist[k]),
                                         "at": cp[k]})
                        by_class[f["class"]]["sag_over"] += 1
            usable = [e for e in (d.by_handle.get(C.norm_handle(h)) for h in f["source"]["handles"])
                      if e is not None and e["usable"]]
            if marker_pos is not None:
                ref = shapely.Point(marker_pos[:2])
            else:
                lines = [C.line_of(e["trace"], e["closed"]) for e in usable if e.get("trace")]
                lines += [shapely.Point(e["position"][:2]) for e in usable if not e.get("trace") and e.get("position")]
                ref = shapely.GeometryCollection(lines) if lines else None
            allv = [v[:2] for e in E for v in e["vertices"]]
            n_vertices += len(allv)
            if allv and ref is not None:
                dist = shapely.distance(ref, shapely.points(np.array(allv, float)))
                for k in np.nonzero(dist > t)[0]:
                    vertices_off.append({"object": name, "distance_m": C.r6(dist[k]), "at": allv[int(k)]})
                    by_class[f["class"]]["vertices_off"] += 1
        m = {"found_entities": len(fnd), "corners_off": len(corners_off), "corners_n": n_corners,
             "vertices_off": len(vertices_off), "vertices_n": n_vertices, "sag_over": len(sag_fail),
             "max_sag_m": C.r6(max_sag), "sag_n": n_sag, "by_class": {k: dict(v) for k, v in by_class.items()}}
        bad_objects = Counter(x["object"] for x in corners_off + vertices_off + sag_fail)
        m["by_object"] = dict(bad_objects)
        fail = bool(corners_off or vertices_off or sag_fail)
        fb = ""
        if fail:
            parts = []
            for label, rows, key in (("(a) corners_off", corners_off, "distance_m"), ("(b) sag", sag_fail, "sag_m"),
                                     ("(c) vertices_off", vertices_off, "distance_m")):
                if rows:
                    worst = max(rows, key=lambda r: r[key] or 0)
                    parts.append(f"{label}: {len(rows)} on {len({r['object'] for r in rows})} feature(s), largest "
                                 f"{worst[key]} m at {C.en(*worst['at'][:2])} on {worst['object']}"
                                 + (f" (handle {worst['handle']})" if "handle" in worst else ""))
            fb = (f"Tolerance {t} m, chord tolerance {cc} m. " + "; ".join(parts) + ". Failing features: "
                  + C.few(sorted(bad_objects), 10) + ".")
        return C.record("P1", "fail" if fail else "pass", m, thr, affected=sorted(bad_objects), feedback=fb), {
            "corners_off": corners_off[:2000], "vertices_off": vertices_off[:2000], "sag": sag_fail[:2000]}

    # ------------------------------------------------------------------ P5
    def p5():
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "P5", "tolerances.grounding_stitched_m", "tolerances.grounding_placed_m")
        feats = [f for f in d.features() if f["class"] != "water"]
        if not feats:
            return C.record("P5", "not_applicable", {"features": 0}, thr), {}
        depend_p6()
        s, p, th = d.tol("grounding_stitched_m"), d.tol("grounding_placed_m"), d.tol("horizontal_m")
        T = terrain()
        segP, segQ, seg_owner, seg_z = [], [], [], []
        base_pts = []          # (feature index, x, y, z)
        clusters = {}          # feature index -> list of (x, y, zmin, zmax) for retaining walls
        for fi, f in enumerate(feats):
            E = [e for e in d.E(f) if not (f["class"] == "building" and e["type"] == "3DFACE")]
            verts, owner = [], []
            for ei, e in enumerate(E):
                for k, v in enumerate(e["vertices"]):
                    verts.append(v)
                    owner.append((ei, k))
            if not verts:
                continue
            V = np.array(verts, float)
            # plan clusters
            label = np.arange(len(V))
            if len(V) > 1:
                for a, b in cKDTree(V[:, :2]).query_pairs(th):
                    ra, rb = label[a], label[b]
                    if ra != rb:
                        label[label == max(ra, rb)] = min(ra, rb)
            zmin = {}
            zmax = {}
            for k, lb in enumerate(label):
                zmin[lb] = min(zmin.get(lb, np.inf), V[k, 2])
                zmax[lb] = max(zmax.get(lb, -np.inf), V[k, 2])
            is_base = {owner[k]: V[k, 2] <= zmin[label[k]] for k in range(len(V))}
            seen = set()
            for k in range(len(V)):
                if is_base[owner[k]] and label[k] not in seen:
                    seen.add(label[k])
                    base_pts.append((fi, V[k, 0], V[k, 1], V[k, 2]))
            if f["class"] == "retaining_wall":
                clusters[fi] = [(V[np.nonzero(label == lb)[0][0], 0], V[np.nonzero(label == lb)[0][0], 1],
                                 zmin[lb], zmax[lb]) for lb in zmin]
            for ei, e in enumerate(E):
                v = e["vertices"]
                for i, j in entity_segments(e):
                    if is_base[(ei, i)] and is_base[(ei, j)] and v[i][:2] != v[j][:2]:
                        segP.append(v[i][:2])
                        segQ.append(v[j][:2])
                        seg_owner.append(fi)
                        seg_z.append((v[i][2], v[j][2]))
        gaps = defaultdict(list)       # feature index -> [(gap, x, y)]
        off = Counter()
        measured_any = set()
        for fi, x, y, z in base_pts:
            zt = T.zt(float(x), float(y))
            if zt is None:
                off[fi] += 1
            else:
                gaps[fi].append((z - zt, x, y))
                measured_any.add(fi)
        if segP:
            P, Qs = np.array(segP, float), np.array(segQ, float)
            params = T.drape_params(P, Qs)
            for k, ts in enumerate(params):
                fi = seg_owner[k]
                for t_ in ts[1:-1]:
                    x, y = P[k] + t_ * (Qs[k] - P[k])
                    zt = T.zt(float(x), float(y))
                    if zt is None:
                        off[fi] += 1
                    else:
                        z = seg_z[k][0] + t_ * (seg_z[k][1] - seg_z[k][0])
                        gaps[fi].append((z - zt, x, y))
        failing, by_class, off_class = [], Counter(), Counter()
        n_gaps = 0
        for fi, f in enumerate(feats):
            if off[fi]:
                off_class[f["class"]] += off[fi]
            g = gaps.get(fi, [])
            n_gaps += len(g)
            viol = None
            if f["class"] == "retaining_wall":
                for x, y, lo, hi in clusters.get(fi, []):
                    zt = T.zt(float(x), float(y))
                    if zt is not None and not (lo - s <= zt <= hi + s):
                        gap_ = (lo - zt) if zt < lo else (hi - zt)
                        if viol is None or abs(gap_) > abs(viol[0]):
                            viol = (gap_, x, y, "terrain not between base and top")
            else:
                lim = s if f["class"] in C.STITCHED else p
                rule = "stitched" if f["class"] in C.STITCHED else "placed"
                for gap_, x, y in g:
                    if abs(gap_) > lim and (viol is None or abs(gap_) > abs(viol[0])):
                        viol = (gap_, x, y, f"{rule} gap over {lim} m")
            if viol is not None:
                vals = [x[0] for x in g]
                same = bool(vals) and (max(vals) - min(vals)) <= d.tol("level_match_m")
                failing.append({"object": f"{f['class']}:{f['id']}", "class": f["class"], "rule": viol[3],
                                "largest_gap_m": C.r6(viol[0]), "at": C.pt([viol[1], viol[2]]),
                                "same_gap_everywhere": same, "points": len(g)})
                by_class[f["class"]] += 1
        no_point = [f"{f['class']}:{f['id']}" for fi, f in enumerate(feats)
                    if fi not in measured_any and not gaps.get(fi)]
        m = {"features": len(feats), "ungrounded": len(failing), "points_measured": n_gaps,
             "off_terrain": sum(off.values()), "off_terrain_by_class": dict(off_class),
             "ungrounded_by_class": dict(by_class), "features_with_no_measured_point": len(no_point)}
        fb = ""
        if failing:
            worst = sorted(failing, key=lambda r: -abs(r["largest_gap_m"]))
            fb = (f"{len(failing)} of {len(feats)} feature(s) do not sit on the terrain (stitched tolerance {s} m, "
                  f"placed tolerance {p} m); by class {dict(by_class)}. Largest: " + C.few(
                      [f"{r['object']}: {r['rule']}, gap {r['largest_gap_m']:+.3f} m at {C.en(*r['at'])}"
                       + (" (every measured point has the same gap)" if r["same_gap_everywhere"] else "")
                       for r in worst], 8)
                  + f". off_terrain {m['off_terrain']} ({dict(off_class)}); features with no measured point: "
                    f"{len(no_point)}. Likely cause: cause not determined.")
        return C.record("P5", "fail" if failing else "pass", m, thr, affected=[r["object"] for r in failing],
                        feedback=fb), {"ungrounded": failing, "features_with_no_measured_point": no_point}

    # ------------------------------------------------------------------ P7
    def p7():
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "P7", "tolerances.grounding_stitched_m", "tolerances.level_match_m")
        walls = [f for f in d.features() if f["class"] == "retaining_wall"]
        if not walls:
            return C.record("P7", "not_applicable", {"retaining_walls": 0}, thr), {}
        depend_p6()
        s, lm = d.tol("grounding_stitched_m"), d.tol("level_match_m")
        T = terrain()
        off = d.offset
        hard = [b for b in d.scene["terrain"].get("breaklines") or [] if b.get("kind") == "hard"]
        failing, rows = [], []
        for f in walls:
            hs = {C.norm_handle(h) for h in f["source"]["handles"]}
            mine = [b for b in hard if hs & {C.norm_handle(h) for h in b.get("source_handles") or []}]
            src = next((d.by_handle[h] for h in hs if h in d.by_handle and d.by_handle[h]["usable"]), None)
            real, first_unmatched = [], None
            for b in mine:
                pts = np.array(b["points"], float) + off
                ok = True
                for a, c in zip(pts[:-1], pts[1:]):
                    if not T.matched(a, c, s):
                        ok = False
                        if first_unmatched is None:
                            first_unmatched = [C.pt(a), C.pt(c)]
                        break
                if ok:
                    real.append(pts)
            passed = False
            if src is not None and len(real) >= 2:
                coords = C.trace_coords(src["trace"], src["closed"])

                def side(pts):
                    vals = []
                    for q in pts:
                        k = int(np.argmin([C.seg_dist(q[0], q[1], *coords[i], *coords[i + 1])
                                           for i in range(len(coords) - 1)]))
                        a, b_ = coords[k], coords[k + 1]
                        vals.append((b_[0] - a[0]) * (q[1] - a[1]) - (b_[1] - a[1]) * (q[0] - a[0]))
                    return np.sign(np.mean(vals))

                for i in range(len(real)):
                    for j in range(i + 1, len(real)):
                        if side(real[i]) * side(real[j]) >= 0:
                            continue
                        dd = np.linalg.norm(real[i][:, None, :2] - real[j][None, :, :2], axis=2)
                        a, b_ = np.unravel_index(int(np.argmin(dd)), dd.shape)
                        if abs(real[i][a, 2] - real[j][b_, 2]) > lm:
                            passed = True
            row = {"object": f"retaining_wall:{f['id']}", "handles": sorted(hs), "breaklines_declared": len(mine),
                   "breaklines_realised": len(real), "first_unmatched_segment": first_unmatched, "passed": passed}
            rows.append(row)
            if not passed:
                failing.append(row)
        m = {"retaining_walls": len(walls), "walls_failing": len(failing)}
        fb = ""
        if failing:
            fb = ("Retaining walls without a realised breakline on each face: " + C.few(
                [f"{r['object']} (handles {', '.join(r['handles'])}): {r['breaklines_declared']} declared, "
                 f"{r['breaklines_realised']} realised"
                 + (f", first unmatched segment {r['first_unmatched_segment']}" if r["first_unmatched_segment"]
                    else "") for r in failing], 8) + ".")
        return C.record("P7", "fail" if failing else "pass", m, thr, affected=[r["object"] for r in failing],
                        feedback=fb), {"walls": rows}

    # ------------------------------------------------------------------ P8
    def p8():
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "P8", "tolerances.level_match_m")
        waters = found_of_class({"water"})
        if not waters:
            return C.record("P8", "not_applicable", {"water_entities": 0}, thr), {}
        lm = d.tol("level_match_m")
        off = d.offset
        failing, rows = [], []
        for e, f in waters:
            zs = [c[2] for c in e.get("corners") or []] or ([e["centre"][2]] if e.get("centre") else [])
            level = None
            if zs and all(z != 0 for z in zs) and max(zs) - min(zs) <= lm:
                level = float(np.mean(zs))
            vz = [v[2] for x in d.E(f) for v in x["vertices"]]
            row = {"object": f"water:{f['id']}", "handle": e["handle"], "surveyed_level": level,
                   "lowest_vertex": min(vz) if vz else None, "highest_vertex": max(vz) if vz else None}
            bad = level is None
            if level is not None:
                diff = max(abs(z - level) for z in vz) if vz else None
                row["largest_difference"] = C.r6(diff) if diff is not None else None
                if diff is None or diff > lm:
                    bad = True
                wl = (f.get("dimensions") or {}).get("water_level")
                if wl is not None and (wl.get("provenance") != "measured"
                                       or abs(wl.get("value", 0) + off[2] - level) > lm):
                    bad = True
                    row["scene_water_level"] = wl
            rows.append(row)
            if bad:
                failing.append(row)
        m = {"water_entities": len(waters), "water_failing": len(failing)}
        fb = ""
        if failing:
            fb = "Water features that are not level at the surveyed water level: " + C.few(
                [f"{r['object']}: " + (f"surveyed level {r['surveyed_level']}" if r["surveyed_level"] is not None
                                       else "the survey gives no water level")
                 + f", vertices from {r['lowest_vertex']} to {r['highest_vertex']}, largest difference "
                   f"{r.get('largest_difference')}" for r in failing], 8) + "."
        return C.record("P8", "fail" if failing else "pass", m, thr, affected=[r["object"] for r in failing],
                        feedback=fb), {"water": rows}

    # ------------------------------------------------------------------ P11
    def p11():
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "P11", "survey.line_level_reach_m", "tolerances.terrain_fit_m",
                          "tolerances.grounding_stitched_m", "tolerances.horizontal_m")
        R, from_field = d.reach()
        th, tf, s = d.tol("horizontal_m"), d.tol("terrain_fit_m"), d.tol("grounding_stitched_m")
        marker = C.Marker([l for l in d.ground_levels() if l["kind"] == "spot"], R)
        lines = found_of_class(C.FIXED_LINE)
        per_class = defaultdict(lambda: Counter())
        todo = []
        for e, f in lines:
            mk = marker.marks(e)
            pc = per_class[e["derived_class"]]
            pc["lines"] += 1
            pc["marks"] += len(mk)
            if mk:
                pc["lines_with_marks"] += 1
            if len(mk) == 1:
                pc["lines_with_one_mark"] += 1
            if len(mk) >= 2:
                todo.append((e, f, mk))
        m = {"R": R, "R_from": "survey.line_level_reach_m" if from_field else "tolerances.horizontal_m",
             "by_class": {k: dict(v) for k, v in per_class.items()}, "lines_measured": len(todo)}
        if not todo:
            return C.record("P11", "not_applicable", m, thr), {}
        depend_p6()
        T = terrain()
        missed, not_edges, n_marks, n_segs, skipped = [], [], 0, 0, 0
        for e, f, mk in todo:
            polys = [np.array(x["vertices"], float) for x in d.E(f) if x["type"] == "POLYLINE" and x["vertices"]]
            closed_flags = [x.get("closed") for x in d.E(f) if x["type"] == "POLYLINE" and x["vertices"]]
            name = f"{f['class']}:{f['id']}"
            for k in mk:
                n_marks += 1
                zs = [z for z in (C.z_along(pv, k["foot"], th) for pv in polys) if z is not None]
                lev = k["level"]
                if not zs or min(abs(z - lev["z"]) for z in zs) > tf:
                    missed.append({"object": name, "handle": e["handle"], "level_handle": lev["handle"],
                                   "marked_level": lev["z"],
                                   "line_level": C.r6(min(zs, key=lambda z: abs(z - lev["z"]))) if zs else None,
                                   "at": C.pt(k["foot"])})
            coords = C.trace_coords(e["trace"], e["closed"])
            c0, c1 = mk[0]["chainage"], mk[-1]["chainage"]
            for pv, cl in zip(polys, closed_flags):
                idx = [(i, i + 1) for i in range(len(pv) - 1)] + ([(len(pv) - 1, 0)] if cl and len(pv) > 2 else [])
                for i, j in idx:
                    a, b = pv[i], pv[j]
                    if np.array_equal(a[:2], b[:2]):
                        continue
                    if not e["closed"]:
                        ca, _, da = C.chainage_along(coords, a)
                        cb, _, db = C.chainage_along(coords, b)
                        if da > th or db > th or min(ca, cb) < c0 - th or max(ca, cb) > c1 + th:
                            continue
                    ts = T.drape_params(a[None, :2], b[None, :2])[0]
                    if any(T.zt(*(a[:2] + t_ * (b[:2] - a[:2])).tolist()) is None for t_ in ts):
                        skipped += 1
                        continue
                    n_segs += 1
                    if not T.matched(a, b, s):
                        not_edges.append({"object": name, "handle": e["handle"], "from": C.pt(a), "to": C.pt(b)})
        m.update({"marks_missed": len(missed), "marks_n": n_marks, "segments_not_edges": len(not_edges),
                  "segments_n": n_segs, "segments_beyond_terrain": skipped})
        bad = sorted({r["object"] for r in missed + not_edges})
        fb = ""
        if bad:
            fb = (f"R = {R} m ({m['R_from']}). marks_missed {len(missed)} of {n_marks}; segments_not_edges "
                  f"{len(not_edges)} of {n_segs}. " + ("Missed marks: " + C.few(
                      [f"{r['object']} (handle {r['handle']}): level {r['level_handle']} marks {r['marked_level']}, "
                       f"the line has {r['line_level']} at {C.en(*r['at'])}" for r in missed], 6) + ". "
                      if missed else "")
                  + ("First unmatched segments: " + C.few(
                      [f"{r['object']} (handle {r['handle']}) from {r['from']} to {r['to']}"
                       for r in not_edges], 6) + ". " if not_edges else "")
                  + "Likely cause: " + ("line laid on the finished terrain instead of fixed in it."
                                        if not_edges and not missed else "cause not determined."))
        return C.record("P11", "fail" if bad else "pass", m, thr, affected=bad, feedback=fb), {
            "marks_missed": missed, "segments_not_edges": not_edges[:2000]}

    # ------------------------------------------------------------------ P12
    def p12():
        import shapely
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "P12", "survey.line_level_reach_m", "tolerances.level_match_m",
                          "tolerances.horizontal_m")
        blds = found_of_class({"building"})
        if not blds:
            return C.record("P12", "not_applicable", {"buildings": 0}, thr), {}
        depend_p6()
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        R, _ = d.reach()
        T = terrain()
        marker = C.Marker([l for l in d.ground_levels() if l["kind"] == "spot"], R)
        off = d.offset
        cut = {c.get("feature"): c.get("level") for c in d.scene["terrain"].get("cutouts") or []}
        cen = shapely.points(T.centroid[:, :2]) if len(T) else []
        failing, rows = [], []
        for e, f in blds:
            poly = shapely.Polygon(C.trace_coords(e["trace"], True))
            fails = []
            inside = [i for i in range(len(T)) if poly.contains(cen[i]) and poly.exterior.distance(cen[i]) > th]
            if inside:
                fails.append(1)
            faces = [x for x in d.E(f) if x["type"] == "3DFACE"]
            zs = [v[2] for x in faces for v in x["vertices"]]
            L = None
            if not faces or max(zs) - min(zs) > lm:
                fails.append(2)
            if zs:
                L = float(np.mean(zs)) if max(zs) - min(zs) <= lm else None
            pz = [v[2] for x in d.E(f) if x["type"] == "POLYLINE" for v in x["vertices"]]
            marks = marker.marks(e)
            low_outline = min(pz) if pz else None
            low_mark = min(k["level"]["z"] for k in marks) if marks else None
            if L is not None:
                if not any(v is not None and abs(L - v) <= lm for v in (low_outline, low_mark)):
                    fails.append(3)
                pad = (f.get("dimensions") or {}).get("pad_level")
                sc = cut.get(f["id"])
                vals = [sc + off[2] if isinstance(sc, (int, float)) else None,
                        pad["value"] + off[2] if isinstance(pad, dict) and "value" in pad else None]
                if any(v is None or abs(v - L) > lm for v in vals):
                    fails.append(4)
            else:
                vals = [None, None]
            row = {"object": f"building:{f['id']}", "handle": e["handle"], "conditions_failing": fails,
                   "triangles_inside": len(inside),
                   "triangles_inside_area_m2": C.r6(T.plan_area[inside].sum()) if inside else 0.0,
                   "L": L, "lowest_outline_vertex": low_outline, "lowest_mark": low_mark,
                   "scene_cutout_level": vals[0], "scene_pad_level": vals[1]}
            rows.append(row)
            if fails:
                failing.append(row)
        m = {"buildings": len(blds), "buildings_failing": len(failing)}
        fb = ""
        if failing:
            fb = "Buildings failing: " + C.few(
                [f"{r['object']} (handle {r['handle']}) fails condition(s) {r['conditions_failing']}: "
                 f"{r['triangles_inside']} terrain triangle(s) inside ({r['triangles_inside_area_m2']} m2), L "
                 f"{r['L']}, lowest outline vertex {r['lowest_outline_vertex']}, lowest mark {r['lowest_mark']}, "
                 f"scene cutout {r['scene_cutout_level']}, scene pad level {r['scene_pad_level']}"
                 for r in failing], 6) + "."
        return C.record("P12", "fail" if failing else "pass", m, thr, affected=[r["object"] for r in failing],
                        feedback=fb), {"buildings": rows}

    # ------------------------------------------------------------------ T2
    def schedule():
        if "schedule" not in state:
            name = ctx.c("survey.tree_schedule")
            if not isinstance(name, str):
                raise C.Unknown("undecidable", "A dimension names the tree schedule and the contract sets none.")
            path = ctx.resolve(name)
            try:
                with open(path, newline="", encoding="utf-8-sig") as fh:
                    rows = list(csv.reader(fh))
            except OSError as exc:
                raise C.Unknown("undecidable", f"The tree schedule cannot be read: {exc}.")
            state["schedule"] = rows
        return state["schedule"]

    def schedule_cell(row: str, column: str):
        rows = schedule()
        if not rows:
            return None
        header = [h.strip() for h in rows[0]]
        if column in header:
            ci = header.index(column)
        elif column.isdigit() and 1 <= int(column) <= len(header):
            ci = int(column) - 1
        else:
            return None
        for r in rows[1:]:
            if r and r[0].strip() == row and ci < len(r):
                return r[ci]
        if row.isdigit() and 1 <= int(row) < len(rows) and ci < len(rows[int(row)]):
            return rows[int(row)][ci]
        return None

    def t2():
        d.need("contract", "scene", "log", "index", "model")
        thr = C.threshold(ctx, "T2", "tolerances.dimension_m", "tolerances.horizontal_m", "defaults",
                          "survey.tree_schedule", "survey.written_units")
        feats = [f for f in d.features() if f["class"] in C.DIMENSION_DEFAULTS]
        assumed_all = []
        for f in d.features():
            for name, entry in (f.get("dimensions") or {}).items():
                if isinstance(entry, dict) and entry.get("provenance") == "assumed":
                    assumed_all.append((f, name, entry))
        assumed_list = [f"{f['id']}:{name}={entry.get('value')}" for f, name, entry in assumed_all]
        if not feats:
            return C.record("T2", "not_applicable", {"features_with_dimensions": 0}, thr), {
                "assumed_dimensions": assumed_list}
        t, th = d.tol("dimension_m"), d.tol("horizontal_m")
        fw = C.UNIT_FACTORS[d.index["written_unit"]] if d.index["written_unit"] else None
        required = {"wall": ("height", "thickness"), "retaining_wall": ("height", "thickness"),
                    "fence": ("height", "thickness"), "hedge": ("height", "width"), "kerb": ("width",)}
        vindex = C.VertexIndex(d.model, th, d.tol("level_match_m"))
        ents = d.model["entities"]
        failing = {}            # (feature id, dimension) -> row

        def bad(f, name, entry, which, **extra):
            row = failing.setdefault((f["id"], name), {
                "object": f"{f['class']}:{f['id']}", "class": f["class"], "dimension": name,
                "value": (entry or {}).get("value"), "provenance": (entry or {}).get("provenance"),
                "source": (entry or {}).get("source"), "failed": []})
            row["failed"].append(which)
            row.update(extra)

        n_entries = 0
        for f in d.features():
            dims = f.get("dimensions") or {}
            for name in required.get(f["class"], ()):
                if name not in dims:
                    bad(f, name, None, "a")
            for name, entry in dims.items():
                if name in ("pad_level", "water_level") or not isinstance(entry, dict):
                    continue
                n_entries += 1
                prov, src, value = entry.get("provenance"), str(entry.get("source", "")), entry.get("value")
                if prov == "assumed":
                    field = C.DIMENSION_DEFAULTS.get(f["class"], {}).get(name)
                    default = ctx.c("defaults." + field) if field else None
                    if (field is None or src != f"contract:defaults.{field}"
                            or not isinstance(default, (int, float)) or abs(value - default) > t):
                        bad(f, name, entry, "b", contract_default=default)
                elif prov == "measured":
                    if name != "stem_diameter":
                        ok, found_at = False, None
                        if src.startswith("handle:"):
                            e = d.by_handle.get(C.norm_handle(src[7:]))
                            if e is not None and e["type"] in ("TEXT", "MTEXT", "INSERT"):
                                if fw is None:
                                    raise C.Unknown("undecidable", "The written unit is undetermined (D1), and T2 "
                                                                   "reads a dimension written as text.")
                                nums = []
                                for sx in [e.get("text")] + list((e.get("attributes") or {}).values()):
                                    if sx:
                                        nums += [float(x) for x in NUMBER.findall(str(sx))]
                                found_at = e.get("text") or e.get("attributes")
                                ok = any(abs(x * fw - value) <= t for x in nums)
                            elif e is not None and e["type"] == "CIRCLE":
                                found_at = f"circle of diameter {2 * e['radius']}"
                                ok = abs(2 * e["radius"] - value) <= t
                            elif e is not None and e["type"] == "LWPOLYLINE" and "const_width" in e:
                                found_at = f"polyline of constant width {e['const_width']}"
                                ok = abs(e["const_width"] - value) <= t
                        elif src.startswith("schedule:"):
                            parts = src.split(":")
                            cell = schedule_cell(parts[1], ":".join(parts[2:])) if len(parts) >= 3 else None
                            found_at = cell
                            try:
                                ok = cell is not None and abs(float(cell) - value) <= t
                            except ValueError:
                                ok = False
                        if not ok:
                            bad(f, name, entry, "c", found_at_source=found_at,
                                note="measured without a verifiable source")
                else:
                    bad(f, name, entry, "c", note=f"provenance '{prov}' is not accepted")
            # (d) and (f): the height of an upright feature in the geometry
            if f["class"] in C.UPRIGHT and "height" in dims and isinstance(dims["height"], dict):
                H = dims["height"].get("value")
                want_assumed = dims["height"].get("provenance") == "assumed"
                r = C.realised(d, vindex, f)
                pts = d.feature_points(f)
                d_fail, f_fail, found_h = (r["empty"] or bool(r["missing"])), None, None
                for (i, j), faces in r["faces"].items():
                    good = []
                    for ei in faces:
                        cv = np.array(ents[ei]["vertices"], float)
                        ok2 = True
                        for q in (pts[i], pts[j]):
                            near = cv[np.hypot(cv[:, 0] - q[0], cv[:, 1] - q[1]) <= th]
                            above = near[np.abs(near[:, 2] - (q[2] + H)) <= t] if len(near) else near
                            if not len(above):
                                ok2 = False
                                if len(near):
                                    found_h = C.r6(near[:, 2].max() - q[2])
                        if ok2:
                            good.append(ei)
                    if not good:
                        d_fail = True
                    else:
                        wrong = [ei for ei in good if bool(ents[ei]["assumed"]) != want_assumed]
                        if wrong:
                            f_fail = ents[wrong[0]]["layer"]
                if d_fail:
                    bad(f, "height", dims["height"], "d", height_found=found_h)
                if f_fail:
                    bad(f, "height", dims["height"], "f", layer=f_fail)
        # (e)
        in_scene = {f"{f['id']}:{name}" for f, name, _ in assumed_all}
        in_log = {str(x) for x in d.log.get("assumed_dimensions") or []}
        fid = feature_by_id()
        for key in sorted(in_scene ^ in_log):
            f_id, _, name = key.rpartition(":")
            f = fid.get(f_id)
            entry = (f.get("dimensions") or {}).get(name) if f else None
            if f is None:
                failing.setdefault((f_id, name), {"object": f"feature:{f_id}", "class": None, "dimension": name,
                                                  "value": None, "provenance": None, "source": None,
                                                  "failed": []})["failed"].append("e")
            else:
                bad(f, name, entry, "e", in_build_log=key in in_log)
        rows = list(failing.values())
        by = Counter(f"{f['class']}.{name}" for f, name, _ in assumed_all)
        which = Counter(w for r in rows for w in r["failed"])
        m = {"entries": n_entries, "entries_failing": len(rows), "failing_by_condition": dict(which),
             "assumed_entries": len(assumed_all), "assumed_by_class_and_dimension": dict(by),
             "build_log_assumed_dimensions": len(in_log)}
        fb = ""
        if rows:
            fb = (f"{len(rows)} dimension entr(ies) fail, by condition {dict(which)}: " + C.few(
                [f"{r['object']} {r['dimension']} = {r['value']} ({r['provenance']}, source {r['source']}) fails "
                 f"({', '.join(r['failed'])})"
                 + (f", contract default {r['contract_default']}" if "contract_default" in r else "")
                 + (f", found at the source: {r['found_at_source']}" if "found_at_source" in r else "")
                 + (f", height found {r['height_found']}" if r.get("height_found") is not None else "")
                 + (f", layer {r['layer']}" if "layer" in r else "") for r in rows], 8)
                  + f". Assumed entries by class and dimension: {dict(by)}.")
        return C.record("T2", "fail" if rows else "pass", m, thr,
                        affected=sorted({r["object"] for r in rows}), feedback=fb), {
            "entries_failing": rows[:5000], "assumed_dimensions": assumed_list}

    # ------------------------------------------------------------------ T7
    def t7():
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "T7", "survey.line_level_reach_m", "tolerances.dimension_m")
        R, from_field = d.reach()
        t, th = d.tol("dimension_m"), d.tol("horizontal_m")
        tops = [l for l in d.index["levels"] if l["role"] == "top"]
        walls = found_of_class({"wall", "retaining_wall"})
        marker = C.Marker(tops, R)
        prov = Counter(((f.get("dimensions") or {}).get("height") or {}).get("provenance", "none")
                       for f in {f["id"]: f for _, f in walls}.values())
        todo, marking = [], set()
        for e, f in walls:
            mk = marker.marks(e)
            if mk:
                todo.append((e, f, mk))
                marking |= {k["level"]["handle"] for k in mk}
        m = {"top_levels": len(tops), "top_levels_marking_a_wall": len(marking),
             "walls_by_height_provenance": dict(prov), "R": R,
             "R_from": "survey.line_level_reach_m" if from_field else "tolerances.horizontal_m"}
        if not todo:
            return C.record("T7", "not_applicable", m, thr, feedback=T7_NA), {}
        missed, between = [], []
        for e, f, mk in todo:
            coords = C.trace_coords(e["trace"], e["closed"])
            name = f"{f['class']}:{f['id']}"
            edges = []     # top edge of each face: two top corners
            for x in d.E(f):
                if x["type"] != "3DFACE" or len(x["vertices"]) < 3:
                    continue
                v = np.array(x["vertices"], float)
                top = []
                for k in range(len(v)):
                    same = np.hypot(v[:, 0] - v[k, 0], v[:, 1] - v[k, 1]) <= th
                    if v[k, 2] >= v[same, 2].max() and same.sum() > 1:
                        top.append(v[k])
                if len(top) >= 2:
                    edges.append(np.array(top[:2]))
            for k in mk:
                zs = [z for z in (C.z_along(ed, k["foot"], th) for ed in edges) if z is not None]
                lev = k["level"]
                if not zs or min(abs(z - lev["z"]) for z in zs) > t:
                    missed.append({"object": name, "handle": e["handle"], "level_handle": lev["handle"],
                                   "coping_level": lev["z"],
                                   "wall_top": C.r6(min(zs, key=lambda z: abs(z - lev["z"]))) if zs else None,
                                   "at": C.pt(k["foot"])})
            for a, b in zip(mk[:-1], mk[1:]):
                if b["chainage"] - a["chainage"] <= 0:
                    continue
                for ed in edges:
                    for c in ed:
                        ch, _, dist = C.chainage_along(coords, c)
                        if dist > th or not (a["chainage"] < ch < b["chainage"]):
                            continue
                        w = (ch - a["chainage"]) / (b["chainage"] - a["chainage"])
                        want = a["level"]["z"] + w * (b["level"]["z"] - a["level"]["z"])
                        if abs(c[2] - want) > t:
                            between.append({"object": name, "handle": e["handle"], "at": C.pt(c),
                                            "expected_top": C.r6(want)})
        m.update({"walls_measured": len(todo), "tops_missed": len(missed), "tops_not_between": len(between)})
        bad = sorted({r["object"] for r in missed + between})
        fb = ""
        if bad:
            fb = (f"R = {R} m ({m['R_from']}). tops_missed {len(missed)}, tops_not_between {len(between)}. "
                  + C.few([f"{r['object']} (handle {r['handle']}): coping level {r['level_handle']} is "
                           f"{r['coping_level']}, the wall top there is {r['wall_top']} at {C.en(*r['at'])}"
                           for r in missed], 8) + ". Likely cause: wall built at one height above the ground.")
        return C.record("T7", "fail" if bad else "pass", m, thr, affected=bad, feedback=fb), {
            "tops_missed": missed, "tops_not_between": between[:2000]}

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {
        "P1": p1, "P5": p5, "P7": p7, "P8": p8, "P11": p11, "P12": p12, "T2": t2, "T7": t7})
    C.write_evidence(ctx, "features.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
