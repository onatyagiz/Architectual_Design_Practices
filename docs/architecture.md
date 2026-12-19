# Architecture

This template turns a 2D landscape or topographic survey into a SketchUp site
model with two agents: a **builder** that produces the model and an
**evaluator** that grades it against the survey. A third, design-time agent
writes the evaluator's specification.

The reasoning and sources are in
[`reports/SketchUp survey to 3D automation.md`](../reports/SketchUp%20survey%20to%203D%20automation.md).

## Why it is shaped this way

- **Geometry is computed outside SketchUp.** SketchUp's own contour tool has
  no scripting interface and the application has no headless mode, so the
  terrain mesh and feature geometry are computed by ordinary code that can be
  tested anywhere, and a thin SketchUp extension only writes the result in.
- **The builder orchestrates a fixed pipeline.** It does not write coordinates
  or free-form Ruby. Its judgement is used for ambiguous layer classification
  and for responding to findings.
- **The evaluator measures with code.** The survey is numeric ground truth, so
  acceptance is decided by scripts comparing the model with the survey.
  Looking at images is a secondary screen, because invalid models usually look
  correct.
- **"Done" is fixed before the build.** A job contract carries every tolerance
  and budget, so nobody invents a threshold at grading time.

## The agents

| Agent | File | Role | Writes to |
|---|---|---|---|
| Builder | `.claude/agents/site-model-builder.md` | Runs intake, classification, terrain, features and the SketchUp build | `pipeline/`, `sketchup/`, `jobs/<id>/round-<n>/build/` |
| Evaluator | `.claude/agents/site-model-evaluator.md` | Grades the saved model, writes the verdict | `jobs/<id>/round-<n>/eval/` only |
| Evaluator spec writer | `.claude/agents/evaluator-spec-writer.md` | Derives `specs/evaluator-spec.md` from the requirements and the contract | `specs/evaluator-spec.md` only |

The loop itself is run from the main session by the `survey-to-3d` skill,
because subagents cannot start other subagents.

## Flow of one job

```
survey file
    │
    ▼
contract.yaml  ◄── filled in and validated before any build
    │
    ▼
┌──────────────────────── round n (max process.max_rounds) ───────────────────────┐
│  BUILDER                                    EVALUATOR                           │
│  intake → classify → condition              copy model, record hash             │
│  → terrain → features → stitch              run audits named in the spec        │
│  → scene.json → SketchUp build              compare with survey and contract    │
│  → model.skp + build-log.json   ───────►    → evidence/* + verdict.json         │
│          ▲                                           │                          │
│          └────────────── verdict.json (REVISE) ◄─────┘                          │
└─────────────────────────────────────────────────────────────────────────────────┘
    │ PASS on validation build → one delivery build with all levels → evaluate
    ▼
model.skp + verdict + list of assumed dimensions
```

A validation build withholds a sample of spot levels, chosen by a script the
builder does not control, so the evaluator can measure interpolation error on
points the terrain never saw. Once that passes, a delivery build uses every
level with the same parameters.

## Repository layout

```
.claude/agents/        the three agent definitions
.claude/skills/        survey-to-3d: the loop the main session runs
                       survey-file-reading: how to read each job file type
specs/
  requirements.md      single source of requirements (REQ-nnn)
  evaluator-spec.md    derived by the evaluator spec writer
contracts/
  job-contract.template.yaml
  schemas/             job contract, scene file, verdict
profiles/              layer-map rules, one confirmed profile per surveyor
pipeline/              builder-owned: survey2scene package and tests (survey to scene file)
sketchup/              builder-owned: the SketchUp extension with typed tools
evaluator/             evaluator-owned: audit scripts, holdout selector, fixtures
tools/                 lint_evaluator_spec.py
jobs/<job-id>/         one directory per survey (see jobs/README.md)
reports/               the research report
research_notes/        the cited notes behind the report
```

## Ownership rules

| Path | Builder | Evaluator | Spec writer |
|---|---|---|---|
| `pipeline/`, `sketchup/` | write | no | read |
| `evaluator/` | no access to change | run | read |
| `specs/requirements.md`, `contracts/` | read | read | read |
| `specs/evaluator-spec.md` | read | read | write |
| `jobs/<id>/round-<n>/build/` | write | read, as claims to test | no |
| `jobs/<id>/round-<n>/eval/` | read verdict only | write | no |

A subagent with shell access can still change files, so these rules are
checked, not assumed: the loop records a digest of `evaluator/`, `specs/`,
`contracts/` and the job contract before round one, recomputes it after each
builder run, and voids the round if it changed. The evaluator works on a
hashed copy of the model.

Running the evaluator on a different model from the builder is recommended;
set `model:` in the evaluator's front matter to do that.

## What runs where

| Stage | Needs |
|---|---|
| Parsing, classification, terrain, features, scene file | Python, any OS |
| Checks on the scene file and on exported meshes | Python, any OS |
| Building and auditing the `.skp` model | Desktop SketchUp Pro or Studio on Windows or macOS, with the project extension loaded |

A cloud session can therefore run everything up to the scene file. The
SketchUp steps need a machine with SketchUp installed.

## Changing the evaluator's rules

1. Edit `specs/requirements.md` or the contract template and schema.
2. Run the `evaluator-spec-writer` agent. It rewrites
   `specs/evaluator-spec.md`, bumps its version and runs
   `python3 tools/lint_evaluator_spec.py`.
3. Run the evaluator against the fixtures in `evaluator/fixtures/`. It must
   pass the clean reference and catch every seeded defect before the new spec
   is used on a real job.
