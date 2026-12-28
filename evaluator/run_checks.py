"""Runs the evaluator's evidence pipeline on one round of one job, in the specification's order.

    <python> evaluator/run_checks.py --job <job> --round <n> --kind <validation|delivery>

Every step runs even when an earlier one fails, so that one round returns all
findings ("Order of checks" in specs/evaluator-spec.md). Prints the verdict
and the path of the verdict file. Stage 1 only: nothing here starts SketchUp.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# "Order of checks", steps 1 to 5, for a stage 1 job
STEPS = [
    "evaluator/checks/prepare_inputs.py",
    "evaluator/checks/survey_index.py",
    "evaluator/checks/read_model.py",
    "evaluator/checks/check_process.py",
    "evaluator/checks/check_intake.py",
    "evaluator/checks/check_completeness.py",
    "evaluator/checks/check_drawing.py",
    "evaluator/checks/check_review.py",
    "evaluator/checks/check_terrain.py",
    "evaluator/checks/check_features.py",
    "evaluator/checks/check_dae.py",
    "evaluator/gate.py",
]

_modules = {}


def _call(script: str, argv: list) -> int:
    """Run one script's main() in this process. Returns its exit code."""
    path = REPO / script
    if script not in _modules:
        sys.path.insert(0, str(path.parent))
        spec = importlib.util.spec_from_file_location("evaluator_step_" + path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _modules[script] = module
    try:
        code = _modules[script].main(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    except Exception as exc:
        print(f"{script}: {type(exc).__name__}: {exc}")
        return 1
    return code or 0


def run_chain(job, round_no: int, kind: str, in_process: bool = False, quiet: bool = False) -> dict:
    """Run every step. Returns {'steps': {script: exit code}, 'verdict_path': Path, 'verdict': dict or None}."""
    argv = ["--job", str(job), "--round", str(round_no), "--kind", kind]
    codes = {}
    for script in STEPS:
        if in_process:
            codes[script] = _call(script, argv)
        else:
            done = subprocess.run([sys.executable, str(REPO / script)] + argv, cwd=REPO, capture_output=True,
                                  text=True)
            codes[script] = done.returncode
            if not quiet:
                text = (done.stdout.strip() + ("\n" + done.stderr.strip() if done.returncode else "")).strip()
                if text:
                    print(text)
    path = Path(job) / f"round-{round_no}" / "eval" / "verdict.json"
    verdict = None
    if path.is_file():
        with open(path, "r", encoding="utf-8") as f:
            verdict = json.load(f)
    return {"steps": codes, "verdict_path": path, "verdict": verdict}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="evaluator/run_checks.py")
    ap.add_argument("--job", required=True)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--kind", choices=["validation", "delivery"], required=True)
    a = ap.parse_args(argv)
    out = run_chain(a.job, a.round, a.kind)
    failed = [s for s, code in out["steps"].items() if code]
    if failed:
        print("steps that did not write their file: " + ", ".join(failed))
    v = out["verdict"]
    if v is None:
        print(f"no verdict was written at {out['verdict_path']}")
        return 1
    print()
    for row in v["criteria"]:
        print(f"  {row['id']:<4} {row['status']:<15} {row['severity']}")
    print()
    print(f"verdict: {v['verdict']}")
    if v.get("escalation_reason"):
        print(f"escalation reason: {v['escalation_reason']}")
    print(f"open blockers: {', '.join(v['open_blockers']) or 'none'}")
    print(f"unknown: {', '.join(v['unknown']) or 'none'}")
    print(f"verdict file: {out['verdict_path']}")
    return 0 if out["steps"].get("evaluator/gate.py") == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
