#!/usr/bin/env python3
"""Structural lint for specs/evaluator-spec.md.

Checks that the evaluator spec is complete and consistent with the files it
depends on. It does not judge whether a threshold is the right number; it
checks that every criterion has one, says where it came from, and can be
traced to a requirement, a contract field, a script and an evidence file.

Usage: python3 tools/lint_evaluator_spec.py [--root PATH] [--strict]
Exit status 0 when clean, 1 when problems are found. A contract field marked
[PROPOSED] is reported as a warning; --strict turns warnings into problems.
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
    "Not applicable when",
    "Unknown when",
    "Feedback must state",
]

SEVERITIES = {"blocker", "major", "advisory"}
DECIDERS = {"code", "vision"}
CATEGORIES = {
    "intake", "completeness", "positional accuracy", "logical consistency",
    "thematic accuracy", "budget", "process", "visual",
}
VAGUE = [
    "appropriate", "reasonable", "adequate", "sufficient", "acceptable",
    "good", "clean", "sensible", "suitable", "as needed", "where possible",
]

HEADING2 = re.compile(r"^## +(.+?)\s*$", re.M)
CRITERION = re.compile(r"^### +([A-Z]+[0-9]+) +[—-] +(.+?)\s*$", re.M)
FIELD = re.compile(r"^- \*\*(.+?):\*\* *(.*)$")
REQ_ID = re.compile(r"REQ-\d{3}")
BACKTICKED = re.compile(r"(\[PROPOSED\] *)?`([a-z_]+(?:\.[a-z_]+)*)`")
FENCE = re.compile(r"^```.*?^```[^\n]*$", re.M | re.S)
EVIDENCE_FILE = re.compile(r"evidence/[\w./-]+\.\w+")
SCRIPT_FILE = re.compile(r"evaluator/[\w./-]+\.\w+")


def blank_code_blocks(text: str) -> str:
    """Replace fenced code with blank lines so headings inside it are ignored."""
    return FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def split_sections(text: str, problems: list[str]) -> dict[str, str]:
    matches = list(HEADING2.finditer(text))
    sections = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        if m.group(1) in sections:
            problems.append(f"duplicate section: ## {m.group(1)}")
            continue
        sections[m.group(1)] = text[m.end():end]
    return sections


def parse_criteria(body: str, problems: list[str]) -> list[dict]:
    matches = list(CRITERION.finditer(body))
    parsed = {m.start() for m in matches}
    for h in re.finditer(r"^### +(.+?)\s*$", body, re.M):
        if h.start() not in parsed:
            problems.append(
                f"criterion heading does not parse: '### {h.group(1)}' "
                "(expected '### <ID> \u2014 <title>' with an em dash or hyphen)"
            )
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
            elif not line.strip():
                current = None
            elif current:
                fields[current] += " " + line.strip()
        criteria.append({"id": m.group(1), "title": m.group(2), "fields": fields})
    return criteria


def contract_paths(value: str, schema: dict) -> tuple[list[str], list[str], list[str]]:
    """Split backticked names into (valid paths, invalid dotted paths, proposed)."""
    valid, invalid, proposed = [], [], []
    for marker, name in BACKTICKED.findall(value):
        if marker:
            proposed.append(name)
        elif schema_has_path(schema, name):
            valid.append(name)
        elif "." in name:
            invalid.append(name)
    return valid, invalid, proposed


def schema_has_path(schema: dict, dotted: str) -> bool:
    node = schema
    for part in dotted.split("."):
        props = node.get("properties", {})
        if part not in props:
            return False
        node = props[part]
    return True


def lint(root: Path) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    warnings: list[str] = []
    spec_path = root / "specs" / "evaluator-spec.md"
    if not spec_path.exists():
        return [f"{spec_path} does not exist"], []
    raw = spec_path.read_text(encoding="utf-8")
    if len(re.findall(r"^```", raw, re.M)) % 2:
        problems.append("unclosed code fence (odd number of ``` lines)")
    text = blank_code_blocks(raw)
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
        rv = re.search(r"^requirements_version: *\"?(\d+\.\d+\.\d+)\"?\s*$", front.group(1), re.M)
        current = re.search(r"^Version: *(\d+\.\d+\.\d+)\s*$", requirements, re.M)
        if not rv:
            problems.append("front matter needs requirements_version")
        elif current and rv.group(1) != current.group(1):
            problems.append(
                f"requirements_version {rv.group(1)} does not match "
                f"specs/requirements.md Version {current.group(1)}"
            )
        if not re.search(r"^status: *\S+", front.group(1), re.M):
            problems.append("front matter needs status")

    sections = split_sections(text, problems)
    for name in REQUIRED_SECTIONS:
        if name not in sections:
            problems.append(f"missing section: ## {name}")
        elif not sections[name].strip():
            problems.append(f"empty section: ## {name}")

    present = [n for n in sections if n in REQUIRED_SECTIONS]
    if present != [n for n in REQUIRED_SECTIONS if n in sections]:
        problems.append("required sections are out of order")

    criteria = parse_criteria(sections.get("Criteria", ""), problems)
    if not criteria:
        problems.append("no criteria found under ## Criteria (expected '### ID — title')")

    seen: set[str] = set()
    covered: set[str] = set()
    fixture_targets = table_column(
        sections.get("Calibration and regression fixtures", ""), "target"
    )
    if fixture_targets is None:
        problems.append(
            "'Calibration and regression fixtures' needs a table with a 'Target' column"
        )
        fixture_targets = set()
    for c in criteria:
        cid, f = c["id"], c["fields"]
        if cid in seen:
            problems.append(f"{cid}: duplicate criterion ID")
        seen.add(cid)
        for name in REQUIRED_FIELDS:
            if not f.get(name):
                problems.append(f"{cid}: field '{name}' is missing or empty")

        severity = f.get("Severity", "").strip("` ").lower()
        if severity and severity not in SEVERITIES:
            problems.append(f"{cid}: Severity must be one of {sorted(SEVERITIES)}")
        decider = f.get("Decided by", "").strip("` ").lower()
        if decider and decider not in DECIDERS:
            problems.append(f"{cid}: 'Decided by' must be one of {sorted(DECIDERS)}")
        if decider == "vision" and severity != "advisory":
            problems.append(f"{cid}: a vision-decided criterion must be advisory")

        category = f.get("Category", "").strip("` ").lower()
        if category and category not in CATEGORIES:
            problems.append(f"{cid}: Category must be one of {sorted(CATEGORIES)}")

        reqs = set(REQ_ID.findall(f.get("Requirements", "")))
        if f.get("Requirements") and not reqs:
            problems.append(f"{cid}: Requirements lists no REQ-nnn ID")
        for r in sorted(reqs - known_reqs):
            problems.append(f"{cid}: {r} is not defined in specs/requirements.md")
        covered |= reqs

        cf = f.get("Contract fields", "")
        declared: set[str] = set()
        if cf and not re.match(r"`?none`?\b", cf.strip(), re.I):
            names = BACKTICKED.findall(cf)
            if not names:
                problems.append(f"{cid}: Contract fields must be `none` or backticked contract paths")
            for marker, name in names:
                if marker and schema_has_path(contract_schema, name):
                    problems.append(f"{cid}: `{name}` is marked [PROPOSED] but already exists in the schema")
                elif marker:
                    warnings.append(f"{cid}: contract field `{name}` is proposed, not yet in the schema")
                elif not schema_has_path(contract_schema, name):
                    problems.append(f"{cid}: contract field `{name}` is not in job-contract.schema.json")
                declared.add(name)

        threshold = f.get("Threshold", "")
        low = threshold.lower()
        for word in VAGUE:
            if re.search(rf"\b{re.escape(word)}\b", low):
                problems.append(f"{cid}: Threshold uses the unquantified word '{word}'")
        valid, invalid, proposed = contract_paths(threshold, contract_schema)
        for name in invalid:
            problems.append(
                f"{cid}: Threshold cites `{name}`, which is not in job-contract.schema.json "
                "(mark a field that does not exist yet as [PROPOSED])"
            )
        for name in valid + proposed:
            parents = {name.rsplit(".", n)[0] for n in range(name.count(".") + 1)}
            if not parents & declared:
                problems.append(f"{cid}: Threshold cites `{name}` but Contract fields does not list it")
        if threshold and severity != "advisory":
            if re.match(r"\s*see\b", low):
                problems.append(f"{cid}: Threshold must state the comparison, not point elsewhere")
            elif not (re.search(r"\d", threshold) or valid or proposed):
                problems.append(f"{cid}: Threshold has no number and no contract field")

        script = f.get("Script", "")
        if script and not SCRIPT_FILE.search(script):
            problems.append(f"{cid}: Script must name a file under evaluator/")
        evidence = f.get("Evidence", "")
        if evidence and not EVIDENCE_FILE.search(evidence):
            problems.append(f"{cid}: Evidence must name a file under evidence/")

        if severity == "blocker" and cid not in fixture_targets:
            problems.append(
                f"{cid}: blocker is not the Target of any fixture in "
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

    return problems, warnings


def table_column(body: str, header: str) -> set[str] | None:
    """Collect criterion IDs from the named column of every table in a section."""
    found = False
    ids: set[str] = set()
    index = None
    for line in body.splitlines():
        if not line.lstrip().startswith("|"):
            index = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        lowered = [c.lower() for c in cells]
        if header in lowered:
            index = lowered.index(header)
            found = True
        elif index is not None and index < len(cells):
            ids.update(re.findall(r"\b[A-Z]+[0-9]+\b", cells[index]))
    return ids if found else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--strict", action="store_true", help="treat warnings as problems")
    args = parser.parse_args()
    problems, warnings = lint(args.root)
    if args.strict:
        problems, warnings = problems + warnings, []
    for w in warnings:
        print(f"warning: {w}")
    if problems:
        print(f"{len(problems)} problem(s) in specs/evaluator-spec.md:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("specs/evaluator-spec.md: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
