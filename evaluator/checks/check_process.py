"""Process criteria X1, X2, X3, X4. Writes evidence/process.json."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_process.py"
SELECTOR = C.REPO / "evaluator" / "select_holdout.py"


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx, want=("inputs", "index", "scene"))
    inp = d.inputs

    def baseline():
        """inputs.json of the baseline round, or None in the baseline round itself."""
        d.need("inputs")
        b = inp.get("baseline_round")
        if b == ctx.round:
            return None
        other, err = C.try_json(ctx.round_eval(b) / "evidence" / "inputs.json")
        if other is None:
            raise C.Unknown("evaluator-environment",
                            f"The baseline round's evidence/inputs.json (round {b}) cannot be read: {err}.")
        return other

    def x1():
        d.need("inputs")
        base = baseline()
        errs = inp["schema_errors"]["contract"]
        m = {"schema_errors": len(errs), "baseline_round": inp.get("baseline_round")}
        fb = []
        det = {"schema_errors": errs}
        if errs:
            fb.append("contract.yaml does not validate against the contract schema: "
                      + C.few([f"{e['path'] or '(root)'}: {e['message']}" for e in errs], 5) + ".")
        if base is not None:
            a, b = inp["contract_sections_sha256"], base.get("contract_sections_sha256") or {}
            changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            m["tolerances_changed"] = 1 if "tolerances" in changed else 0
            m["changed_sections"] = [k for k in changed if k != "tolerances"]
            if m["tolerances_changed"]:
                now, then = inp.get("contract_tolerances") or {}, base.get("contract_tolerances") or {}
                diff = {k: {"baseline": then.get(k), "now": now.get(k)}
                        for k in sorted(set(now) | set(then)) if now.get(k) != then.get(k)}
                det["tolerances_differing"] = diff
                fb.append(f"The contract's tolerances differ from those of baseline round {inp['baseline_round']}: "
                          + C.few([f"{k} was {v['baseline']} and is {v['now']}" for k, v in diff.items()]) + ".")
            if m["changed_sections"]:
                fb.append("Other contract sections changed since the baseline round (reported, not failed): "
                          + ", ".join(m["changed_sections"]) + ".")
        else:
            m["changed_sections"] = []
        bad = m["schema_errors"] > 0 or m.get("tolerances_changed", 0) > 0
        if bad:
            fb.append("No threshold in this verdict can be relied on.")
        return C.record("X1", "fail" if bad else "pass", m, C.threshold(ctx, "X1"), feedback=" ".join(fb)), det

    def x2():
        d.need("inputs")
        base = baseline()
        comps, fb = [], []
        a, b = inp.get("model_sha256_build"), inp.get("model_sha256_copy")
        if a is None or b is None:
            raise C.Unknown("builder-input", "The delivered model is missing, so there is no copy to compare.")
        comps.append({"comparison": 1, "ok": a == b, "build": a, "copy": b})
        model, copy = ctx.build / inp["model_file"], ctx.eval / inp["model_file"]
        a2 = C.sha256_file(model) if model.is_file() else None
        b2 = C.sha256_file(copy) if copy.is_file() else None
        comps.append({"comparison": 2, "ok": a2 == a and b2 == b, "build_now": a2, "copy_now": b2,
                      "hashed": "when check_process.py ran; the gate hashes both files again after the last check"})
        det = {}
        if base is not None:
            ok3 = inp.get("protected_digest") == base.get("protected_digest")
            comps.append({"comparison": 3, "ok": ok3, "now": inp.get("protected_digest"),
                          "baseline": base.get("protected_digest")})
            if not ok3:
                old = {p["path"]: p["sha256"] for p in base.get("protected_files") or []}
                new = {p["path"]: p["sha256"] for p in inp.get("protected_files") or []}
                det["protected_files_changed"] = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
                fb.append("The protected folders differ from the baseline round: "
                          + C.few(det["protected_files_changed"]) + ".")
            ok4 = inp.get("stage") == base.get("stage")
            comps.append({"comparison": 4, "ok": ok4, "now": inp.get("stage"), "baseline": base.get("stage"),
                          "decided_now": inp.get("stage_decided_by"), "decided_baseline": base.get("stage_decided_by")})
            if not ok4:
                fb.append(f"The job's stage is {inp.get('stage')} ({inp.get('stage_decided_by')}) and was "
                          f"{base.get('stage')} ({base.get('stage_decided_by')}) in the baseline round.")
        if not comps[0]["ok"]:
            fb.append(f"The copy's SHA-256 {b} is not the delivered model's {a}.")
        if not comps[1]["ok"]:
            fb.append(f"The model files changed during the evaluation: build {a} then {a2}; copy {b} then {b2}.")
        if not comps[0]["ok"] or not comps[1]["ok"]:
            fb.append("The verdict does not describe the submitted model.")
        mism = sum(1 for c in comps if not c["ok"])
        det["comparisons"] = comps
        return C.record("X2", "fail" if mism else "pass",
                        {"mismatches": mism, "comparisons_counted": len(comps),
                         "baseline_round": inp.get("baseline_round")},
                        C.threshold(ctx, "X2", "stage"), feedback=" ".join(fb)), det

    def holdout_handles():
        data, err = C.try_json(ctx.job / "holdout.json")
        if data is None:
            raise C.Unknown("undecidable", f"holdout.json cannot be used: {err}.")
        if isinstance(data, dict):
            data = data.get("handles", [])
        return {C.norm_handle(h) for h in data}

    def x3():
        d.need("contract", "scene")
        frac = d.field("validation.holdout_fraction")
        conds, fb = [], []
        sk = d.scene.get("build_kind")
        conds.append({"condition": 1, "ok": sk == ctx.kind, "scene": sk, "given": ctx.kind})
        if sk != ctx.kind:
            fb.append(f"The scene file states build kind '{sk}'; the orchestrator gave '{ctx.kind}'.")
        withheld = {C.norm_handle(h) for h in d.scene.get("withheld_levels") or []}
        if ctx.kind == "validation" and frac > 0:
            if not SELECTOR.is_file():
                raise C.Unknown("evaluator-environment",
                                "evaluator/select_holdout.py does not exist, so the withheld levels cannot be "
                                "compared with the selector's.")
            raise C.Unknown("evaluator-environment",
                            "evaluator/select_holdout.py exists but this script has no agreed way to call it.")
        conds.append({"condition": 4, "ok": not withheld, "withheld_levels": sorted(withheld)})
        if withheld:
            fb.append(f"The scene file lists {len(withheld)} withheld level(s) on a build that withholds none: "
                      + C.few(sorted(withheld)) + ".")
        failing = sum(1 for c in conds if not c["ok"])
        return C.record("X3", "fail" if failing else "pass",
                        {"conditions_failing": failing, "conditions_counted": len(conds)},
                        C.threshold(ctx, "X3", "validation.holdout_fraction", "validation.holdout_seed"),
                        affected=[f"handle:{h}" for h in sorted(withheld)] if withheld else [],
                        feedback=" ".join(fb)), {"conditions": conds}

    def x4():
        d.need("contract")
        frac = d.field("validation.holdout_fraction")
        thr = C.threshold(ctx, "X4", "tolerances.horizontal_m", "validation.holdout_fraction")
        if ctx.kind == "validation" or frac == 0:
            return C.record("X4", "not_applicable", {}, thr), {}
        if not SELECTOR.is_file():
            raise C.Unknown("evaluator-environment", "evaluator/select_holdout.py does not exist, so no "
                                                     "validation build can be made.")
        d.need("inputs", "scene")
        th = d.tol("horizontal_m")
        prev_eval = ctx.round_eval(ctx.round - 1)
        diffs, det = [], {}
        pv, pi = None, None
        if (prev_eval / "verdict.json").is_file() or (prev_eval / "evidence" / "inputs.json").is_file():
            pv, e1 = C.try_json(prev_eval / "verdict.json")
            pi, e2 = C.try_json(prev_eval / "evidence" / "inputs.json")
            if pv is None or pi is None:
                raise C.Unknown("evaluator-environment",
                                f"The records of round {ctx.round - 1} exist and cannot be read: {e1 or e2}.")
        if pv is None:
            diffs.append({"difference": 1, "field": "verdict of round n-1", "previous": None, "now": None})
        else:
            if pv.get("build_kind") != "validation" or pv.get("verdict") != "PASS":
                diffs.append({"difference": 1, "previous": [pv.get("build_kind"), pv.get("verdict")],
                              "expected": ["validation", "PASS"]})
            if pv.get("spec_version") != C.spec()["version"]:
                diffs.append({"difference": 2, "field": "spec_version", "previous": pv.get("spec_version"),
                              "now": C.spec()["version"]})
            if pi.get("contract_sha256") != d.inputs.get("contract_sha256"):
                diffs.append({"difference": 2, "field": "contract_sha256", "previous": pi.get("contract_sha256"),
                              "now": d.inputs.get("contract_sha256")})
            a, b = pi.get("scene_snapshot") or {}, d.inputs.get("scene_snapshot") or {}
            if a.get("pipeline_parameters_sha256") != b.get("pipeline_parameters_sha256"):
                diffs.append({"difference": 3, "previous": a.get("pipeline_parameters_sha256"),
                              "now": b.get("pipeline_parameters_sha256")})
            fa = {f["id"]: f for f in a.get("features") or []}
            fb_ = {f["id"]: f for f in b.get("features") or []}
            for fid in sorted(set(fa) | set(fb_), key=str):
                if fid not in fa or fid not in fb_:
                    diffs.append({"difference": 4, "feature": fid, "field": "id",
                                  "previous": fid in fa, "now": fid in fb_})
                    continue
                x, y = fa[fid], fb_[fid]
                for field, gx, gy in (("class", x.get("class"), y.get("class")),
                                      ("source.handles", x["source"]["handles"], y["source"]["handles"]),
                                      ("dimensions", x.get("dimensions"), y.get("dimensions"))):
                    if gx != gy:
                        diffs.append({"difference": 4, "feature": fid, "field": field, "previous": gx, "now": gy})
                px = np.array(x["geometry"]["points"] or [], float).reshape(-1, 3)
                py = np.array(y["geometry"]["points"] or [], float).reshape(-1, 3)
                if len(px) != len(py):
                    diffs.append({"difference": 4, "feature": fid, "field": "geometry.points (count)",
                                  "previous": len(px), "now": len(py)})
                elif len(px) and float(np.linalg.norm((px - py)[:, :2], axis=1).max()) > th:
                    diffs.append({"difference": 4, "feature": fid, "field": "geometry.points",
                                  "largest_plan_move_m": C.r6(np.linalg.norm((px - py)[:, :2], axis=1).max())})
            da, db = (a.get("terrain") or {}).get("decimated"), (b.get("terrain") or {}).get("decimated")
            if bool(da) != bool(db):
                diffs.append({"difference": 5, "previous": da, "now": db})
        det["differences"] = diffs
        fb = []
        if any(x["difference"] == 1 for x in diffs):
            fb.append("The contract asks for a validation build before delivery; round "
                      f"{ctx.round - 1} is not a validation build that passed.")
        if diffs:
            fb.append(f"{len(diffs)} difference(s) from round {ctx.round - 1}: "
                      + C.few([str(x) for x in diffs], 5) + ".")
        aff = sorted({f"{fb_[x['feature']].get('class') if x['feature'] in fb_ else 'feature'}:{x['feature']}"
                      for x in diffs if x.get("feature")}) if diffs and pv is not None else []
        return C.record("X4", "fail" if diffs else "pass", {"differences": len(diffs)}, thr, affected=aff,
                        feedback=" ".join(fb)), det

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {"X1": x1, "X2": x2, "X3": x3, "X4": x4})
    C.write_evidence(ctx, "process.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
