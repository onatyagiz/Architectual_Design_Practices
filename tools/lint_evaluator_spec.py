#!/usr/bin/env python3
"""Structural lint for specs/evaluator-spec.md.

Checks that the evaluator spec is complete and consistent with the files it
depends on. It does not judge whether a threshold is the right number; it
checks that every criterion has one, says where it came from, and can be
traced to a requirement, a contract field, a script and an evidence file.

Usage: python3 tools/lint_evaluator_spec.py [--root PATH]
Exit status 0 when clean, 1 when problems are found.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED_SECTIONS = [
    "Purpose and scope",
    "Inputs and independence",
    "Evidence pipeline",
    "Criteria",
    "Gate logic",
    "Verdict format",
    "Requirements not evaluated on the model",
    "Calibration and regression fixtures",
    "Open questions",
    "Changelog",
]

REQUIRED_FIELDS = [
    "Requirements",
    "Category",
    "Severity",
    "Decided by",
    "Method",
    "Threshold",
    "Basis",
    "Contract fields",
    "Script",
    "Evidence",
    "Unknown when",
    "Feedback must state",
]

SEVERITIES = {"blocker", "major", "advisory"}
DECIDERS = {"code", "vision"}
VAGUE = [
    "appropriate", "reasonable", "adequate", "sufficient", "acceptable",
    "good", "clean", "sensible", "suitable", "as needed", "where possible",
]

HEADING2 = re.compile(r"^## +(.+?)\s*$", re.M)
CRITERION = re.compile(r"^### +([A-Z]+[0-9]+) +[—-] +(.+?)\s*$", re.M)
FIELD = re.compile(r"^- \*\*(.+?):\*\* *(.*)$")
REQ_ID = re.compile(r"REQ-\d{3}")
CONTRACT_PATH = re.compile(r"`([a-z_]+(?:\.[a-z_]+)+)`")


def split_sections(text: str) -> dict[str, str]:
    matches = list(HEADING2.finditer(text))
    sections = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[m.group(1)] = text[m.end():end]
    return sections


def parse_criteria(body: str) -> list[dict]:
    matches = list(CRITERION.finditer(body))
    criteria = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        fields: dict[str, str] = {}
        current = None
        for line in body[m.end():end].splitlines():
            fm = FIELD.match(line)
            if fm:
                current = fm.group(1)
                fields[current] = fm.group(2).strip()
            elif current and line.startswith("  ") and line.strip():
                fields[current] += " " + line.strip()
            elif not line.strip():
                current = None
        criteria.append({"id": m.group(1), "title": m.group(2), "fields": fields})
    return criteria


def schema_has_path(schema: dict, dotted: str) -> bool:
    node = schema
    for part in dotted.split("."):
        props = node.get("properties", {})
        if part not in props:
            return False
        node = props[part]
    return True


def lint(root: Path) -> list[str]:
    problems: list[str] = []
    spec_path = root / "specs" / "evaluator-spec.md"
    if not spec_path.exists():
        return [f"{spec_path} does not exist"]
    text = spec_path.read_text(encoding="utf-8")
    requirements = (root / "specs" / "requirements.md").read_text(encoding="utf-8")
    contract_schema = json.loads(
        (root / "contracts" / "schemas" / "job-contract.schema.json").read_text()
    )
    known_reqs = set(re.findall(r"\*\*(REQ-\d{3})\*\*", requirements))

    front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not front:
        problems.append("missing front matter block (--- ... ---) at the top")
    else:
        if not re.search(r"^spec_version: *\"?\d+\.\d+\.\d+\"?\s*$", front.group(1), re.M):
            problems.append("front matter needs spec_version in MAJOR.MINOR.PATCH form")
        if not re.search(r"^requirements_version: *\"?\d+\.\d+\.\d+\"?\s*$", front.group(1), re.M):
            problems.append("front matter needs requirements_version")

    sections = split_sections(text)
    for name in REQUIRED_SECTIONS:
        if name not in sections:
            problems.append(f"missing section: ## {name}")
        elif not sections[name].strip():
            problems.append(f"empty section: ## {name}")

    criteria = parse_criteria(sections.get("Criteria", ""))
    if not criteria:
        problems.append("no criteria found under ## Criteria (expected '### ID — title')")

    seen: set[str] = set()
    covered: set[str] = set()
    fixtures = sections.get("Calibration and regression fixtures", "")
    for c in criteria:
        cid, f = c["id"], c["fields"]
        if cid in seen:
            problems.append(f"{cid}: duplicate criterion ID")
        seen.add(cid)
        for name in REQUIRED_FIELDS:
            if not f.get(name):
                problems.append(f"{cid}: field '{name}' is missing or empty")

        severity = f.get("Severity", "").lower()
        if severity and severity not in SEVERITIES:
            problems.append(f"{cid}: Severity must be one of {sorted(SEVERITIES)}")
        decider = f.get("Decided by", "").lower()
        if decider and decider not in DECIDERS:
            problems.append(f"{cid}: 'Decided by' must be one of {sorted(DECIDERS)}")
        if decider == "vision" and severity != "advisory":
            problems.append(f"{cid}: a vision-decided criterion must be advisory")

        reqs = set(REQ_ID.findall(f.get("Requirements", "")))
        if f.get("Requirements") and not reqs:
            problems.append(f"{cid}: Requirements lists no REQ-nnn ID")
        for r in sorted(reqs - known_reqs):
            problems.append(f"{cid}: {r} is not defined in specs/requirements.md")
        covered |= reqs

        cf = f.get("Contract fields", "")
        if cf and cf.strip().lower() != "none":
            paths = CONTRACT_PATH.findall(cf)
            if not paths:
                problems.append(f"{cid}: Contract fields must be `none` or backticked dotted paths")
            for p in paths:
                if not schema_has_path(contract_schema, p):
                    problems.append(f"{cid}: contract field `{p}` is not in job-contract.schema.json")

        threshold = f.get("Threshold", "")
        low = threshold.lower()
        for word in VAGUE:
            if re.search(rf"\b{re.escape(word)}\b", low):
                problems.append(f"{cid}: Threshold uses the unquantified word '{word}'")
        if threshold and severity != "advisory":
            if not (re.search(r"\d", threshold) or CONTRACT_PATH.search(threshold)):
                problems.append(f"{cid}: Threshold has no number and no contract field")

        script = f.get("Script", "")
        if script and "evaluator/" not in script:
            problems.append(f"{cid}: Script must be a path under evaluator/")
        evidence = f.get("Evidence", "")
        if evidence and "evidence/" not in evidence:
            problems.append(f"{cid}: Evidence must name a file under evidence/")

        if severity == "blocker" and not re.search(rf"\b{cid}\b", fixtures):
            problems.append(
                f"{cid}: blocker has no seeded-defect fixture in "
                "'Calibration and regression fixtures'"
            )

    not_evaluated = set(REQ_ID.findall(sections.get("Requirements not evaluated on the model", "")))
    for r in sorted(not_evaluated - known_reqs):
        problems.append(f"'Requirements not evaluated' cites unknown {r}")
    for r in sorted(known_reqs - covered - not_evaluated):
        problems.append(
            f"{r} is neither tested by a criterion nor listed under "
            "'Requirements not evaluated on the model'"
        )
    for r in sorted(covered & not_evaluated):
        problems.append(f"{r} is both tested and listed as not evaluated")

    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    problems = lint(args.root)
    if problems:
        print(f"{len(problems)} problem(s) in specs/evaluator-spec.md:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("specs/evaluator-spec.md: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
