"""Step 1 of the evidence pipeline: D0 and the hashed working copy.

Decides the stage, clears round-<n>/eval/, copies and hashes the delivered
model, hashes the contract and the protected folders, validates contract.yaml
and scene.json against their schemas and stores the scene snapshot X4 needs.
Writes evidence/inputs.json. Decides nothing.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCRIPT = "evaluator/checks/prepare_inputs.py"


def survey_insunits(path: Path):
    """$INSUNITS of a DXF, read from its header section only."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            prev = None
            want = False
            for n, line in enumerate(f):
                s = line.strip()
                if want and prev == "70":
                    return int(s)
                if s == "$INSUNITS":
                    want = True
                if s == "ENDSEC" or n > 20000:
                    return None
                prev = s
    except (OSError, ValueError):
        return None
    return None


def schema_errors(obj, schema_name: str) -> list:
    import jsonschema
    schema = C.read_json(C.SCHEMAS / schema_name)
    v = jsonschema.Draft202012Validator(schema)
    out = []
    for e in sorted(v.iter_errors(obj), key=lambda e: list(map(str, e.absolute_path))):
        out.append({"path": "/".join(str(p) for p in e.absolute_path), "message": e.message[:300]})
    return out


def protected_files() -> list:
    out = []
    for folder in C.PROTECTED:
        base = C.REPO / folder
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and not (set(p.relative_to(C.REPO).parts) & C.NOT_HASHED):
                out.append({"path": p.relative_to(C.REPO).as_posix(), "sha256": C.sha256_file(p)})
    return out


def rounds_with_inputs(job: Path) -> list:
    out = []
    for d in job.glob("round-*"):
        m = re.fullmatch(r"round-(\d+)", d.name)
        if m and (d / "eval" / "evidence" / "inputs.json").is_file():
            out.append(int(m.group(1)))
    return sorted(out)


def main(argv=None) -> None:
    ctx = C.Ctx(SCRIPT, argv)
    if not ctx.round_dir.is_dir():
        raise SystemExit(f"{ctx.round_dir} does not exist")
    # a repeat evaluation of the same round replaces everything in round-<n>/eval/
    if ctx.eval.exists():
        shutil.rmtree(ctx.eval)
    ctx.evidence.mkdir(parents=True)

    stage, stage_from = C.stage_of(ctx.contract, ctx.build)
    model_name = "model.dxf" if stage == 1 else "model.skp"
    model = ctx.build / model_name
    copy = ctx.eval / model_name
    sha_build = sha_copy = None
    if model.is_file():
        shutil.copyfile(model, copy)
        sha_build, sha_copy = C.sha256_file(model), C.sha256_file(copy)

    survey = layer_map = None
    if ctx.contract is not None:
        if isinstance(ctx.c("survey.file"), str):
            survey = ctx.resolve(ctx.c("survey.file"))
        if isinstance(ctx.c("classification.layer_map"), str):
            layer_map = ctx.resolve(ctx.c("classification.layer_map"))
    scene_path = ctx.build / "scene.json"
    log_path = ctx.build / "build-log.json"
    present = {
        "scene": scene_path.is_file(), "build_log": log_path.is_file(), "model": model.is_file(),
        "layer_map": bool(layer_map and layer_map.is_file()), "survey": bool(survey and survey.is_file()),
        "holdout": (ctx.job / "holdout.json").is_file(),
    }

    errors = {"contract": [], "scene": []}
    sections, contract_sha = {}, None
    if ctx.contract is None:
        errors["contract"] = [{"path": "", "message": ctx.contract_error}]
    else:
        errors["contract"] = schema_errors(ctx.contract, "job-contract.schema.json")
        contract_sha = C.sha256_file(ctx.job / "contract.yaml")
        for key, value in ctx.contract.items():
            sections[str(key)] = C.sha256_text(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str))

    scene, scene_err = C.try_json(scene_path)
    snapshot = None
    if scene is None:
        errors["scene"] = [{"path": "", "message": scene_err}]
    else:
        errors["scene"] = schema_errors(scene, "scene.schema.json")
        if isinstance(scene, dict):
            terrain = scene.get("terrain") if isinstance(scene.get("terrain"), dict) else {}
            feats = []
            for f in scene.get("features", []) if isinstance(scene.get("features"), list) else []:
                if isinstance(f, dict):
                    feats.append({"id": f.get("id"), "class": f.get("class"),
                                  "source": {"handles": (f.get("source") or {}).get("handles")},
                                  "dimensions": f.get("dimensions"),
                                  "geometry": {"points": (f.get("geometry") or {}).get("points")}})
            snapshot = {"pipeline_parameters_sha256": scene.get("pipeline_parameters_sha256"),
                        "terrain": {"decimated": terrain.get("decimated")}, "features": feats}

    prot = protected_files()
    digest = C.sha256_text("".join(f"{p['path']}\0{p['sha256']}\n" for p in prot))
    insunits = survey_insunits(survey) if present["survey"] and survey.suffix.lower() == ".dxf" else None

    earlier = [k for k in rounds_with_inputs(ctx.job) if k != ctx.round]
    baseline = min(earlier + [ctx.round])

    out = {
        "script": SCRIPT, "command": ctx.command, "spec_version": C.spec()["version"],
        "job_id": ctx.c("job_id"), "stage": stage, "stage_decided_by": stage_from,
        "round": ctx.round, "build_kind": ctx.kind, "baseline_round": baseline,
        "files_present": present,
        "model_file": model_name, "model_sha256_build": sha_build, "model_sha256_copy": sha_copy,
        "model_sha256_build_after": None, "model_sha256_copy_after": None,
        "survey_file": survey.as_posix() if survey else None,
        "survey_sha256": C.sha256_file(survey) if present["survey"] else None,
        "layer_map_file": layer_map.as_posix() if layer_map else None,
        "contract_sha256": contract_sha, "contract_sections_sha256": sections,
        # beyond the list in D0: X1's feedback must give both values of a changed tolerance,
        # and read_model.py needs the drawing unit without reading the survey
        "contract_tolerances": ctx.c("tolerances"),
        "units": C.units_of(ctx.contract, insunits),
        "protected_digest": digest, "protected_files": prot,
        "schema_errors": errors, "scene_snapshot": snapshot,
    }
    C.write_json(ctx.evidence / "inputs.json", out)
    print(f"{SCRIPT}: stage {stage}, baseline round {baseline}, wrote {ctx.evidence / 'inputs.json'}")


if __name__ == "__main__":
    C.main_guard(main)
