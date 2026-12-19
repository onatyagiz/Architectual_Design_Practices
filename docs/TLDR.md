# TL;DR

**What it is.** A framework that turns a 2D landscape or topographic survey
drawing into a 3D SketchUp site model (terrain, buildings, walls, fences,
trees, roads, paving, water), with one agent that builds and a second that
checks the result against the survey.

**The idea in three lines.**

1. Code computes the geometry; the agent only decides what each layer means
   and how to respond to findings.
2. The survey is the ground truth, so the checker measures instead of
   looking.
3. What "done" means (tolerances, defaults, budgets) is written in a job
   contract before anything is built.

## What you do

```
1. /survey-to-3d path/to/survey.dxf
2. Confirm the proposed layer mapping     (first job from a surveyor only)
3. Get the model, a verdict, and a list of what was assumed
```

## What happens

```
survey.dxf ─► BUILDER ─► scene.json ─► SketchUp model ─► EVALUATOR ─► verdict
                 ▲                                            │
                 └──────────── fix and rebuild (max 3) ◄──────┘
```

| Step | Who | Output |
|---|---|---|
| Read the drawing, map layers to features | Pipeline, you confirm once | `layer-map.yaml` |
| Recover levels, build terrain, place features | Pipeline | `scene.json`, `build-log.json` |
| Create the SketchUp model | SketchUp extension | `model.skp` |
| Measure the model against the survey | Evaluator | `verdict.json` with evidence |

## What works today

| Part | State |
|---|---|
| Research report | Done |
| Requirements, job contract, schemas | Done |
| Builder, evaluator and spec-writer agents | Defined |
| Evaluator specification (31 criteria) | Draft, not calibrated |
| Pipeline: survey to scene file | Working, 32 tests on synthetic surveys |
| File reading for every job file type | Working |
| SketchUp extension (scene to model) | Not built |
| Evaluator's audit scripts and fixtures | Not built |
| A run on a real survey | Not done |

So today the framework takes a DXF to a validated scene file. It does not yet
produce a `.skp`.

## Try it

```bash
pip install -e 'pipeline[read,test]'
```

```bash
python3 -m pytest pipeline/tests -q
```

```bash
python3 -m survey2scene describe path/to/survey.dxf
```

A full build needs a job folder; see `jobs/README.md` and `pipeline/README.md`.

## Ways to use it

| Way | Good for | Drawback |
|---|---|---|
| Work in this repository with Claude Code | Now, while it is still changing: agents, skills, pipeline and tests are all in one place | Client drawings sit beside framework code |
| A copy per project (template repository) | Keeping each client's data separate | Improvements do not flow back; copies drift |
| Claude Code plugin | Sharing with a team: install once, run from any project folder, versioned updates; a plugin carries skills, agents and hooks together | Needs packaging work first (paths, shipping the contracts and spec inside it) |
| One skill | The front half only: "turn this DXF into a scene file" in any Claude surface that runs code | A skill runs in one context, so the separate evaluator is lost; it cannot drive desktop SketchUp |
| Command-line pipeline, no agents | Batch runs and CI on surveys from a known surveyor; no AI cost | No help with unfamiliar layers, no independent check |
| SketchUp extension with a button | Daily use by a designer, fewest steps | The most work to build and maintain |

Recommended order: use it in this repository until the SketchUp side exists
and a few real surveys have gone through; then package it as a plugin, with
the pipeline as an installable command inside it; aim for the extension
button for routine jobs, keeping the agents for new surveyors and for
checking.

## Where to read more

| For | Read |
|---|---|
| Why it is designed this way, with sources | `reports/SketchUp survey to 3D automation.md` |
| How the pieces fit | `docs/architecture.md` |
| What the model must be | `specs/requirements.md` |
| What the evaluator checks | `specs/evaluator-spec.md` |
| Running the pipeline | `pipeline/README.md` |
| Reading DXF, PDF, SKP and the rest | `docs/file-reading.md` |
| What is undecided | `docs/open-items.md` |
