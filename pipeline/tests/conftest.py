from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(Path(__file__).parent))

from make_survey import make_survey  # noqa: E402
from survey2scene.cli import main  # noqa: E402


class Job:
    def __init__(self, path: Path, info: dict):
        self.path, self.info = path, info

    def build(self, kind="delivery", round_no=1, *extra) -> int:
        return main(["build", "--job", str(self.path), "--round", str(round_no), "--kind", kind, *extra])

    def scene(self, round_no=1) -> dict:
        return json.loads((self.path / f"round-{round_no}" / "build" / "scene.json").read_text())

    def log(self, round_no=1) -> dict:
        return json.loads((self.path / f"round-{round_no}" / "build" / "build-log.json").read_text())

    def scene_path(self, round_no=1) -> Path:
        return self.path / f"round-{round_no}" / "build" / "scene.json"


@pytest.fixture
def make_job(tmp_path):
    def _make(name="job", contract=None, confirm=True, assign=("MISC-STUFF=ignore",), schedule=True, **survey):
        job = tmp_path / name
        info = make_survey(job / "input" / "survey.dxf", **survey)
        data = yaml.safe_load((ROOT / "contracts" / "job-contract.template.yaml").read_text())
        data["job_id"] = name
        if schedule:
            (job / "input" / "trees.csv").write_text("tree,height_m,crown_n_m,crown_e_m,crown_s_m,crown_w_m,stem_diameter_mm\n"
                                                     "T2,9.0,2.0,2.5,3.0,2.5,450\n")
            data["survey"]["tree_schedule"] = "input/trees.csv"
        for dotted, value in (contract or {}).items():
            node = data
            *parents, leaf = dotted.split(".")
            for p in parents:
                node = node[p]
            node[leaf] = value
        (job / "contract.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
        if confirm:
            assert main(["propose-map", "--job", str(job)]) == 0
            args = ["confirm-map", "--job", str(job), "--no-profile"]
            for a in assign:
                args += ["--assign", a]
            assert main(args) == 0
        return Job(job, info)

    return _make
