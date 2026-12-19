---
name: survey-to-3d
description: Run the builder and evaluator loop that turns a 2D survey file into a SketchUp site model. Use when the user gives a survey DXF, DWG or PDF and asks for a 3D model, or types /survey-to-3d <file>.
---

# Survey to 3D

Run this from the main session. The builder and the evaluator are separate
subagents so that neither sees the other's reasoning; they talk only through
files in the job directory.

## Steps

1. **Create the job.** Make `jobs/<job-id>/` with `input/` holding the survey
   file. Copy `contracts/job-contract.template.yaml` to
   `jobs/<job-id>/contract.yaml`, fill in what the survey states (contour
   interval, surveyor, units), and validate it against
   `contracts/schemas/job-contract.schema.json`. Ask the user only for values
   the survey does not state and the template marks as placeholders that
   matter for this job.

2. **Select the holdout.** If `validation.holdout_fraction` is above zero,
   run the holdout selector under `evaluator/` to write
   `jobs/<job-id>/holdout.json`. The builder does not choose which levels are
   withheld.

3. **Record the protected state.** Note `git status --porcelain -- evaluator
   specs contracts` before the builder runs.

4. **Build.** Start the `site-model-builder` agent with the job directory,
   the round number, and the build kind (`validation` first). On round two or
   later, also give it the path of the previous verdict file and nothing else
   from the evaluator.

5. **Check the boundary.** Compare `git status --porcelain -- evaluator specs
   contracts` with step 3. If the builder changed anything there, void the
   round, restore those paths, and tell the user.

6. **Evaluate.** Start the `site-model-evaluator` agent with the job
   directory and round number. Do not pass it the builder's reply.

7. **Act on the verdict** in `round-<n>/eval/verdict.json`:
   - `PASS` on a validation build: run one delivery build with every level
     and the same parameters, then evaluate it once more.
   - `PASS` on a delivery build: finish. Tell the user where the model is,
     list every assumed dimension, and give the accuracy figures with their
     sample sizes.
   - `REVISE`: start the next round from step 3, up to
     `process.max_rounds` in the contract.
   - `ESCALATE`, or `REVISE` at the round cap: stop and show the user the
     open blockers with their evidence files.

## What to tell the user at the end

The model path, the verdict, what was assumed instead of measured, and what
was left unclassified. If no SketchUp session was reachable, say plainly that
the scene file exists and the model does not.
