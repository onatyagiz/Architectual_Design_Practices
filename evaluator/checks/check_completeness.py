"""Completeness criteria C1, C2, C3. Writes evidence/completeness.json.

Reads intake.json for the status of G2, which D9 needs to say what is off site.
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_completeness.py"


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx)
    state = {}

    def off_site() -> C.OffSite:
        if "off" not in state:
            state["off"] = C.off_site(d)
        return state["off"]

    def c1():
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "C1", "classification.layer_map")
        claims = d.claims()
        Emap = d.model["features"]
        expected, found, missing = Counter(), Counter(), []
        found_map = {}
        unusable = Counter()
        heuristic = Counter()
        off, off_by_class = off_site(), Counter()
        for e in d.index["entities"]:
            k = e["derived_class"]
            cl = claims.get(e["handle"], [])
            if k == "unresolved" and cl:
                for f in cl:
                    heuristic[f["class"]] += 1
            if k not in C.FEATURE_CLASSES:
                continue
            if not e["usable"]:
                unusable[f"{e['layer']} {e['type']}"] += 1
                continue
            if e["handle"] in off:
                off_by_class[k] += 1     # not expected in the model; G6 decides whether it is rightly left out
                continue
            expected[k] += 1
            same = [f for f in cl if f["class"] == k]
            drawn = [f for f in same if Emap.get(f["id"])]
            if drawn:
                found[k] += 1
                found_map[e["handle"]] = drawn[0]["id"]
            else:
                first = (e.get("trace") or [e.get("position")])[0]
                other = [f for f in cl if f["class"] != k]
                missing.append({"handle": e["handle"], "layer": e["layer"], "type": e["type"], "class": k,
                                "label": "not_drawn" if same else "not_claimed",
                                "block": e.get("block"), "at": first,
                                "claimed_by_other_class": [{"id": f["id"], "class": f["class"]} for f in other]})
        per_class = {}
        scene_count = Counter(f["class"] for f in d.features())
        for k in C.FEATURE_CLASSES:
            if expected[k] or scene_count[k]:
                per_class[k] = {"expected": expected[k], "found": found[k], "features": scene_count[k]}
        det = {"found": found_map, "missing": missing, "per_class": per_class, "unusable": dict(unusable),
               "heuristic_claims": dict(heuristic), "off_site": dict(off_by_class)}
        m = {"expected": sum(expected.values()), "found": sum(found.values()),
             "by_class": {k: {"expected": expected[k], "found": found[k],
                              "share": C.r6(found[k] / expected[k])} for k in expected},
             "not_claimed": sum(1 for x in missing if x["label"] == "not_claimed"),
             "not_drawn": sum(1 for x in missing if x["label"] == "not_drawn"),
             "heuristic_claims": dict(heuristic), "unusable": sum(unusable.values()),
             "off_site": dict(off_by_class)}
        if not expected:
            return C.record("C1", "not_applicable", m, thr), det
        fb = ""
        if missing:
            fb = (f"{len(missing)} usable source entit(ies) of a feature class are not in the model. Per class, "
                  "found of expected: " + ", ".join(f"{k} {found[k]}/{expected[k]}" for k in expected
                                                    if found[k] != expected[k]) + ". Missing: "
                  + C.few([f"handle {x['handle']} ({x['type']} on layer {x['layer']}, {x['label']}, at "
                           + (C.en(*x['at'][:2]) if x['at'] else 'no position')
                           + (", claimed by " + ", ".join(f"{o['class']} {o['id']}"
                                                           for o in x['claimed_by_other_class'])
                              if x['claimed_by_other_class'] else "") + ")" for x in missing]) + ".")
        return C.record("C1", "fail" if missing else "pass", m, thr,
                        affected=[f"handle:{x['handle']}" for x in missing], feedback=fb), det

    def c2():
        d.need("contract", "scene", "index", "model")
        thr = C.threshold(ctx, "C2", "context_entities")
        context = set(ctx.c("context_entities") or [])
        ents = d.model["entities"]
        Emap = d.model["features"]
        byh = d.by_handle
        tops = d.scene.get("top_levels") or []
        top_handles = {l["handle"] for l in d.index["levels"] if l["role"] == "top"}
        no_feature = [e for e in ents if e["layer_class"] not in (None, "terrain") and not e["belongs_to"]
                      and e.get("top_level") is None and e["layer"] not in context]
        no_source, wrong_source = [], []
        for f in d.features():
            if not Emap.get(f["id"]):
                continue
            hs = [C.norm_handle(h) for h in f["source"]["handles"]]
            if not any(h in byh for h in hs):
                no_source.append({"feature": f["id"], "class": f["class"], "handles": hs})
            bad = [{"handle": h, "derived_class": byh[h]["derived_class"]} for h in hs
                   if h in byh and byh[h]["derived_class"] not in (f["class"], "note", "unresolved")]
            if bad:
                wrong_source.append({"feature": f["id"], "class": f["class"], "handles": bad})
        for e in ents:
            k = e.get("top_level")
            if k is not None and C.norm_handle(tops[k].get("handle")) not in top_handles:
                no_source.append({"entity": e["i"], "top_level_handle": tops[k].get("handle")})
        double = []
        for h, fs in d.claims().items():
            if len(fs) > 1:
                double.append({"handle": h, "features": [f["id"] for f in fs], "beyond_first": len(fs) - 1})
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        groups = defaultdict(list)
        for e in ents:
            if not e["vertices"]:
                continue
            key = (e["type"], e["layer"], tuple(sorted((round(v[0] / th), round(v[1] / th), round(v[2] / lm))
                                                      for v in e["vertices"])))
            groups[key].append(e)
        duplicates = []
        for key, grp in groups.items():
            allowed = max(1, len(set().union(*[set(e["belongs_to"]) for e in grp])))
            if len(grp) > allowed:
                duplicates.append({"entities": [e["i"] for e in grp], "type": key[0], "layer": key[1],
                                   "beyond": len(grp) - allowed, "at": grp[0]["vertices"][0]})
        counts = {"no_feature": len(no_feature), "no_source": len(no_source), "wrong_source": len(wrong_source),
                  "double_claims": sum(x["beyond_first"] for x in double),
                  "duplicates": sum(x["beyond"] for x in duplicates)}
        bad = any(counts.values())
        fb = []
        if bad:
            fb.append("Counts: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + ".")
            if no_feature:
                fb.append("Entities with no scene feature: " + C.few(
                    [f"entity {e['i']} ({e['type']} on {e['layer']} at {C.en(*e['vertices'][0][:2])})"
                     if e["vertices"] else f"entity {e['i']} ({e['type']} on {e['layer']})" for e in no_feature]) + ".")
            if no_source:
                fb.append("Without a source in the survey: " + C.few(
                    [f"{x.get('class', 'top level')} {x.get('feature', x.get('entity'))}" for x in no_source]) + ".")
            if wrong_source:
                fb.append("Built from a source of another class: " + C.few(
                    [f"{x['class']} {x['feature']} claims " + ", ".join(
                        f"{h['handle']} ({h['derived_class']})" for h in x["handles"]) for x in wrong_source]) + ".")
            if double:
                fb.append("Handles claimed by more than one feature: " + C.few(
                    [f"{x['handle']} by {', '.join(x['features'])}" for x in double]) + ".")
            if duplicates:
                fb.append("Entities drawn more often than their features: " + C.few(
                    [f"entities {x['entities']} ({x['type']} on {x['layer']} at {C.en(*x['at'][:2])})"
                     for x in duplicates]) + ".")
        aff = ([f"entity:{e['i']}" for e in no_feature]
               + [f"{x['class']}:{x['feature']}" for x in no_source + wrong_source if "feature" in x]
               + [f"handle:{x['handle']}" for x in double]
               + [f"entity:{i}" for x in duplicates for i in x["entities"][1:]])
        det = {"no_feature": [e["i"] for e in no_feature], "no_source": no_source, "wrong_source": wrong_source,
               "double_claims": double, "duplicates": duplicates}
        return C.record("C2", "fail" if bad else "pass", counts, thr, affected=aff, feedback=" ".join(fb)), det

    def c3():
        d.need("contract", "scene", "index")
        thr = C.threshold(ctx, "C3", "classification.max_unclassified_share")
        ceiling = d.field("classification.max_unclassified_share")
        s = d.scene
        byh = d.by_handle
        if not d.index["entities"]:
            raise C.Unknown("undecidable", "The survey has no model-space entity.")
        off = off_site()
        N = sum(1 for e in d.index["entities"] if e["handle"] not in off)
        if N == 0:
            raise C.Unknown("undecidable", "Every model-space entity of the survey is off site (D9), so the share "
                                           "has no denominator.")
        nh = C.norm_handle
        t = s["terrain"]
        other = set()
        for f in d.features():
            other |= {nh(h) for h in f["source"]["handles"]}
        other |= {nh(h) for k in ("contours", "spot_levels") for h in (t.get("inputs") or {}).get(k, [])}
        other |= {nh(h) for h in t.get("check_contours") or []}
        for b in t.get("breaklines") or []:
            other |= {nh(h) for h in b.get("source_handles") or []}
        other |= {nh(h) for h in s.get("withheld_levels") or []}
        other |= {nh(x.get("handle")) for x in s.get("excluded_outliers") or []}
        for x in s.get("top_levels") or []:
            other.add(nh(x.get("handle")))
            if x.get("text_handle"):
                other.add(nh(x["text_handle"]))
        set_aside = [nh(h) for x in s.get("not_modelled") or [] for h in x.get("handles", [])]
        other |= set(set_aside)
        other |= {nh(h) for x in s.get("off_site") or [] for h in x.get("handles", [])}
        uncl = [nh(h) for x in s.get("unclassified") or [] for h in x.get("handles", [])]
        accounted = other | set(uncl)
        unaccounted = [e for e in d.index["entities"] if e["derived_class"] != "ignore"
                       and e["handle"] not in accounted]
        listed_twice = sorted(h for h in set(uncl) if h in other)
        miscounted = []
        for key in ("unclassified", "not_modelled", "off_site"):
            for x in s.get(key) or []:
                hs = [nh(h) for h in x.get("handles", [])]
                wrong_layer = [h for h in hs if h not in byh or byh[h]["layer"] != x.get("layer")]
                if x.get("count") != len(hs) or wrong_layer:
                    miscounted.append({"list": key, "layer": x.get("layer"), "count": x.get("count"),
                                       "handles": len(hs), "handles_on_another_layer": wrong_layer[:20]})
        wrongly_uncl = [h for h in uncl if h in byh and (
            byh[h]["derived_class"] == "ignore" or (byh[h]["derived_class"] == "draped" and byh[h]["usable"]))]
        wrongly_aside = [h for h in set_aside if h not in byh or byh[h]["derived_class"] != "note"]
        counted = ({h for h in uncl if h in byh} | {e["handle"] for e in unaccounted}) - off.handles
        U = len(counted)
        share = U / N
        u_by_layer = Counter(byh[h]["layer"] for h in counted)
        m = {"unaccounted": len(unaccounted), "listed_twice": len(listed_twice), "miscounted": len(miscounted),
             "wrongly_unclassified": len(wrongly_uncl), "wrongly_set_aside": len(wrongly_aside),
             "U": U, "N": N, "share": C.r6(share), "off_site_entities": len(off.handles),
             "U_by_layer": dict(u_by_layer),
             "ignored_by_layer": dict(Counter(e["layer"] for e in d.index["entities"]
                                              if e["derived_class"] == "ignore"))}
        bad = (unaccounted or listed_twice or miscounted or wrongly_uncl or wrongly_aside or share > ceiling)
        fb = []
        if bad:
            fb.append(f"unaccounted {len(unaccounted)}, listed_twice {len(listed_twice)}, miscounted "
                      f"{len(miscounted)}, wrongly_unclassified {len(wrongly_uncl)}, wrongly_set_aside "
                      f"{len(wrongly_aside)}; U = {U} of N = {N}, share {share:.4f} against the ceiling {ceiling}; "
                      f"{len(off.handles)} off-site entit(ies) are in neither U nor N. "
                      f"U by layer: {dict(u_by_layer)}.")
            if unaccounted:
                fb.append("Source entities in no scene list: " + C.few(
                    [f"handle {e['handle']} ({e['type']} on layer {e['layer']}, class {e['derived_class']})"
                     for e in unaccounted]) + ". By layer and type: "
                    + str(dict(Counter(f"{e['layer']} {e['type']}" for e in unaccounted))) + ".")
            if wrongly_uncl:
                fb.append("Listed as unclassified although ignored or draped: " + C.few(wrongly_uncl) + ".")
            if wrongly_aside:
                fb.append("Set aside as not modelled although not on a note layer: " + C.few(
                    [f"{h} ({byh[h]['type']} on {byh[h]['layer']}, class {byh[h]['derived_class']})"
                     if h in byh else h for h in wrongly_aside]) + ".")
            if miscounted:
                fb.append("Scene lists whose count or layer is wrong: " + C.few(
                    [f"{x['list']} layer {x['layer']} (count {x['count']}, handles {x['handles']})"
                     for x in miscounted]) + ".")
            if listed_twice:
                fb.append("Unclassified handles also in another list: " + C.few(listed_twice) + ".")
        aff = [f"handle:{e['handle']}" for e in unaccounted] + [f"handle:{h}" for h in
                                                                 wrongly_uncl + wrongly_aside + listed_twice]
        det = {"unaccounted": [{"handle": e["handle"], "layer": e["layer"], "type": e["type"],
                                "derived_class": e["derived_class"]} for e in unaccounted],
               "listed_twice": listed_twice, "miscounted": miscounted, "wrongly_unclassified": wrongly_uncl,
               "wrongly_set_aside": wrongly_aside}
        return C.record("C3", "fail" if bad else "pass", m, thr, affected=aff, feedback=" ".join(fb)), det

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {"C1": c1, "C2": c2, "C3": c3})
    C.write_evidence(ctx, "completeness.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
