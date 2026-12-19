"""Load and validate the job contract (REQ-061)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = REPO_ROOT / "contracts" / "schemas"


def load_schema(name: str) -> dict:
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text())


def load_contract(job_dir: Path) -> dict:
    path = job_dir / "contract.yaml"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; copy contracts/job-contract.template.yaml")
    contract = yaml.safe_load(path.read_text())
    jsonschema.validate(contract, load_schema("job-contract"))
    return contract
