"""Intake criteria G1 to G5. Writes evidence/intake.json."""

from __future__ import annotations

import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/check_intake.py"
NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")
CONTOURS = ("contour_major", "contour_minor")


def numbers_at(entity: dict) -> list:
    """Numbers written in an entity's text or attribute values."""
    out = []
    for s in [entity.get("text")] + list((entity.get("attributes") or {}).values()):
        if s:
            out += [float(n) for n in NUMBER.findall(str(s))]
    return out


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    d = C.Data(ctx)

    def g1():
        d.need("contract", "inputs", "scene", "index")
        src = d.scene["source"]
        ix = d.index
        conds, fb = [], []

        def cond(n, ok, text, **values):
            conds.append({"condition": n, "ok": bool(ok), **values})
            if not ok:
                fb.append(f"({n}) {text}")

        errs = d.inputs["schema_errors"]["scene"]
        cond(1, not errs, "scene.json does not validate against the scene schema: "
             + C.few([f"{e['path'] or '(root)'}: {e['message']}" for e in errs], 3) + ".", errors=len(errs))
        cond(2, d.inputs.get("survey_sha256") == src.get("sha256"),
             f"The survey file's SHA-256 is {d.inputs.get('survey_sha256')}; the scene states {src.get('sha256')}.",
             survey=d.inputs.get("survey_sha256"), scene=src.get("sha256"))
        cond(3, d.scene.get("job_id") == ctx.c("job_id"),
             f"Scene job_id '{d.scene.get('job_id')}' is not the contract's '{ctx.c('job_id')}'.")
        cond(4, src.get("drawing_units") == ix["drawing_unit"],
             f"The scene states drawing unit '{src.get('drawing_units')}'; the drawing unit is "
             f"'{ix['drawing_unit']}' ({ix['drawing_unit_source']}).",
             scene=src.get("drawing_units"), survey=ix["drawing_unit"])
        cond(5, src.get("written_units") == ix["written_unit"],
             f"The scene states written unit '{src.get('written_units')}'; the written unit is "
             f"'{ix['written_unit']}'.", scene=src.get("written_units"), survey=ix["written_unit"])
        enc = ix["encodings"]
        nolevel = Counter(m["layer"] for m in ix["unpaired_markers"]
                          if m["derived_class"] in ("spot_level",)) + Counter(
            c["layer"] for c in ix["contours_without_level"] + ix["contours_conflicting_labels"])
        cond(6, bool(enc) and src.get("elevation_encoding") in enc,
             f"The survey's levels use the encodings {enc or 'none'}; the scene states "
             f"'{src.get('elevation_encoding')}'. Level entities with no level, by layer: {dict(nolevel) or 'none'}."
             + ("" if enc else " The model was built from a survey with no recoverable level."),
             found=enc, scene=src.get("elevation_encoding"), no_level_by_layer=dict(nolevel))
        datum = ctx.c("survey.vertical_datum")
        if datum is not None:
            cond(7, src.get("vertical_datum") == datum,
                 f"The contract's vertical datum is '{datum}'; the scene states '{src.get('vertical_datum')}'.")
        failing = [c["condition"] for c in conds if not c["ok"]]
        if failing:
            fb.append("Likely cause: cause not determined." if 2 not in failing
                      else "Likely cause: stale scene file.")
        return C.record("G1", "fail" if failing else "pass",
                        {"conditions_counted": len(conds), "conditions_holding": len(conds) - len(failing),
                         "conditions_failing": failing},
                        C.threshold(ctx, "G1", "job_id", "survey.file", "survey.drawing_units",
                                    "survey.written_units", "survey.vertical_datum"),
                        feedback=" ".join(fb)), {"conditions": conds}

    def g2():
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "index")
        th, tf = d.tol("horizontal_m"), d.tol("terrain_fit_m")
        limit = d.field("intake.max_origin_distance_m")
        reach, at = 0.0, None
        for e in d.index["entities"]:
            if e["derived_class"] == "ignore":
                continue
            pts = (e.get("trace") or []) + [c[:2] for c in e.get("corners") or []]
            if not pts:
                continue
            a = np.array(pts, float)
            r = np.hypot(a[:, 0], a[:, 1])
            k = int(np.argmax(r))
            if r[k] > reach:
                reach, at = float(r[k]), {"handle": e["handle"], "layer": e["layer"], "at": C.pt(a[k])}
        sv = np.array(d.scene["terrain"].get("vertices", []), float).reshape(-1, 3)
        extent = float(np.hypot(sv[:, 0], sv[:, 1]).max()) if len(sv) else 0.0
        off = d.offset
        ground = d.ground_levels()
        m = {"survey_reach": C.r6(reach), "scene_extent": C.r6(extent), "origin_offset": C.pt(off),
             "scene_extent_counted": reach > limit, "pairs": 0}
        thr = C.threshold(ctx, "G2", "intake.max_origin_distance_m", "tolerances.horizontal_m",
                          "tolerances.terrain_fit_m")
        det = {"survey_reach_at": at}
        if not ground or not len(sv):
            raise C.Unknown("undecidable", "There is no anchor pair: the survey has no ground level or the scene "
                                           "has no terrain vertex.", m)
        L = np.array([[l["x"], l["y"], l["z"]] for l in ground], float)
        W = sv + off
        dist, idx = cKDTree(W[:, :2]).query(L[:, :2])
        delta = L - W[idx]
        med = np.median(delta[:, :2], axis=0)
        rxy = float(np.hypot(*med))
        close = dist <= th
        m.update({"pairs": len(L), "residual_xy": C.r6(rxy), "median_residual_vector": C.pt(med),
                  "residual_z_n": int(close.sum())})
        fails, fb = [], []
        if reach > limit and extent > limit:
            fails.append(1)
            fb.append(f"(1) The survey reaches {reach:.1f} m from its origin and the scene terrain still reaches "
                      f"{extent:.1f} m from the scene origin; the limit is {limit} m. Likely cause: scene left at "
                      f"survey coordinates.")
        if rxy > th:
            fails.append(2)
            fb.append(f"(2) residual_xy is {rxy:.4f} m over {len(L)} pairs (median vector "
                      f"{med[0]:.4f}, {med[1]:.4f}); the tolerance is {th} m. Scene offset {C.pt(off)}. Likely "
                      f"cause: offset applied twice or with the wrong sign.")
        rz = None
        if close.any():
            rz = abs(float(np.median(delta[close, 2])))
            m["residual_z"] = C.r6(rz)
            if rz > tf:
                fails.append(3)
                fb.append(f"(3) residual_z is {rz:.4f} m over {int(close.sum())} pairs; the tolerance is {tf} m.")
        if fails:
            status = "fail"
        elif rz is None:
            raise C.Unknown("undecidable", "No ground level has a scene terrain vertex within "
                                           "tolerances.horizontal_m in plan, so residual_z cannot be measured.", m)
        else:
            status = "pass"
        return C.record("G2", status, m, thr, feedback=" ".join(fb)), det

    def g3():
        d.need("contract", "scene", "log")
        name = d.field("survey.file")
        ext = Path(name.replace("\\", "/")).suffix.lower()
        pdf = ext == ".pdf"
        sdeg = d.scene["source"].get("degraded", False) is True
        ldeg = d.log.get("degraded", False) is True
        accept = ctx.c("intake.accept_degraded_pdf") is True
        fails = []
        if sdeg != pdf:
            fails.append(1)
        if pdf and not accept:
            fails.append(2)
        if ldeg != sdeg:
            fails.append(3)
        m = {"extension": ext, "scene_degraded": sdeg, "build_log_degraded": ldeg, "accept_degraded_pdf": accept,
             "conditions_failing": fails}
        fb = "" if not fails else (f"Condition(s) {fails} failed: the survey file has the extension '{ext}', scene "
                                   f"source.degraded is {sdeg}, the build log's degraded is {ldeg}, and "
                                   f"intake.accept_degraded_pdf is {accept}.")
        return C.record("G3", "fail" if fails else "pass", m,
                        C.threshold(ctx, "G3", "survey.file", "intake.accept_degraded_pdf"), feedback=fb), {}

    def g4():
        d.need("contract", "scene", "index")
        lm = d.tol("level_match_m")
        thr = C.threshold(ctx, "G4", "survey.contour_interval_m", "tolerances.level_match_m")
        ix = d.index
        contours = [e for e in ix["entities"] if e["derived_class"] in CONTOURS and e["type"] in C.LINE_TYPES]
        excluded = d.scene.get("excluded_outliers") or []
        if not contours and not excluded:
            return C.record("G4", "not_applicable", {"contours": 0, "excluded_outliers": 0}, thr), {}
        interval = d.field("survey.contour_interval_m")
        zs = defaultdict(list)
        for l in ix["levels"]:
            if l["role"] == "contour":
                zs[l["handle"]].append(l["z"])
        off, mixed, info = set(), set(), {}
        for h, z in zs.items():
            lo, hi = min(z), max(z)
            is_mixed = hi - lo > lm
            is_off = False
            for e in (lo, hi) if not is_mixed else z:
                r = math.fmod(e, interval)
                if r < 0:
                    r += interval
                if min(r, interval - r) > lm:
                    is_off = True
            if is_off:
                off.add(h)
            if is_mixed:
                mixed.add(h)
            if is_off or is_mixed:
                info[h] = {"handle": h, "layer": d.by_handle[h]["layer"], "level_min": lo, "level_max": hi,
                           "nearest_multiple": C.r6(round(lo / interval) * interval),
                           "off_interval": is_off, "mixed": is_mixed}
        conflicting = {c["handle"] for c in ix["contours_conflicting_labels"]}
        without = {c["handle"] for c in ix["contours_without_level"]}
        t = d.scene["terrain"]
        used = {C.norm_handle(h) for h in (t.get("inputs") or {}).get("contours", [])} | {
            C.norm_handle(h) for h in t.get("check_contours") or []}
        flagged = off | mixed | conflicting | without
        used_unreported = sorted(flagged & used)
        contour_handles = {e["handle"] for e in contours}
        confirmed, unconfirmed = [], []
        for x in excluded:
            h = C.norm_handle(x.get("handle"))
            if h in flagged:
                confirmed.append(h)
            elif h in contour_handles:
                unconfirmed.append({"handle": h, "reason": x.get("reason")})
        for h in flagged:
            row = info.setdefault(h, {"handle": h, "layer": d.by_handle[h]["layer"]})
            row["conflicting_labels"] = h in conflicting
            row["without_level"] = h in without
            row["used"] = h in used
            row["excluded"] = h in confirmed
        m = {"contours": len(contours), "contours_with_level": len(zs), "off_interval": len(off),
             "mixed": len(mixed), "conflicting_labels": len(conflicting), "without_level": len(without),
             "used_unreported": len(used_unreported), "confirmed_exclusions": len(confirmed),
             "unconfirmed_exclusions": len(unconfirmed)}
        fb = []
        if used_unreported:
            rows = [info[h] for h in used_unreported]
            fb.append(f"{len(used_unreported)} contour(s) that fail the interval test ({interval} m, within {lm} m) "
                      "are used and not reported: "
                      + C.few([f"handle {r['handle']} on layer {r['layer']}"
                               + (f", level {r['level_min']}" + (f" to {r['level_max']}" if r.get('mixed') else "")
                                  + f", nearest multiple {r['nearest_multiple']}" if "level_min" in r else "")
                               + (", conflicting labels" if r.get("conflicting_labels") else "")
                               + (", no level" if r.get("without_level") else "") for r in rows]) + ".")
        for u in unconfirmed:
            fb.append(f"Excluded contour {u['handle']} ({u['reason']}): not confirmed by the interval test; a "
                      "person must accept it.")
        return C.record("G4", "fail" if used_unreported else "pass", m, thr,
                        affected=[f"handle:{h}" for h in used_unreported], feedback=" ".join(fb)), {
            "flagged": sorted(info.values(), key=lambda r: r["handle"]), "off_interval": sorted(off),
            "mixed": sorted(mixed), "confirmed_exclusions": sorted(confirmed),
            "unconfirmed_exclusions": unconfirmed, "used_unreported": used_unreported}

    def g5():
        from scipy.spatial import cKDTree
        d.need("contract", "scene", "index", "model")
        ix = d.index
        thr = C.threshold(ctx, "G5", "survey.written_units", "survey.drawing_units", "tolerances.terrain_fit_m",
                          "tolerances.dimension_m")
        th, tf, td = d.tol("horizontal_m"), d.tol("terrain_fit_m"), d.tol("dimension_m")
        m = {"drawing_unit": ix["drawing_unit"], "written_unit": ix["written_unit"]}
        fails, fb = [], []
        if ix["written_unit"] is None:
            fails.append(1)
            fb.append(f"(1) The drawing unit is '{ix['drawing_unit']}' and the written unit is not determined; the "
                      "build should have stopped. Likely cause: survey.written_units not set for a drawing that is "
                      "not in metres.")
            return C.record("G5", "fail", {**m, "conditions_failing": fails}, thr, feedback=" ".join(fb)), {}
        fw = C.UNIT_FACTORS[ix["written_unit"]]
        written = [l for l in d.ground_levels() if l["encoding"] in ("block-attribute", "text")]
        V = np.array(d.model["terrain"]["vertices"], float).reshape(-1, 3)
        res = []
        if written and len(V):
            tree = cKDTree(V[:, :2])
            dist, idx = tree.query(np.array([[l["x"], l["y"]] for l in written], float))
            for l, dd, k in zip(written, dist, idx):
                if dd <= th:
                    res.append(abs(V[k, 2] - l["z"]))
        m["level_scale_n"] = len(res)
        if res:
            med = float(np.median(res))
            m["level_scale_residual"] = C.r6(med)
            if med > tf:
                fails.append(2)
                fit = None
                raw = [(V[k, 2], l["z"] / fw) for l, dd, k in zip(written, dist, idx) if dd <= th]
                for u, f in C.UNIT_FACTORS.items():
                    if u != ix["written_unit"] and float(np.median([abs(z - n * f) for z, n in raw])) <= tf:
                        fit = u
                fb.append(f"(2) level_scale_residual is {med:.4f} m over n = {len(res)} written levels; the "
                          f"tolerance is {tf} m. " + (f"The unit '{fit}' would make it fit." if fit
                                                      else "No unit of D1 makes it fit."))
        errors = []
        for f in d.features():
            for name, entry in (f.get("dimensions") or {}).items():
                if name == "stem_diameter" or entry.get("provenance") != "measured":
                    continue
                src = str(entry.get("source", ""))
                if not src.startswith("handle:"):
                    continue
                e = d.by_handle.get(C.norm_handle(src[7:]))
                if e is None or e["type"] not in ("TEXT", "MTEXT", "INSERT"):
                    continue
                nums = numbers_at(e)
                if any(abs(n * fw - entry["value"]) <= td for n in nums):
                    continue
                for u, fu in C.UNIT_FACTORS.items():
                    hit = [n for n in nums if u != ix["written_unit"] and abs(n * fu - entry["value"]) <= td]
                    if hit:
                        errors.append({"feature": f["id"], "class": f["class"], "dimension": name,
                                       "value": entry["value"], "written": hit[0], "unit_that_fits": u})
                        break
        m["dimension_unit_errors"] = len(errors)
        if errors:
            fails.append(3)
            fb.append("(3) Dimensions read in another unit than the written unit: "
                      + C.few([f"{e['feature']} {e['dimension']} = {e['value']} m from the written number "
                               f"{e['written']}, which fits in {e['unit_that_fits']}" for e in errors]) + ".")
        m["conditions_failing"] = fails
        return C.record("G5", "fail" if fails else "pass", m, thr,
                        affected=[f"{e['class']}:{e['feature']}" for e in errors],
                        feedback=" ".join(fb)), {"dimension_unit_errors": errors}

    stage = d.stage
    results, details = C.run_criteria(ctx, stage, {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5})
    C.write_evidence(ctx, "intake.json", stage, results, details)
    print(f"{SCRIPT}: " + ", ".join(f"{r['id']} {r['status']}" for r in results))


if __name__ == "__main__":
    C.main_guard(main)
