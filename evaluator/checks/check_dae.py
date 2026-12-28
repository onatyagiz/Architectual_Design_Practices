"""Stage 1 criterion L9: the file for SketchUp holds what the drawing holds.

Reads round-<n>/build/model.dae as XML and compares it with the drawing of
D3. SketchUp is never started. Writes evidence/dae.json.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_dae.py"
NS = "http://www.collada.org/2005/11/COLLADASchema"
Q = "{" + NS + "}"
PRIMITIVES = ("lines", "linestrips", "polygons", "polylist", "triangles", "trifans", "tristrips")
TERRAIN_GROUP = "3D-TERRAIN"
INTERPOLATED = "3D-TERRAIN-INTERPOLATED"


class Group:
    """One node of the visual scene with one instance_geometry."""

    def __init__(self, name):
        self.name = name
        self.P = np.zeros((0, 3))
        self.tris = []          # (i, j, k, material name)
        self.segs = []          # (i, j)


def read_dae(path: Path):
    """(groups, file_errors, frame_errors, all positions as written)."""
    file_errors, frame_errors, groups = [], [], []
    try:
        root = ET.parse(str(path)).getroot()
    except Exception as exc:
        return [], [f"model.dae does not parse: {type(exc).__name__}: {exc}"], [], np.zeros((0, 3))
    if root.tag != Q + "COLLADA":
        file_errors.append(f"root element is '{root.tag}', not COLLADA in the namespace {NS}")
        return [], file_errors, frame_errors, np.zeros((0, 3))
    asset = root.find(Q + "asset")
    unit = asset.find(Q + "unit") if asset is not None else None
    try:
        meter = float(unit.get("meter")) if unit is not None else None
    except (TypeError, ValueError):
        meter = None
    if meter != 1.0:
        frame_errors.append(f"asset/unit: meter is {None if unit is None else unit.get('meter')}, not 1")
    up = asset.find(Q + "up_axis") if asset is not None else None
    if up is None or (up.text or "").strip() != "Z_UP":
        frame_errors.append(f"asset/up_axis is {None if up is None else (up.text or '').strip()}, not Z_UP")
    materials = {m.get("id"): m.get("name") for m in root.iter(Q + "material") if m.get("id")}
    geoms = {g.get("id"): g for g in root.iter(Q + "geometry") if g.get("id")}
    scenes = {v.get("id"): v for v in root.iter(Q + "visual_scene") if v.get("id")}
    scene = root.find(Q + "scene")
    inst = scene.find(Q + "instance_visual_scene") if scene is not None else None
    vs = scenes.get((inst.get("url") or "").lstrip("#")) if inst is not None else None
    if vs is None:
        file_errors.append("scene: it instances no visual scene that exists")
        return [], file_errors, frame_errors, np.zeros((0, 3))

    parsed = {}

    def geometry(gid):
        if gid in parsed:
            return parsed[gid]
        g = geoms[gid]
        out = {"P": np.zeros((0, 3)), "tris": [], "segs": []}
        mesh = g.find(Q + "mesh")
        if mesh is None:
            parsed[gid] = out
            return out
        sources = {}
        for s in mesh.findall(Q + "source"):
            fa = s.find(Q + "float_array")
            acc = s.find(f"{Q}technique_common/{Q}accessor")
            stride = int(acc.get("stride", "3")) if acc is not None else 3
            try:
                vals = np.array((fa.text or "").split(), float) if fa is not None else np.zeros(0)
                sources[s.get("id")] = vals.reshape(-1, stride)[:, :3] if stride >= 3 else np.zeros((0, 3))
            except ValueError as exc:
                file_errors.append(f"geometry {gid}: source {s.get('id')} cannot be read ({exc})")
        vertices = {}
        for v in mesh.findall(Q + "vertices"):
            for i in v.findall(Q + "input"):
                if i.get("semantic") == "POSITION":
                    vertices[v.get("id")] = (i.get("source") or "").lstrip("#")
        for child in mesh:
            tag = child.tag.replace(Q, "")
            if tag in PRIMITIVES and tag not in ("triangles", "lines"):
                file_errors.append(f"geometry {gid}: mesh holds a '{tag}' element")
                continue
            if tag not in ("triangles", "lines"):
                continue
            inputs = child.findall(Q + "input")
            stride = max([int(i.get("offset", "0")) for i in inputs] + [0]) + 1
            vin = next((i for i in inputs if i.get("semantic") == "VERTEX"), None)
            if vin is None:
                file_errors.append(f"geometry {gid}: a {tag} element has no VERTEX input")
                continue
            src = vertices.get((vin.get("source") or "").lstrip("#"))
            if src not in sources:
                file_errors.append(f"geometry {gid}: a {tag} element names positions that do not exist")
                continue
            if not len(out["P"]):
                out["P"] = sources[src]
            elif sources[src] is not out["P"]:
                file_errors.append(f"geometry {gid}: its elements use more than one set of positions")
                continue
            try:
                idx = np.array(" ".join((p.text or "") for p in child.findall(Q + "p")).split(), int)
            except ValueError:
                file_errors.append(f"geometry {gid}: a {tag} element has an index that is not a number")
                continue
            idx = idx.reshape(-1, stride)[:, int(vin.get("offset", "0"))] if len(idx) % stride == 0 else idx[:0]
            n = 3 if tag == "triangles" else 2
            if len(idx) % n:
                file_errors.append(f"geometry {gid}: a {tag} element has {len(idx)} indices")
                idx = idx[: len(idx) - len(idx) % n]
            bad = (idx < 0) | (idx >= len(out["P"]))
            if bad.any():
                file_errors.append(f"geometry {gid}: {int(bad.sum())} index(es) of a {tag} element are not below "
                                   f"the number of positions ({len(out['P'])})")
            rows = idx.reshape(-1, n)
            rows = rows[~bad.reshape(-1, n).any(1)]
            if tag == "triangles":
                out["tris"] += [(int(a), int(b), int(c), child.get("material")) for a, b, c in rows]
            else:
                out["segs"] += [(int(a), int(b)) for a, b in rows]
        parsed[gid] = out
        return out

    for node in vs.iter(Q + "node"):
        for tag in ("matrix", "translate", "rotate", "scale"):
            if node.find(Q + tag) is not None:
                frame_errors.append(f"node '{node.get('name')}' holds a {tag} element")
        insts = node.findall(Q + "instance_geometry")
        ok = []
        for ig in insts:
            gid = (ig.get("url") or "").lstrip("#")
            if gid not in geoms:
                file_errors.append(f"node '{node.get('name')}': instance_geometry names '{gid}', which does not exist")
            else:
                ok.append((ig, gid))
        if len(insts) != 1 or len(ok) != 1:
            continue
        ig, gid = ok[0]
        g = geometry(gid)
        bind = {}
        for im in ig.iter(Q + "instance_material"):
            bind[im.get("symbol")] = materials.get((im.get("target") or "").lstrip("#"))
        grp = Group(str(node.get("name") or "").upper())
        grp.P = g["P"]
        grp.tris = [(a, b, c, bind.get(m)) for a, b, c, m in g["tris"]]
        grp.segs = list(g["segs"])
        groups.append(grp)
    for gid in geoms:      # elements of geometries no group uses are still checked for condition (1)
        geometry(gid)
    allp = [parsed[g]["P"] for g in parsed if len(parsed[g]["P"])]
    return groups, file_errors, frame_errors, (np.vstack(allp) if allp else np.zeros((0, 3)))


class Matcher:
    """Positions of one group in the survey frame, matched as in D3."""

    def __init__(self, P, th, lm):
        from scipy.spatial import cKDTree
        self.P, self.th, self.lm = P, th, lm
        self.kd = cKDTree(P[:, :2]) if len(P) else None

    def ids(self, pts: np.ndarray) -> list:
        if self.kd is None:
            return [[] for _ in pts]
        hits = self.kd.query_ball_point(pts[:, :2], self.th)
        return [[h for h in hs if abs(self.P[h, 2] - p[2]) <= self.lm] for p, hs in zip(pts, hits)]


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx, want=("inputs", "model", "scene"))

    def l9():
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "model")
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        limit = d.field("intake.max_origin_distance_m")
        thr = C.threshold(ctx, "L9", "intake.max_origin_distance_m", "tolerances.horizontal_m",
                          "tolerances.level_match_m")
        path = ctx.build / "model.dae"
        fails, fb, det = [], [], {}
        if not path.is_file():
            m = {"dae_sha256": None, "file_errors": 1, "conditions_failing": [1]}
            return C.record("L9", "fail", m, thr,
                            feedback="(1) round-<n>/build/model.dae does not exist. Likely cause: model.dae not "
                                     "written this round."), {"file_errors": ["model.dae is missing"]}
        m = {"dae_sha256": C.sha256_file(path)}
        groups, file_errors, frame_errors, allp = read_dae(path)
        m["file_errors"], m["frame_errors"] = len(file_errors), len(frame_errors)
        det["file_errors"], det["frame_errors"] = file_errors, frame_errors
        if file_errors:
            fails.append(1)
            fb.append("(1) " + C.few(file_errors, 5) + ".")
        if frame_errors:
            fails.append(2)
            fb.append("(2) " + C.few(frame_errors, 5) + ".")
        off = d.offset
        ents = d.model["entities"]
        # (3)
        extent = float(np.hypot(allp[:, 0], allp[:, 1]).max()) if len(allp) else 0.0
        m["dae_extent"] = C.r6(extent)
        m["origin_offset"] = C.pt(off)
        by_name = defaultdict(list)
        for g in groups:
            by_name[g.name].append(g)
        V = np.array(d.model["terrain"]["vertices"], float).reshape(-1, 3)
        tg = by_name.get(TERRAIN_GROUP, [])
        pairs, residual = 0, None
        if tg and len(tg[0].P) and len(V):
            W = tg[0].P + off
            _, idx = cKDTree(V[:, :2]).query(W[:, :2])
            med = np.median(W - V[idx], axis=0)
            residual = float(np.linalg.norm(med))
            pairs = len(W)
            m.update({"offset_residual": C.r6(residual), "median_residual_vector": C.pt(med)})
        m["pairs"] = pairs
        if extent > limit or (residual is not None and residual > th):
            fails.append(3)
            fb.append(f"(3) dae_extent is {extent:.3f} m (limit {limit} m); offset_residual is "
                      f"{'not measured' if residual is None else f'{residual:.4f} m'} over {pairs} pairs (median "
                      f"vector {m.get('median_residual_vector')}), tolerance {th} m; scene offset {C.pt(off)}. "
                      "Likely cause: file left in survey coordinates or written from another scene than the drawing.")
        # (4)
        layers = {}
        for e in ents:
            if e["layer_class"] != "terrain":
                layers.setdefault(e["layer"].upper(), e["layer"])
        expected = set(layers) | {TERRAIN_GROUP}
        missing_groups = sorted(n for n in expected if n not in by_name)
        extra_groups = sorted([n for n in by_name if n not in expected]
                              + [n for n, gs in by_name.items() if n in expected for _ in gs[1:]])
        m.update({"groups": len(groups), "groups_missing": len(missing_groups), "groups_extra": len(extra_groups)})
        det["groups_missing"], det["groups_extra"] = missing_groups, extra_groups
        if missing_groups or extra_groups:
            fails.append(4)
            fb.append(f"(4) Groups missing: {missing_groups or 'none'}; groups extra: {extra_groups or 'none'}. "
                      "Likely cause: a layer left out of the file.")
        matchers = {n: Matcher(gs[0].P + off, th, lm) for n, gs in by_name.items()}

        def find_tris(g, key_index, ids3):
            """Triangles of the group whose corners are in the three id lists, in the same cyclic order."""
            out = set()
            for a in ids3[0]:
                for b in ids3[1]:
                    for c in ids3[2]:
                        out |= key_index.get((a, b, c), set())
            return out

        def tri_index(g):
            ki = defaultdict(set)
            for t, (a, b, c, _) in enumerate(g.tris):
                ki[(a, b, c)].add(t)
                ki[(b, c, a)].add(t)
                ki[(c, a, b)].add(t)
            return ki

        by_group = defaultdict(Counter)
        first = {}

        def note(kind, group, where):
            by_group[group][kind] += 1
            first.setdefault((kind, group), C.pt(where))

        # (5), (6) terrain
        t_missing = t_extra = mat_differs = 0
        if tg:
            g = tg[0]
            ki = tri_index(g)
            used = set()
            mt = matchers[TERRAIN_GROUP]
            tris = d.model["terrain"]["triangles"]
            if tris:
                corners = np.array([ents[t["entity"]]["vertices"] for t in tris], float)      # (n, 3, 3)
                ids = mt.ids(corners.reshape(-1, 3))
                for k, t in enumerate(tris):
                    hit = find_tris(g, ki, ids[3 * k: 3 * k + 3])
                    if not hit:
                        t_missing += 1
                        note("dae_terrain_missing", TERRAIN_GROUP, corners[k].mean(0))
                        continue
                    used |= hit
                    want = INTERPOLATED if t["interpolated"] else TERRAIN_GROUP
                    for h in hit:
                        if str(g.tris[h][3] or "").upper() != want:
                            mat_differs += 1
                            note("material_differs", TERRAIN_GROUP, corners[k].mean(0))
            for t in range(len(g.tris)):
                if t not in used:
                    t_extra += 1
                    note("dae_terrain_extra", TERRAIN_GROUP, (g.P[list(g.tris[t][:3])] + off).mean(0))
        else:
            t_missing = len(d.model["terrain"]["triangles"])
        m.update({"dae_terrain_missing": t_missing, "dae_terrain_extra": t_extra, "material_differs": mat_differs})
        if t_missing or t_extra:
            fails.append(5)
        if mat_differs:
            fails.append(6)
        # (7), (8) faces, lines and points
        f_missing = f_extra = s_missing = p_missing = s_extra = 0
        per_layer = defaultdict(list)
        for e in ents:
            if e["layer_class"] != "terrain":
                per_layer[e["layer"].upper()].append(e)
        for name, es in per_layer.items():
            gs = by_name.get(name)
            if not gs:
                for e in es:
                    if e["type"] == "3DFACE":
                        f_missing += 1
                        note("faces_missing", name, e["vertices"][0])
                    elif e["type"] == "POINT":
                        p_missing += 1
                        note("points_missing", name, e["vertices"][0])
                    elif e["type"] == "POLYLINE":
                        v = e["vertices"]
                        k = sum(1 for a, b in zip(v, v[1:] + (v[:1] if e["closed"] else [])) if a != b)
                        s_missing += k
                        if k:
                            note("dae_segments_missing", name, v[0])
                continue
            g, mt = gs[0], matchers[name]
            ki = tri_index(g)
            si = defaultdict(set)
            for s, (a, b) in enumerate(g.segs):
                si[(a, b)].add(s)
                si[(b, a)].add(s)
            mids = (g.P[[a for a, b in g.segs]] + g.P[[b for a, b in g.segs]]) / 2.0 + off if g.segs \
                else np.zeros((0, 3))
            mid_match = Matcher(mids, th, lm)
            used_t, used_s = set(), set()
            for e in es:
                v = np.array(e["vertices"], float).reshape(-1, 3)
                if not len(v):
                    continue
                ids = mt.ids(v)
                if e["type"] == "3DFACE":
                    ok = False
                    if len(v) == 3:
                        hit = find_tris(g, ki, ids)
                        ok = bool(hit)
                        used_t |= hit
                    elif len(v) == 4:
                        a, b, c, dd = ids
                        for t1, t2 in (((a, b, c), (a, c, dd)), ((a, b, dd), (b, c, dd))):
                            h1, h2 = find_tris(g, ki, t1), find_tris(g, ki, t2)
                            if h1 and h2:
                                ok = True
                                used_t |= h1 | h2
                    if not ok:
                        f_missing += 1
                        note("faces_missing", name, v[0])
                elif e["type"] == "POLYLINE":
                    n = len(v)
                    pairs_ = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if e["closed"] and n > 2 else [])
                    for i, j in pairs_:
                        if np.array_equal(v[i], v[j]):
                            continue
                        hit = set()
                        for a in ids[i]:
                            for b in ids[j]:
                                hit |= si.get((a, b), set())
                        if hit:
                            used_s |= hit
                        else:
                            s_missing += 1
                            note("dae_segments_missing", name, v[i])
                elif e["type"] == "POINT":
                    hit = mid_match.ids(v[:1])[0]
                    if len(hit) >= 2:
                        used_s |= set(hit)
                    else:
                        p_missing += 1
                        note("points_missing", name, v[0])
            for t in range(len(g.tris)):
                if t not in used_t:
                    f_extra += 1
                    note("faces_extra", name, (g.P[list(g.tris[t][:3])] + off).mean(0))
            for s in range(len(g.segs)):
                if s not in used_s:
                    s_extra += 1
                    note("segments_extra", name, mids[s])
        # line segments of the terrain group, and elements of groups no layer names, are extra as well
        for name, gs in by_name.items():
            for gi, g in enumerate(gs):
                if name in per_layer and gi == 0:
                    continue
                if name == TERRAIN_GROUP and gi == 0:
                    for a, b in g.segs:
                        s_extra += 1
                        note("segments_extra", name, (g.P[a] + g.P[b]) / 2.0 + off)
                    continue
                for t in g.tris:
                    f_extra += 1
                    note("faces_extra", name, (g.P[list(t[:3])] + off).mean(0))
                for a, b in g.segs:
                    s_extra += 1
                    note("segments_extra", name, (g.P[a] + g.P[b]) / 2.0 + off)
        m.update({"faces_missing": f_missing, "faces_extra": f_extra, "dae_segments_missing": s_missing,
                  "points_missing": p_missing, "segments_extra": s_extra})
        if f_missing or f_extra:
            fails.append(7)
        if s_missing or p_missing or s_extra:
            fails.append(8)
        m["by_group"] = {g: dict(c) for g, c in by_group.items()}
        det["first_item"] = [{"count": k, "group": g, "at": at} for (k, g), at in first.items()]
        if set(fails) & {5, 6, 7, 8}:
            parts = []
            for g, c in by_group.items():
                parts.append(f"group {g}: " + ", ".join(
                    f"{k} {v} (first at {C.en(*first[(k, g)][:2])})" for k, v in c.items()))
            fb.append(f"({', '.join(str(x) for x in fails if x >= 5)}) " + C.few(parts, 8) + ".")
        m["conditions_failing"] = fails
        if not fails and residual is None:
            raise C.Unknown("undecidable", "offset_residual has no pair: the drawing has no terrain vertex or the "
                                           "file's terrain group has no position. The other conditions hold.", m)
        return C.record("L9", "fail" if fails else "pass", m, thr, feedback=" ".join(fb)), det

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {"L9": l9})
    C.write_evidence(ctx, "dae.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
