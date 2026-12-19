---
name: survey-to-3d
description: Run the builder and evaluator loop that turns a 2D survey file into a SketchUp site model. Use when the user gives a survey DXF, DWG or PDF and asks for a 3D model, or types /survey-to-3d <file>.
---

# Survey to 3D

Run this from the main session. The builder and the evaluator are separate
subagents so that neither sees the other's reasoning; they talk only through
files in the job directory.

## Before you start

Run every command yourself, from the repository root. The user is never
asked to open a terminal, create an environment or run a command. Run
`python3 tools/setup_pipeline.py` (`python` or `py` on Windows) first: it
creates `.venv` and installs the pipeline when either is missing, and prints
the full path of the `survey2scene` program. Give that path to the builder.

## Steps

1. **Create the job.** Make `jobs/<job-id>/` with `input/` holding the survey
   file, or use the folder the user names. Copy `contracts/job-contract.template.yaml` to
   `jobs/<job-id>/contract.yaml`, fill in what the survey states (contour
   interval, surveyor, `survey.drawing_units`, model units), and validate it against
   `contracts/schemas/job-contract.schema.json`. Ask the user only for values
   the survey does not state and the template marks as placeholders that
   matter for this job.

2. **Select the holdout.** If `validation.holdout_fraction` is above zero,
   run the holdout selector under `evaluator/` to write
   `jobs/<job-id>/holdout.json`. The builder does not choose which levels are
   withheld.

3. **Record the protected state.** Before round one, write a digest of the
   protected paths and of the contract to `jobs/<job-id>/protected.sha256`:

   ```bash
   { find evaluator specs contracts -type f -print0 | sort -z | xargs -0 sha256sum; sha256sum "jobs/<job-id>/contract.yaml"; } | sha256sum
   ```

   A digest catches a change the builder committed, which `git status` would
   not show.

4. **Build.** Start the `site-model-builder` agent with the job directory,
   the round number, and the build kind (`validation` first). On round two or
   later, also give it the path of the previous verdict file and nothing else
   from the evaluator.

5. **Check the boundary.** Recompute the digest and compare it with step 3.
   If it differs, void the round, restore those paths from git, and tell the
   user.

6. **Evaluate.** Start the `site-model-evaluator` agent with the job
   directory, the round number and the build kind. Do not pass it the
   builder's reply.

7. **Act on the verdict** in `round-<n>/eval/verdict.json`:
   - `PASS` on a validation build: run one delivery build with every level
     and the same parameters, then evaluate it once more.
   - `PASS` on a delivery build: finish. Tell the user where the model is,
     list every assumed dimension, and give the accuracy figures with their
     sample sizes.
   - `REVISE`: start the next round from step 4, up to
     `process.max_rounds` in the contract. A delivery build that gets
     `REVISE` is followed by a validation build.
   - `ESCALATE`: stop and show the user the open blockers with their
     evidence files. If the cause is the evaluator's own environment (for
     example no SketchUp session), fix it and repeat step 6 for the same
     round without rebuilding; that round does not count against the cap.

## What to tell the user at the end

The model path, the verdict, what was assumed instead of measured, and what
was left unclassified. If no SketchUp session was reachable, say plainly that
the scene file exists and the model does not.
