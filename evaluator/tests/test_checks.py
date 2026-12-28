"""Tests of the evaluator's stage 1 check scripts, the gate and the runner.

The tests use the pipeline to build something to grade; the check scripts
themselves never import it. Each seeded defect is put into a copy of a built
round and must be caught by the criterion the specification gives it to.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import ezdxf
import jsonschema
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "pipeline" / "tests"))
sys.path.insert(0, str(ROOT / "evaluator"))
sys.path.insert(0, str(ROOT / "evaluator" / "checks"))

from make_survey import make_survey  # noqa: E402
from survey2scene.cli import main as pipeline  # noqa: E402

import common  # noqa: E402
import gate  # noqa: E402
import run_checks  # noqa: E402

ROLES = ("MISC-STUFF=ignore", "LEVELS-PATH=spot_level", "LEVELS-COPING=top_level", "DRAIN-RUN=draped")
TREES = "tree,height_m,crown_n_m,crown_e_m,crown_s_m,crown_w_m,stem_diameter_mm\nT2,9.0,2.0,2.5,3.0,2.5,450\n"
# no validation build (the selector of withheld levels does not exist), contours kept as a check
CONTRACT = {"validation.holdout_fraction": 0.0, "survey.contours_use": "check"}
SCHEMA = json.loads((ROOT / "contracts" / "schemas" / "verdict.schema.json").read_text(encoding="utf-8"))


def quietly(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def build_job(folder: Path, name: str, assign=("MISC-STUFF=ignore",), **survey):
    """A synthetic survey, its contract and confirmed layer map, and round 1 built as a delivery."""
    job = folder / name
    info = make_survey(job / "input" / "survey.dxf", **survey)
    data = yaml.safe_load((ROOT / "contracts" / "job-contract.template.yaml").read_text(encoding="utf-8"))
    data["job_id"] = name
    (job / "input" / "trees.csv").write_text(TREES)
    data["survey"]["tree_schedule"] = "input/trees.csv"
    for dotted, value in CONTRACT.items():
        node = data
        *parents, leaf = dotted.split(".")
        for p in parents:
            node = node[p]
        node[leaf] = value
    (job / "contract.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    assert quietly(pipeline, ["propose-map", "--job", str(job)]) == 0
    args = ["confirm-map", "--job", str(job), "--no-profile"]
    for a in assign:
        args += ["--assign", a]
    assert quietly(pipeline, args) == 0
    assert quietly(pipeline, ["build", "--job", str(job), "--round", "1", "--kind", "delivery"]) == 0
    assert quietly(pipeline, ["export-dxf", "--job", str(job), "--round", "1"]) == 0
    assert quietly(pipeline, ["export-dae", "--job", str(job), "--round", "1"]) == 0
    return job, info


def evaluate(job: Path) -> dict:
    out = quietly(run_checks.run_chain, job, 1, "delivery", in_process=True)
    assert all(code == 0 for code in out["steps"].values()), out["steps"]
    assert out["verdict"] is not None
    jsonschema.Draft202012Validator(SCHEMA).validate(out["verdict"])
    return out["verdict"]


def rows(verdict: dict) -> dict:
    return {r["id"]: r for r in verdict["criteria"]}


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    """A stage 1 job with every kind of feature, built by the pipeline and not touched afterwards."""
    job, info = build_job(tmp_path_factory.mktemp("clean"), "clean", assign=ROLES, stage1=True, levels="text")
    return job, info, evaluate(job)


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """The round the defects are seeded into: a gap in the levels, a level a label names as a cable, and a
    fence line tens of kilometres from the site."""
    job, info = build_job(tmp_path_factory.mktemp("base"), "base", gap=(40, 16, 64, 40), cable=True,
                          stray=(50000.0, 60000.0))
    return job, info, evaluate(job)


@pytest.fixture
def seeded(base, tmp_path):
    """A copy of the base job without its evaluation, to put one defect into."""
    job, info, verdict = base
    copy = tmp_path / "base"
    shutil.copytree(job, copy, ignore=shutil.ignore_patterns("eval"))
    return copy, info, rows(verdict)


def edit_drawing(job: Path, change) -> None:
    path = job / "round-1" / "build" / "model.dxf"
    doc = ezdxf.readfile(path)
    change(doc.modelspace())
    doc.saveas(path)


# ---- the chain on a clean job ------------------------------------------------------------------

def test_the_chain_runs_on_a_clean_job_and_its_verdict_is_valid(clean):
    job, _, verdict = clean
    stage1 = [cid for cid, c in common.spec()["criteria"].items() if 1 in c["stages"]]
    assert [r["id"] for r in verdict["criteria"]] == stage1          # one row for each, in the specification's order
    assert {"T8", "L9", "G6"} <= set(stage1) and len(stage1) == 35
    assert verdict["spec_version"] == common.spec()["version"] and verdict["contract_id"] == "clean"
    assert verdict["build_kind"] == "delivery" and verdict["round"] == 1
    assert verdict["model_sha256"] == common.sha256_file(job / "round-1" / "build" / "model.dxf")
    # every measurement could be made: no script failed, lacked an input or met a case it cannot decide
    assert verdict["unknown"] == []
    by = rows(verdict)
    assert by["P3"]["status"] == "not_applicable" and by["P3"]["measured"]["withheld_levels"] == 0
    assert by["P3"]["measured"]["independent_accuracy_test"] == "contour-check"
    assert set(verdict["per_class"]) >= {"wall", "retaining_wall", "building", "tree", "draped"}
    assert all(c["expected"] == c["found"] for c in verdict["per_class"].values())
    assert verdict["assumed_dimensions"] and all(re.fullmatch(r".+:\w+=[\d.]+", a) for a in verdict["assumed_dimensions"])
    # the open blockers are the blocking criteria that did not pass, and the gate's own check accepts the file
    blocking = [r["id"] for r in verdict["criteria"] if r["severity"] == "blocker" and r["status"] in ("fail", "unknown")]
    assert verdict["open_blockers"] == blocking
    assert quietly(gate.main, ["--job", str(job), "--round", "1", "--kind", "delivery", "--validate"]) == 0
    # everything was written inside the round's eval folder
    assert sorted(p.name for p in (job / "round-1" / "eval").iterdir()) == ["evidence", "model.dxf", "verdict.json"]


@pytest.mark.xfail(strict=True, reason=(
    "The pipeline's own clean build does not pass every criterion as the specification is written: "
    "P1 (a tree's canopy circle is not drawn; vertices draped onto a chord of a curve lie further than "
    "tolerances.horizontal_m from the curve), P9 (the terrain built from spot levels alone stays within half the "
    "contour interval on less than the contract's share), P13 (the same chord vertices), T2 (a crown diameter "
    "computed from four schedule cells cites one of them) and T7 (wall tops are not built to coping levels)."))
def test_a_clean_job_passes_every_criterion(clean):
    _, _, verdict = clean
    assert {r["id"]: r["status"] for r in verdict["criteria"] if r["status"] in ("fail", "unknown")} == {}


def test_the_runner_prints_the_verdict_and_the_path_of_its_file(clean, tmp_path):
    job, _, verdict = clean
    copy = tmp_path / "clean"
    shutil.copytree(job, copy, ignore=shutil.ignore_patterns("eval"))
    done = subprocess.run([sys.executable, str(ROOT / "evaluator" / "run_checks.py"), "--job", str(copy),
                           "--round", "1", "--kind", "delivery"], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    path = copy / "round-1" / "eval" / "verdict.json"
    assert f"verdict: {verdict['verdict']}" in done.stdout and f"verdict file: {path}" in done.stdout
    again = json.loads(path.read_text(encoding="utf-8"))
    assert {r["id"]: r["status"] for r in again["criteria"]} == {r["id"]: r["status"] for r in verdict["criteria"]}


def test_the_gate_rejects_a_verdict_changed_by_hand_but_allows_new_feedback(clean, tmp_path):
    job, _, _ = clean
    copy = tmp_path / "clean"
    shutil.copytree(job, copy)
    argv = ["--job", str(copy), "--round", "1", "--kind", "delivery", "--validate"]
    path = copy / "round-1" / "eval" / "verdict.json"
    verdict = json.loads(path.read_text(encoding="utf-8"))
    failed = next(r for r in verdict["criteria"] if r["status"] == "fail")
    failed["feedback"] = "The same finding in other words."
    path.write_text(json.dumps(verdict), encoding="utf-8")
    assert quietly(gate.main, argv) == 0
    failed["status"] = "pass"
    path.write_text(json.dumps(verdict), encoding="utf-8")
    assert quietly(gate.main, argv) == 1


def test_the_check_scripts_do_not_use_the_pipeline():
    sources = list((ROOT / "evaluator" / "checks").glob("*.py")) + [ROOT / "evaluator" / "gate.py",
                                                                    ROOT / "evaluator" / "run_checks.py"]
    assert len(sources) >= 13
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|from)\s+survey2scene", text, re.M), path.name
        assert not re.search(r"""["']pipeline["']""", text), path.name


# ---- seeded defects ----------------------------------------------------------------------------

def test_a_terrain_vertex_lifted_one_metre_fails_the_fit_to_the_levels(seeded):
    job, info, before = seeded
    assert before["P2"]["status"] == "pass"
    scene = json.loads((job / "round-1" / "build" / "scene.json").read_text(encoding="utf-8"))
    used = set(scene["terrain"]["inputs"]["spot_levels"])
    handle, (x, y, _) = next((h, p) for h, p in info["spots"].items() if h in used)

    def lift(msp):
        moved = 0
        for e in msp.query("3DFACE"):
            if not e.dxf.layer.startswith("3D-TERRAIN"):
                continue
            for name in ("vtx0", "vtx1", "vtx2", "vtx3"):
                v = e.dxf.get(name)
                if abs(v[0] - x) < 1e-4 and abs(v[1] - y) < 1e-4:
                    e.dxf.set(name, (v[0], v[1], v[2] + 1.0))
                    moved += 1
        assert moved >= 3

    edit_drawing(job, lift)
    after = rows(evaluate(job))
    assert after["P2"]["status"] == "fail" and after["P2"]["measured"]["violations"] == 1
    assert after["P2"]["affected"] == [f"handle:{handle}"]
    assert after["P2"]["measured"]["fit"]["max_abs_residual"] == pytest.approx(1.0, abs=1e-6)
    assert after["L7"]["status"] == "fail"                         # the drawing no longer is the scene


def test_a_wall_on_another_class_s_layer_fails_the_layer_check(seeded):
    job, _, before = seeded
    assert before["T6"]["status"] == "pass"

    def relayer(msp):
        walls = [e for e in msp if e.dxf.layer == "3D-WALL-ASSUMED-HEIGHT"]
        assert walls
        for e in walls:
            e.dxf.layer = "3D-HEDGE-ASSUMED-HEIGHT"

    edit_drawing(job, relayer)
    after = rows(evaluate(job))
    assert after["T6"]["status"] == "fail" and after["T6"]["measured"]["wrong_layer"] > 0
    assert after["T6"]["affected"] and "wrong_layer" in after["T6"]["feedback"]


def test_a_drawing_shifted_in_plan_fails_the_comparison_with_the_scene(seeded):
    job, _, before = seeded
    assert before["L7"]["status"] == "pass"

    def shift(msp):
        for e in msp:
            e.translate(0.3, 0.4, 0.0)

    edit_drawing(job, shift)
    after = rows(evaluate(job))
    assert after["L7"]["status"] == "fail"
    assert after["L7"]["measured"]["overlay_residual"] == pytest.approx(0.5, abs=1e-6)


def test_interpolated_ground_merged_into_the_terrain_layer_fails_the_marking_check(seeded):
    job, _, before = seeded
    assert before["L8"]["status"] == "pass" and before["L8"]["measured"]["interpolated_triangles"] > 0

    def merge(msp):
        for e in msp:
            if e.dxf.layer == "3D-TERRAIN-INTERPOLATED":
                e.dxf.layer = "3D-TERRAIN"

    edit_drawing(job, merge)
    after = rows(evaluate(job))
    assert after["L8"]["status"] == "fail" and after["L8"]["measured"]["interpolated_triangles"] == 0
    # none of these triangles has a side longer than terrain.max_level_gap_m, so the difference from the scene
    # decides; the evaluator's own model of the gaps sees them too, and reports them without deciding
    marked = before["L8"]["measured"]["interpolated_triangles"]
    assert after["L8"]["measured"]["scene_differs"] == marked and after["L8"]["measured"]["log_differs"] == 2
    assert after["L8"]["measured"]["unmarked_in_gap"] == marked


def test_a_level_left_out_with_no_label_naming_it_fails_the_review_check(seeded):
    job, info, before = seeded
    assert before["T8"]["status"] == "pass"
    assert before["T8"]["measured"]["X"] == 1 and before["T8"]["measured"]["confirmed_not_ground"] == 1
    path = job / "round-1" / "build" / "build-log.json"
    log = json.loads(path.read_text(encoding="utf-8"))
    # the builder now says its review also left out a level that no label names
    entry = dict(log["survey_review"]["decided"][0], handles=[info["unexplained"]])
    log["survey_review"]["decided"].append(entry)
    path.write_text(json.dumps(log), encoding="utf-8")
    after = rows(evaluate(job))
    assert after["T8"]["status"] == "fail"
    assert after["T8"]["measured"]["not_named"] == 1 and after["T8"]["measured"]["asked_and_left_out"] == 1
    assert f"handle:{info['unexplained']}" in after["T8"]["affected"]
    assert after["T8"]["measured"]["confirmed_not_ground"] == 1     # P2 still measures the level that is not named
    assert after["P2"]["measured"]["confirmed_not_ground_left_out"] == 1


def test_a_file_for_sketchup_that_differs_from_the_drawing_fails_its_check(seeded):
    job, _, before = seeded
    assert before["L9"]["status"] == "pass"
    path = job / "round-1" / "build" / "model.dae"
    text = path.read_text(encoding="utf-8")
    found = re.search(r"(<float_array[^>]*>)([^<]+)(</float_array>)", text)
    numbers = found.group(2).split()
    numbers[2] = repr(float(numbers[2]) + 1.0)                      # one vertex of the first group, one metre up
    path.write_text(text[:found.start(2)] + " ".join(numbers) + text[found.end(2):], encoding="utf-8")
    after = rows(evaluate(job))
    assert after["L9"]["status"] == "fail"
    m = after["L9"]["measured"]
    assert m["faces_missing"] + m["dae_terrain_missing"] + m["dae_segments_missing"] + m["points_missing"] > 0
    assert after["L7"]["status"] == "pass"                           # the drawing itself is untouched


def edit_scene(job: Path, change) -> None:
    path = job / "round-1" / "build" / "scene.json"
    scene = json.loads(path.read_text(encoding="utf-8"))
    change(scene)
    path.write_text(json.dumps(scene), encoding="utf-8")


def test_an_entity_far_from_the_site_that_is_left_out_and_listed_passes(base):
    _, info, verdict = base
    by = rows(verdict)
    stray = info["features"]["stray"]
    assert [by[c]["status"] for c in ("G6", "C1", "C3", "L9", "G2")] == ["pass"] * 5
    g6 = by["G6"]["measured"]
    assert (g6["far"], g6["off_site"], g6["listed"]) == (1, 1, 1) and g6["farthest"]["handle"] == stray
    assert g6["farthest"]["d"] > g6["L"]
    assert by["C1"]["measured"]["off_site"] == {"fence": 1}          # not expected in the drawing
    assert by["C3"]["measured"]["off_site_entities"] == 1            # and in neither U nor N
    assert by["P2"]["measured"]["off_site"] == 0


def test_a_far_entity_that_the_scene_does_not_list_fails_the_off_site_check(seeded):
    job, info, before = seeded
    assert before["G6"]["status"] == "pass"
    stray = info["features"]["stray"]

    def unlist(scene):
        assert [o["handles"] for o in scene["off_site"]] == [[stray]]
        scene["off_site"] = []

    edit_scene(job, unlist)
    after = rows(evaluate(job))
    assert after["G6"]["status"] == "fail"
    m = after["G6"]["measured"]
    assert (m["not_listed"], m["wrongly_listed"], m["used_off_site"], m["model_beyond_limit"]) == (1, 0, 0, 0)
    assert after["G6"]["affected"] == [f"handle:{stray}"]
    assert after["C3"]["status"] == "fail" and after["C3"]["measured"]["unaccounted"] == 1
    assert after["C1"]["status"] == "pass"                           # far, so still not expected in the drawing


def test_an_entity_on_the_site_listed_as_off_site_fails_the_off_site_check(seeded):
    job, _, before = seeded
    assert before["G6"]["status"] == "pass"
    scene = json.loads((job / "round-1" / "build" / "scene.json").read_text(encoding="utf-8"))
    wall = next(f for f in scene["features"] if f["class"] == "wall")
    handle = wall["source"]["handles"][0]

    def list_it(scene):
        scene["off_site"].append({"layer": wall["source"]["layer"], "count": 1, "handles": [handle],
                                  "reason": "further than the limit from the site"})

    edit_scene(job, list_it)
    after = rows(evaluate(job))
    assert after["G6"]["status"] == "fail"
    assert after["G6"]["measured"]["wrongly_listed"] == 1 and after["G6"]["measured"]["not_listed"] == 0
    assert f"handle:{handle.upper()}" in after["G6"]["affected"]
    assert after["G6"]["measured"]["off_site"] == 1                  # a near entity is not off site for being listed


def test_the_off_site_check_is_unknown_when_the_local_origin_cannot_be_relied_on(seeded):
    job, _, before = seeded

    def shift(scene):
        scene["origin_offset"][0] += 0.5

    edit_scene(job, shift)
    after = rows(evaluate(job))
    assert after["G2"]["status"] == "fail"
    assert after["G6"]["status"] == "unknown" and after["G6"]["unknown_cause"] == "builder-input"
    assert after["C1"]["measured"]["off_site"] == {}                 # with G2 failed, no entity is off site
