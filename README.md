# Architectual_Design_Practices

A project template for turning a 2D landscape or topographic survey into a
usable 3D SketchUp site model (terrain, buildings, walls, fences, trees,
roads, paving, water) in as few steps as possible, using two agents: one
builds the model, the other grades it against the survey.

## Status

This is a template. It contains the research, the requirements, the
contracts between the agents, the agent definitions and a draft of the
evaluator's specification. It does not yet contain the conversion pipeline,
the SketchUp extension or the audit scripts; those folders describe what
belongs in them. Nothing here has been run against SketchUp or a real survey.
Undecided points are listed in [`docs/open-items.md`](docs/open-items.md).

## The intended workflow

1. Put the survey file in a job folder and run `/survey-to-3d <file>`.
2. Confirm the proposed layer-to-feature mapping. This is asked once per
   surveyor and saved as a profile.
3. Receive the model, a verdict, and a list of every dimension that was
   assumed instead of measured.

## Where things are

| Path | What it is |
|---|---|
| [`reports/SketchUp survey to 3D automation.md`](reports/SketchUp%20survey%20to%203D%20automation.md) | Research report: academic literature, industry practice, and what they imply for the design |
| [`docs/architecture.md`](docs/architecture.md) | How the two agents, the contract and the files fit together |
| [`specs/requirements.md`](specs/requirements.md) | Numbered requirements for the model and the process |
| [`specs/evaluator-spec.md`](specs/evaluator-spec.md) | What the evaluator measures, the thresholds and the gate logic |
| [`contracts/`](contracts/) | Job contract template and the schemas for the contract, scene file and verdict |
| [`profiles/layer-map.default.yaml`](profiles/layer-map.default.yaml) | Starter rules for mapping survey layers to feature classes |
| [`.claude/agents/`](.claude/agents/) | Builder, evaluator and evaluator spec writer |
| [`.claude/skills/survey-to-3d/`](.claude/skills/survey-to-3d/SKILL.md) | The build and evaluate loop |

## Requirements for a full run

- Python 3.11 or later for the pipeline and the checks.
- Desktop SketchUp Pro or Studio on Windows or macOS for building and
  auditing the model. SketchUp has no headless mode and no Linux build.

## Regenerating the evaluator spec

After changing the requirements or the contract, run the
`evaluator-spec-writer` agent, then:

```bash
python3 tools/lint_evaluator_spec.py
```
