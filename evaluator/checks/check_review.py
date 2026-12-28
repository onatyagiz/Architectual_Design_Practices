"""Stage 1 criterion T8, with D8 (levels a label names). Writes evidence/review.json.

The file's details hold `confirmed_not_ground`, which P2 reads.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_review.py"
NAMING = re.compile(r"^\s*([A-Za-z][A-Za-z ./-]*[A-Za-z])\s*=\s*([-+]?[0-9]+(\.[0-9]+)?)\s*m?\s*$")


def naming_labels(index: dict, fw: float, lm: float, match=None) -> list:
    """D8: the naming labels of the survey, with value and allowance in metres.

    match: the contract's survey.level_label_match_m, or None for a contract written before the field existed;
    the allowance is then one unit of the last decimal place written, plus tolerances.level_match_m."""
    out = []
    for e in index["entities"]:
        if e["derived_class"] != "note" or e["type"] not in ("TEXT", "MTEXT") or not e.get("position"):
            continue
        m = NAMING.match(e.get("text") or "")
        if not m:
            continue
        number = m.group(2)
        decimals = len(number.split(".")[1]) if "." in number else 0
        out.append({"handle": e["handle"], "text": e["text"].strip(), "name": m.group(1),
                    "value": float(number) * fw,
                    "allowance": match if match is not None else 10.0 ** -decimals * fw + lm,
                    "x": e["position"][0], "y": e["position"][1]})
    return out


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx)

    def t8():
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "log", "index", "model", written=True)
        th, lm = d.tol("horizontal_m"), d.tol("level_match_m")
        thr = C.threshold(ctx, "T8", "tolerances.horizontal_m", "tolerances.level_match_m",
                          "survey.level_label_reach_m", "survey.level_label_match_m", "survey.written_units")
        match = ctx.c("survey.level_label_match_m")
        match = float(match) if isinstance(match, (int, float)) and not isinstance(match, bool) else None
        reach = ctx.c("survey.level_label_reach_m")
        from_contract = isinstance(reach, (int, float)) and not isinstance(reach, bool)
        fw = C.UNIT_FACTORS[d.index["written_unit"]]
        review = d.log.get("survey_review") if isinstance(d.log.get("survey_review"), dict) else {}
        decided = [x for x in review.get("decided") or [] if isinstance(x, dict)]
        questions = [x for x in review.get("questions") or [] if isinstance(x, dict)]
        nh = C.norm_handle
        X, entry_of = [], {}
        for x in decided:
            for h in x.get("handles") or []:
                if nh(h) not in entry_of:
                    X.append(nh(h))
                    entry_of[nh(h)] = x
        Q = []
        for q in questions:
            Q += [nh(h) for h in q.get("handles") or [] if nh(h) not in Q]
        spots = [l for l in d.ground_levels() if l["kind"] == "spot"]
        spot_of = {l["handle"]: l for l in spots}
        reasons = {nh(x.get("handle")): x.get("reason") for x in d.scene.get("excluded_outliers") or []}

        # D8
        labels = naming_labels(d.index, fw, lm, match)
        sxy = np.array([[l["x"], l["y"]] for l in spots], float).reshape(-1, 2)
        sz = np.array([l["z"] for l in spots], float)
        named = {}       # handle -> {label, distance}
        for lab in labels:
            if not len(spots):
                break
            dist = np.hypot(sxy[:, 0] - lab["x"], sxy[:, 1] - lab["y"])
            fits = np.abs(sz - lab["value"]) <= lab["allowance"]
            if from_contract:
                hit = np.nonzero(fits & (dist <= reach))[0]
            else:
                cand = np.nonzero(fits)[0]
                hit = cand[dist[cand] == dist[cand].min()] if len(cand) else cand
            for k in hit:
                h = spots[int(k)]["handle"]
                if h not in named or dist[k] < named[h]["distance"]:
                    named[h] = {"label": lab["handle"], "text": lab["text"], "distance": C.r6(dist[k])}

        V = np.array(d.model["terrain"]["vertices"], float).reshape(-1, 3)
        tree = cKDTree(V[:, :2]) if len(V) else None
        outside_X = [l for l in spots if l["handle"] not in entry_of]
        otree = cKDTree(np.array([[l["x"], l["y"]] for l in outside_X], float)) if outside_X else None

        def nearest_label(l):
            if not labels:
                return None
            best = min(labels, key=lambda lab: np.hypot(lab["x"] - l["x"], lab["y"] - l["y"]))
            return {"label": best["handle"], "text": best["text"],
                    "distance": C.r6(np.hypot(best["x"] - l["x"], best["y"] - l["y"]))}

        not_a_level = sorted({h for h in X + Q if h not in spot_of})
        no_reason, in_terrain, not_named, rows = [], [], [], []
        for h in X:
            e = entry_of[h]
            if not str(e.get("decision") or "").strip() or not str(e.get("basis") or "").strip() \
                    or not str(reasons.get(h) or "").strip():
                no_reason.append(h)
            l = spot_of.get(h)
            if l is None:
                continue
            row = {"handle": h, "layer": l["layer"], "level": l["z"], "at": [l["x"], l["y"]],
                   "reason": reasons.get(h), "named_by": named.get(h), "nearest_label": nearest_label(l),
                   "stand_off": None, "in_terrain_vertex": None}
            if tree is not None:
                _, k = tree.query([l["x"], l["y"]])
                row["stand_off"] = C.r6(l["z"] - V[k, 2])
                for v in tree.query_ball_point([l["x"], l["y"]], th):
                    if abs(V[v, 2] - l["z"]) > lm:
                        continue
                    excused = False
                    if otree is not None:
                        for o in otree.query_ball_point(V[v, :2], th):
                            if abs(outside_X[o]["z"] - V[v, 2]) <= lm:
                                excused = True
                    if not excused:
                        row["in_terrain_vertex"] = C.pt(V[v])
                        in_terrain.append(h)
                        break
            if h not in named:
                not_named.append(h)
            rows.append(row)
        q_incomplete = [i for i, q in enumerate(questions)
                        if not str(q.get("question") or "").strip() or not str(q.get("default") or "").strip()
                        or not q.get("handles")]
        asked_left = sorted(set(X) & set(Q))
        confirmed = [h for h in X if h in spot_of and h in named]
        levels_stage = next((s for s in d.log.get("stages") or []
                             if isinstance(s, dict) and s.get("stage") == "levels"), {})
        log_ng, log_q = levels_stage.get("not_ground", 0), levels_stage.get("questions", 0)
        m = {"X": len(X), "Q": len(Q), "not_a_level": len(not_a_level), "no_reason": len(no_reason),
             "in_terrain": len(in_terrain), "not_named": len(not_named),
             "questions_incomplete": len(q_incomplete), "asked_and_left_out": len(asked_left),
             "confirmed_not_ground": len(confirmed), "naming_labels": len(labels),
             "named_and_kept": len([h for h in named if h not in entry_of]),
             "label_reach_from": "contract survey.level_label_reach_m" if from_contract else "fallback of D8",
             "label_allowance_from": ("contract survey.level_label_match_m" if match is not None
                                      else "fallback of D8"),
             "build_log_not_ground": log_ng, "build_log_not_ground_equals_X": log_ng == len(X),
             "build_log_questions": log_q, "build_log_questions_equals_Q": log_q == len(Q)}
        bad = sorted(set(not_a_level + no_reason + in_terrain + not_named + asked_left))
        fails = bad or q_incomplete
        fb = []
        if fails:
            fb.append(f"X holds {len(X)} level(s) and Q {len(Q)}. not_a_level {len(not_a_level)}, no_reason "
                      f"{len(no_reason)}, in_terrain {len(in_terrain)}, not_named {len(not_named)}, "
                      f"questions_incomplete {len(q_incomplete)}, asked_and_left_out {len(asked_left)}. The reach "
                      f"of a label ({reach if from_contract else 'none'}) comes from "
                      f"{'the contract' if from_contract else 'the fallback of D8'}.")
            by = {r["handle"]: r for r in rows}
            parts = []
            for h in bad:
                r = by.get(h)
                kinds = [k for k, lst in (("not_a_level", not_a_level), ("no_reason", no_reason),
                                          ("in_terrain", in_terrain), ("not_named", not_named),
                                          ("asked_and_left_out", asked_left)) if h in lst]
                if r is None:
                    parts.append(f"handle {h} ({', '.join(kinds)})")
                    continue
                nl = r["nearest_label"]
                parts.append(
                    f"handle {h} on layer {r['layer']}, level {r['level']} at {C.en(*r['at'])} "
                    f"({', '.join(kinds)}; builder's reason: {r['reason'] or 'none'}; nearest naming label: "
                    + (f"'{nl['text']}' {nl['distance']:.2f} m away" if nl else "none")
                    + f"; stand_off {r['stand_off']}"
                    + (f"; terrain vertex at {r['in_terrain_vertex']}" if r["in_terrain_vertex"] else "") + ")")
            if parts:
                fb.append("Offending levels: " + C.few(parts, 8) + ".")
            if q_incomplete:
                fb.append(f"Question entries with an empty question, default or handles: {q_incomplete}.")
            if not_named:
                fb.append("Likely cause: level left out for standing off its neighbours with no label beside it.")
        det = {"confirmed_not_ground": confirmed, "X": X, "Q": Q, "levels_left_out": rows,
               "not_a_level": not_a_level, "no_reason": no_reason, "in_terrain": in_terrain,
               "not_named": not_named, "questions_incomplete": q_incomplete, "asked_and_left_out": asked_left,
               "named_and_kept": sorted(h for h in named if h not in entry_of),
               "naming_labels": [{k: (C.r6(v) if isinstance(v, float) else v) for k, v in lab.items()}
                                 for lab in labels]}
        return C.record("T8", "fail" if fails else "pass", m, thr, affected=[f"handle:{h}" for h in bad],
                        feedback=" ".join(fb)), det

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {"T8": t8})
    C.write_evidence(ctx, "review.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
