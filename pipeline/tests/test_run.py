from pathlib import PureWindowsPath

import yaml

from make_survey import make_survey
from survey2scene.cli import _survey_path, main
from survey2scene.contract import load_contract


def test_run_from_drawing_to_delivery(tmp_path, capsys):
    job = tmp_path / "North Site"
    make_survey(job / "input" / "Site Plan.DXF")
    args = ["run", "--job", str(job)]
    assert main(args) == 2
    contract = load_contract(job)
    assert contract["job_id"] == "north-site"
    assert contract["survey"]["file"] == "input/Site Plan.DXF"
    output = capsys.readouterr().out
    for field in ("drawing_units", "written_units", "contour_interval_m", "contours_use"):
        assert field in output
    proposal = job / "layer-map.proposed.yaml"
    assert not proposal.exists()
    assert main(args) == 2
    assert proposal.exists()
    output = capsys.readouterr().out
    assert "MISC-STUFF" in output and "confirm-map" in output
    assert not (job / "round-1").exists()
    assert main(["confirm-map", "--job", str(job), "--assign", "MISC-STUFF=ignore", "--no-profile"]) == 0
    assert main(args) == 0
    assert (job / "round-1/build/model.dxf").is_file()
    assert (job / "round-1/build/model.dae").is_file()


def test_run_select_survey(tmp_path):
    args = ["run", "--job", str(tmp_path)]
    assert main(args) == 2
    for name in ("one.dxf", "two plans.dxf"):
        make_survey(tmp_path / name)
    assert main(args) == 2
    assert not (tmp_path / "contract.yaml").exists()
    assert main(args + ["--survey", "missing.dxf"]) == 1
    assert main(args + ["--survey", "two plans.dxf"]) == 2
    assert load_contract(tmp_path)["survey"]["file"] == "two plans.dxf"


def test_windows_drives():
    job = PureWindowsPath("D:/Survey Jobs/North Site")
    assert _survey_path(job, job / "site plan.dxf") == "site plan.dxf"
    assert _survey_path(job, PureWindowsPath("E:/Plans/site plan.dxf")) == "E:/Plans/site plan.dxf"


def test_external_survey(tmp_path):
    drawing = tmp_path / "other site.dxf"
    make_survey(drawing)
    job = tmp_path / "new-job"
    assert main(["run", "--job", str(job), "--survey", str(drawing)]) == 2
    assert load_contract(job)["survey"]["file"] == drawing.as_posix()


def test_run_unconfirmed(make_job, capsys):
    job = make_job(confirm=False, stage1=True)
    mapping = job.path / "layer-map.yaml"
    mapping.write_text(yaml.safe_dump({"confirmed": False}))
    assert main(["run", "--job", str(job.path)]) == 2
    assert "CHOOSE A ROLE" in capsys.readouterr().out
    assert not yaml.safe_load(mapping.read_text())["confirmed"]
    assert not (job.path / "round-1").exists()


def test_run_next_round(make_job, capsys):
    job = make_job()
    for name in ("round-2", "round-10", "round-old"):
        (job.path / name).mkdir()
    assert main(["run", "--job", str(job.path)]) == 0
    log = job.log(11)
    assert log["build_kind"] == "delivery"
    output = capsys.readouterr().out
    drawing = job.scene_path(11).with_name("model.dxf")
    assert drawing.is_file() and str(drawing) in output
    assert f"not built: {log['unclassified_share']:.1%}" in output
    assert f"assumed dimensions: {len(log['assumed_dimensions'])}" in output
    assert f"problems: {len(log['problems'])}" in output


def test_run_stopped_build(make_job):
    job = make_job(assign=(), extra_unknown=30)
    assert main(["run", "--job", str(job.path)]) == 2
    assert job.log()["status"] == "stopped"
    assert not job.scene_path().with_name("model.dxf").exists()
