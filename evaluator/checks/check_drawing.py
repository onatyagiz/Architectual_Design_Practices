"""Stage 1 drawing criteria L7, T6, M1. Writes evidence/drawing.json."""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_drawing.py"


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx, want=("inputs", "index", "model", "scene"))

    def l7():
        d.need("contract", "scene", "index", "model")
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        thr = C.threshold(ctx, "L7", "survey.drawing_units", "tolerances.horizontal_m", "tolerances.level_match_m")
        ents = d.model["entities"]
        terrain = C.Terrain(d.model, th)
        fails, fb, det = [], [], {}
        # (1) units
        want = {v: k for k, v in C.INSUNITS.items()}[d.index["drawing_unit"]]
        have = d.model.get("insunits")
        m = {"insunits": have, "insunits_expected": want}
        if have != want:
            fails.append(1)
            fb.append(f"(1) The drawing's $INSUNITS is {have}; the drawing unit '{d.index['drawing_unit']}' has "
                      f"the code {want}. Likely cause: unit header not set.")
        # (2) coordinates
        ground = d.ground_levels()
        pairs = 0
        if ground and terrain.kd2 is not None:
            L = np.array([[l["x"], l["y"]] for l in ground], float)
            _, idx = terrain.kd2.query(L)
            med = np.median(L - terrain.V[idx, :2], axis=0)
            res = float(np.hypot(*med))
            pairs = len(L)
            m.update({"overlay_residual": C.r6(res), "median_residual_vector": C.pt(med)})
            if res > th:
                fails.append(2)
                fb.append(f"(2) overlay_residual is {res:.4f} m over {pairs} pairs (median vector {med[0]:.4f}, "
                          f"{med[1]:.4f}); the tolerance is {th} m. Likely cause: drawing left at the local origin "
                          f"or shifted in plan.")
        m["pairs"] = pairs
        # (3) terrain
        mt = C.match_triangles(d, terrain, lm)
        missing = [i for i, x in enumerate(mt["scene_to_drawing"]) if x is None]
        extra = [i for i, x in enumerate(mt["drawing_to_scene"]) if x is None]
        m.update({"terrain_missing": len(missing), "terrain_extra": len(extra),
                  "scene_triangles": len(mt["scene_to_drawing"]), "drawing_triangles": len(terrain)})
        if missing or extra:
            fails.append(3)
            text = f"(3) {len(missing)} scene triangle(s) have no drawing triangle and {len(extra)} drawing " \
                   f"triangle(s) have no scene triangle."
            if missing:
                sv = np.array(d.scene["terrain"]["vertices"], float) + d.offset
                tri = d.scene["terrain"]["triangles"][missing[0]]
                text += f" First missing at {C.en(*sv[tri].mean(0)[:2])}."
            if extra:
                text += f" First extra (triangle {extra[0]}) at {C.en(*terrain.centroid[extra[0]][:2])}."
            fb.append(text + " Likely cause: drawing written from another scene file.")
        det["terrain_missing"] = missing
        det["terrain_extra"] = [f"triangle:{i}" for i in extra]
        # (4) features
        vindex = C.VertexIndex(d.model, th, lm)
        not_drawn, seg_missing, seg_total = [], [], 0
        for f in d.features():
            r = C.realised(d, vindex, f)
            seg_total += r["segments"]
            if r["empty"]:
                not_drawn.append({"feature": f["id"], "class": f["class"]})
            elif r["missing"]:
                pts = d.feature_points(f)
                seg_missing.append({"feature": f["id"], "class": f["class"], "missing": len(r["missing"]),
                                    "of": r["segments"], "first_at": C.pt(pts[r["missing"][0][0]])})
        n_seg = sum(x["missing"] for x in seg_missing)
        m.update({"features": len(d.features()), "features_not_drawn": len(not_drawn),
                  "segments_missing": n_seg, "segments": seg_total})
        if not_drawn or seg_missing:
            fails.append(4)
            text = "(4)"
            if not_drawn:
                text += f" {len(not_drawn)} scene feature(s) are not drawn: " + C.few(
                    [f"{x['class']} {x['feature']}" for x in not_drawn]) + "."
            if seg_missing:
                text += f" {n_seg} scene segment(s) or point(s) are not realised: " + C.few(
                    [f"{x['class']} {x['feature']} ({x['missing']} of {x['of']}, first at "
                     f"{C.en(*x['first_at'][:2])})" for x in seg_missing]) + "."
            fb.append(text)
        det["features_not_drawn"] = not_drawn
        det["segments_missing"] = seg_missing
        # (5) nothing else
        without = [e for e in ents if e["layer_class"] not in (None, "terrain") and not e["belongs_to"]
                   and e.get("top_level") is None]
        tops = d.scene.get("top_levels") or []
        have_top = {e.get("top_level") for e in ents if e.get("top_level") is not None}
        tops_missing = [t.get("handle") for k, t in enumerate(tops) if k not in have_top]
        m.update({"entities_without_feature": len(without), "top_levels_missing": len(tops_missing)})
        if without or tops_missing:
            fails.append(5)
            text = "(5)"
            if without:
                text += f" {len(without)} entit(ies) belong to no scene feature: " + C.few(
                    [f"entity {e['i']} ({e['type']} on {e['layer']})" for e in without]) + "."
            if tops_missing:
                text += f" {len(tops_missing)} scene top level(s) have no point in the drawing: " \
                        + C.few(tops_missing) + "."
            fb.append(text)
        det["entities_without_feature"] = [e["i"] for e in without]
        det["top_levels_missing"] = tops_missing
        m["conditions_failing"] = fails
        aff = ([f"{x['class']}:{x['feature']}" for x in not_drawn + seg_missing]
               + [f"entity:{e['i']}" for e in without] + [f"triangle:{i}" for i in extra[:200]])
        if not fails and pairs == 0:
            raise C.Unknown("undecidable", "Condition (2) has no pair: the survey has no ground level or the "
                                           "drawing has no terrain vertex. The other conditions hold.", m)
        return C.record("L7", "fail" if fails else "pass", m, thr, affected=aff, feedback=" ".join(fb)), det

    def t6():
        d.need("contract", "model")
        thr = C.threshold(ctx, "T6", "context_entities")
        context = set(ctx.c("context_entities") or [])
        ents = d.model["entities"]
        fclass = {}
        if d.scene is not None:
            fclass = {f["id"]: f.get("class") for f in d.features()}
        groups = {"bad_prefix": [], "no_class": [], "wrong_layer": [], "extruded": [], "unsupported": []}
        for e in ents:
            if not e["layer"].upper().startswith("3D-"):
                groups["bad_prefix"].append(e)
            if e["layer_class"] is None and e["layer"] not in context:
                groups["no_class"].append(e)
            if e["layer_class"] is not None and e["belongs_to"] and e["class_match"] is False:
                groups["wrong_layer"].append(e)
            if e["type"] == "3DFACE" and e["layer_class"] in C.NOT_EXTRUDED_STAGE1:
                groups["extruded"].append(e)
            if e["type"] not in ("3DFACE", "POLYLINE", "POINT"):
                groups["unsupported"].append(e)
        if groups["wrong_layer"]:
            d.need("scene")
        counts = {k: len(v) for k, v in groups.items()}
        layers = {}
        for layer, types in d.model["by_layer"].items():
            layers[layer] = {"types": types}
        for e in ents:
            layers[e["layer"]]["layer_class"] = e["layer_class"]
        counts["layers"] = layers
        bad = any(len(v) for v in groups.values())
        fb, det = [], {}
        for name, items in groups.items():
            det[name] = [e["i"] for e in items]
            if not items:
                continue
            by_layer = defaultdict(list)
            for e in items:
                by_layer[e["layer"]].append(e)
            parts = []
            for layer, es in by_layer.items():
                first = es[0]
                where = f" at {C.en(*first['vertices'][0][:2])}" if first["vertices"] else ""
                cls = Counter(fclass.get(b) for e in es for b in e["belongs_to"])
                parts.append(f"layer {layer}: {len(es)} entit(ies)"
                             + (f", features of class {dict(cls)}" if cls else "")
                             + f", first is entity {first['i']} ({first['type']}){where}")
            fb.append(f"{name} {len(items)}: " + "; ".join(parts) + ".")
        aff = sorted({f"entity:{e['i']}" for items in groups.values() for e in items},
                     key=lambda s: int(s.split(":")[1]))
        return C.record("T6", "fail" if bad else "pass", counts, thr, affected=aff, feedback=" ".join(fb)), det

    def m1():
        d.need("contract", "model")
        budget = d.field("budgets.max_faces")
        thr = C.threshold(ctx, "M1", "budgets.max_faces")
        ents = d.model["entities"]
        faces = d.model["faces_total"]["total"]
        per_feature = Counter(e["feature_id"] for e in ents if e["type"] == "3DFACE" and e["feature_id"])
        top = [{"feature": k, "faces": v} for k, v in per_feature.most_common(10)]
        m = {"faces": faces, "faces_by_layer_class": d.model["faces_total"]["by_layer_class"],
             "features_with_most_faces": top}
        fb = ""
        if faces > budget:
            fb = (f"The drawing holds {faces} faces; the budget is {budget}, an excess of {faces - budget}. By layer "
                  f"class: {m['faces_by_layer_class']}. Features with the most faces: "
                  + C.few([f"{t['feature']} ({t['faces']})" for t in top]) + ".")
        return C.record("M1", "fail" if faces > budget else "pass", m, thr, feedback=fb), {}

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {"L7": l7, "T6": t6, "M1": m1})
    C.write_evidence(ctx, "drawing.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
