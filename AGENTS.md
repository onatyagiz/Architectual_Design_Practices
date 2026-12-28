# Project guide

This repository is a template for converting 2D surveys into SketchUp site
models with a builder agent and an evaluator agent. Read
`docs/architecture.md` before changing anything structural.

## Rules that hold everywhere

- `specs/requirements.md` is the single source of requirements. Cite
  `REQ-nnn` IDs; do not restate requirements in other files.
- Thresholds live in the job contract. Do not hard-code a tolerance or budget
  in a script, a spec or an agent definition.
- Scene files are in metres, local to `origin_offset`. Only the SketchUp
  extension converts to SketchUp's internal units.
- Geometry comes from the pipeline. Do not write coordinates by hand and do
  not enable arbitrary Ruby evaluation in SketchUp.
- A dimension taken from a contract default is marked `assumed` and is never
  reported as measured.
- The builder does not change `evaluator/`, `specs/` or `contracts/`. The
  evaluator writes only inside a round's `eval/` folder.
- `specs/evaluator-spec.md` is written by the `evaluator-spec-writer` agent.
  After any edit to it, run `python3 tools/lint_evaluator_spec.py`.
- Read job files through `survey2scene describe`, as the
  `survey-file-reading` skill explains. Do not add an MCP server to the
  repository; optional ones are the user's choice (`docs/file-reading.md`).

## Checks

```bash
python3 tools/lint_evaluator_spec.py
```

```bash
python3 -m pytest pipeline/tests -q
```

```bash
python3 -m pytest evaluator/tests -q
```

`python3 tools/setup_pipeline.py` makes the pipeline runnable: it creates
`.venv`, installs the pipeline when either is missing, and prints the path
of the `survey2scene` program. Run it yourself before the first pipeline
command and use `.venv` for the checks above. Do not ask the user to open a
terminal or create an environment.

## Environment

SketchUp runs only as a desktop application on Windows or macOS. Anything
that needs a `.skp` file built or audited cannot run in a Linux container;
say so instead of reporting a result.
