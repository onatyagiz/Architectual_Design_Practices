"""The gate: computes the verdict from the result records and writes verdict.json.

    <python> evaluator/gate.py --job <job> --round <n> --kind <validation|delivery>
    <python> evaluator/gate.py --job <job> --round <n> --kind <validation|delivery> --validate

Reads every evidence file in round-<n>/eval/evidence/, hashes the model files
again, applies "Gate logic" of specs/evaluator-spec.md and validates the
verdict against contracts/schemas/verdict.schema.json. With --validate it
writes nothing: it rejects an existing verdict.json that fails the schema or
differs from the result records in anything but a feedback string.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "checks"))
import common as C  # noqa: E402

SCRIPT = "evaluator/gate.py"
SOFT_CAUSES = ("evaluator-environment", "undecidable")
FIXED_FEEDBACK = ("P3", "T7")     # their not_applicable sentences are fixed by the specification


def load_records(ctx: C.Ctx) -> dict:
    """Result records of every evidence file, by criterion ID, each with the file and command that wrote it."""
    out = {}
    if not ctx.evidence.is_dir():
        return out
    for path in sorted(ctx.evidence.glob("*.json")):
        data, _ = C.try_json(path)
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            continue
        for rec in data["results"]:
            if isinstance(rec, dict) and "id" in rec:
                out[rec["id"]] = {"record": rec, "file": f"evidence/{path.name}", "command": data.get("command"),
                                  "details": (data.get("details") or {}).get(rec["id"]) or {}}
    return out


def rehash(ctx: C.Ctx, inputs: dict, records: dict, write: bool) -> None:
    """Order of checks, step 5: hash the delivered model and the copy again (X2, comparison 2)."""
    name = inputs.get("model_file")
    if not name:
        return
    build, copy = ctx.build / name, ctx.eval / name
    a2 = C.sha256_file(build) if build.is_file() else None
    b2 = C.sha256_file(copy) if copy.is_file() else None
    a, b = inputs.get("model_sha256_build"), inputs.get("model_sha256_copy")
    if not write:
        return
    inputs["model_sha256_build_after"], inputs["model_sha256_copy_after"] = a2, b2
    C.write_json(ctx.evidence / "inputs.json", inputs)
    x2 = records.get("X2")
    if (a2 != a or b2 != b) and x2 and x2["record"]["status"] in ("pass", "fail"):
        process, _ = C.try_json(ctx.evidence / "process.json")
        if not isinstance(process, dict):
            return
        rec = next(r for r in process["results"] if r["id"] == "X2")
        comps = (process.get("details") or {}).get("X2", {}).get("comparisons") or []
        second = next((c for c in comps if c.get("comparison") == 2), None)
        already = second is not None and not second.get("ok")
        if second is not None:
            second.update({"ok": False, "build_after_last_check": a2, "copy_after_last_check": b2})
        if not already:
            rec["measured"]["mismatches"] = rec["measured"].get("mismatches", 0) + 1
        rec["status"] = "fail"
        rec["feedback"] = (rec.get("feedback", "") + f" The model files changed during the evaluation: build {a} "
                           f"then {a2}; copy {b} then {b2}. The verdict does not describe the submitted "
                           "model.").strip()
        C.write_json(ctx.evidence / "process.json", process)
        records["X2"]["record"] = rec


def build_verdict(ctx: C.Ctx, inputs: dict, records: dict) -> dict:
    spec = C.spec()
    stage = inputs.get("stage") if inputs.get("stage") in (1, 2) else C.stage_of(ctx.contract, ctx.build)[0]
    majors_block = ctx.c("process.majors_block") is True
    rows, open_blockers, unknown = [], [], []
    causes = {}
    for cid, crit in spec["criteria"].items():
        if stage not in crit["stages"]:
            continue                                            # rule 1
        evidence_file = crit["evidence"][0] if crit["evidence"] else None
        got = records.get(cid)
        if got is None:
            script = crit["scripts"][0] if crit["scripts"] else "its script"
            rec = C.unknown(cid, "evaluator-environment",
                            f"No result record exists for {cid}: {script} wrote none in {evidence_file}.")
            ev = [{"file": evidence_file}] if evidence_file else []
        else:
            rec = got["record"]
            ev = [{"file": got["file"]}]
            if got.get("command"):
                ev[0]["command"] = got["command"]
        row = {"id": cid, "requirement_ids": crit["requirements"], "status": rec["status"],
               "severity": crit["severity"], "measured": rec.get("measured") or {},
               "threshold": rec.get("threshold") or {}, "evidence": ev}
        if rec.get("affected"):
            row["affected"] = list(rec["affected"])
        if rec.get("feedback"):
            row["feedback"] = rec["feedback"]
        if rec["status"] == "fail" and "feedback" not in row:
            row["feedback"] = "The criterion failed; the measured values are in the evidence file."
        if rec["status"] == "unknown":
            row["unknown_cause"] = rec.get("unknown_cause") or "evaluator-environment"
            row["reason_unknown"] = rec.get("reason_unknown") or "The result record gives no reason."
            unknown.append(cid)
            causes[cid] = row["unknown_cause"]
        if cid == "P3" and isinstance(rec.get("indicative"), bool):
            row["indicative"] = rec["indicative"]
        rows.append(row)
        blocking = crit["severity"] == "blocker" or (crit["severity"] == "major" and majors_block)   # rule 2
        if blocking and rec["status"] in ("fail", "unknown"):                                         # rule 3
            open_blockers.append(cid)

    status = {r["id"]: r["status"] for r in rows}
    verdict, reason = "REVISE", None
    max_rounds = ctx.c("process.max_rounds")
    if not open_blockers:                                                                             # rule 4
        verdict = "PASS"
    elif all(status[c] == "unknown" and causes.get(c) in SOFT_CAUSES for c in open_blockers):         # rule 5
        verdict = "ESCALATE"
        env = [c for c in open_blockers if causes[c] == "evaluator-environment"]
        und = [c for c in open_blockers if causes[c] == "undecidable"]
        parts = ["Every open blocker is unknown for a reason no rebuild can change: "
                 + ", ".join(f"{c} ({causes[c]})" for c in open_blockers) + "."]
        if env:
            parts.append("The evaluator's environment must be fixed and the same round evaluated again ("
                         + ", ".join(env) + ").")
        if und:
            parts.append("A person must decide (" + ", ".join(und) + ").")
        reason = " ".join(parts)
    elif isinstance(max_rounds, int) and not isinstance(max_rounds, bool) and ctx.round >= max_rounds:  # rule 6
        verdict = "ESCALATE"
        reason = (f"Round {ctx.round} has reached the round cap process.max_rounds = {max_rounds} with open "
                  "blockers: " + ", ".join(f"{c} ({status[c]})" for c in open_blockers) + ".")

    per_class = {}
    c1 = records.get("C1")
    scene, _ = C.try_json(ctx.build / "scene.json")
    n_feat = {}
    if isinstance(scene, dict):
        for f in scene.get("features") or []:
            if isinstance(f, dict):
                n_feat[f.get("class")] = n_feat.get(f.get("class"), 0) + 1
    from_c1 = (c1["details"].get("per_class") if c1 else None) or {}
    for cls in C.FEATURE_CLASSES:
        if cls in from_c1 or cls in n_feat:
            per_class[cls] = {"expected": int(from_c1.get(cls, {}).get("expected", 0)),
                              "found": int(from_c1.get(cls, {}).get("found", 0)),
                              "features": int(n_feat.get(cls, 0))}
    t2 = records.get("T2")
    assumed = list((t2["details"].get("assumed_dimensions") if t2 else None) or [])

    out = {"spec_version": spec["version"], "contract_id": str(ctx.c("job_id")),
           "model_sha256": inputs.get("model_sha256_build") or "0" * 64,
           "build_kind": ctx.kind, "round": ctx.round, "verdict": verdict, "criteria": rows,
           "per_class": per_class, "open_blockers": open_blockers, "unknown": unknown,
           "assumed_dimensions": assumed}
    if reason:
        out["escalation_reason"] = reason
    return out


def schema_errors(verdict) -> list:
    import jsonschema
    schema = C.read_json(C.SCHEMAS / "verdict.schema.json")
    v = jsonschema.Draft202012Validator(schema)
    return [f"{'/'.join(str(p) for p in e.absolute_path)}: {e.message[:200]}" for e in v.iter_errors(verdict)]


def normalised(obj):
    """The object as JSON gives it back, so that a file and a fresh computation compare equal."""
    import json
    return json.loads(json.dumps(obj, default=C._default, allow_nan=False))


def differences(found: dict, expected: dict) -> list:
    """Fields of a verdict file that differ from the result records, feedback strings left out."""
    out = []
    for key in sorted(set(found) | set(expected)):
        if key == "criteria":
            continue
        if found.get(key) != expected.get(key):
            out.append(key)
    rows_f = {r.get("id"): r for r in found.get("criteria") or [] if isinstance(r, dict)}
    rows_e = {r["id"]: r for r in expected["criteria"]}
    if [r.get("id") for r in found.get("criteria") or [] if isinstance(r, dict)] != list(rows_e):
        out.append("criteria: the rows or their order")
    for cid, exp in rows_e.items():
        got = rows_f.get(cid)
        if got is None:
            continue
        for key in sorted(set(got) | set(exp)):
            if key == "feedback":
                fixed = cid in FIXED_FEEDBACK and exp["status"] == "not_applicable"
                if fixed and got.get(key) != exp.get(key):
                    out.append(f"criteria/{cid}/feedback (a sentence the specification fixes)")
                elif exp["status"] == "fail" and not got.get(key):
                    out.append(f"criteria/{cid}/feedback (missing on a failed criterion)")
                continue
            if got.get(key) != exp.get(key):
                out.append(f"criteria/{cid}/{key}")
    return out


def main(argv=None) -> int:
    ctx = C.Ctx(SCRIPT, argv)
    path = ctx.eval / "verdict.json"
    inputs, _ = C.try_json(ctx.evidence / "inputs.json")
    inputs = inputs if isinstance(inputs, dict) else {}
    records = load_records(ctx)

    if ctx.args.validate:
        found, err = C.try_json(path)
        if found is None:
            print(f"{SCRIPT}: REJECTED: {err}")
            return 1
        problems = schema_errors(found)
        if isinstance(found, dict):
            problems += [f"differs from the result records: {d}"
                         for d in differences(found, normalised(build_verdict(ctx, inputs, records)))]
        for p in problems:
            print(f"{SCRIPT}: {p}")
        print(f"{SCRIPT}: {'REJECTED' if problems else 'VALID'}: {path}")
        return 1 if problems else 0

    if not ctx.evidence.is_dir():
        print(f"{SCRIPT}: {ctx.evidence} does not exist; run the checks first")
        return 1
    if inputs:
        rehash(ctx, inputs, records, write=True)
    verdict = build_verdict(ctx, inputs, records)
    C.write_json(path, verdict, compact=False)
    problems = schema_errors(normalised(verdict))
    for p in problems:
        print(f"{SCRIPT}: schema: {p}")
    print(f"{SCRIPT}: verdict {verdict['verdict']}; open blockers: {', '.join(verdict['open_blockers']) or 'none'}; "
          f"unknown: {', '.join(verdict['unknown']) or 'none'}")
    print(f"{SCRIPT}: wrote {path}")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
