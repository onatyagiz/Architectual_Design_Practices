---
name: survey-to-dxf
description: Convert a DXF or DWG survey into a 3D DXF for ZWCAD or AutoCAD with user review of the contract and layer mapping.
---

Run every command yourself, from the repository root, in this session.
The user is never asked to open a terminal, create an environment or run a
command: they answer questions and you act on the answers. The job folder
may be anywhere, including another drive.

Before the first command, run `python3 tools/setup_pipeline.py` (`python` or
`py` on Windows). It creates `.venv` and installs the pipeline when either
is missing, and prints the full path of the `survey2scene` program on its
last line. Use that path wherever these steps say `survey2scene`.

Run `survey2scene run --job "DIR"`. For a new job, add `--survey "FILE"`
when the user specifies a drawing. Quote paths and substitute actual values.

1. On exit 2 for a new contract, show the four printed settings. Ask the
   user to verify them. Apply only their corrections before the first
   build and rerun the command. When the job already has a contract from
   an earlier trial, show the survey file it names, those four settings
   and the default dimensions, one question at a time, and write into
   `contract.yaml` only what the user states.
2. On exit 2 for a proposal, show every row in a table with kind, name,
   proposed class, entity count, rule and available level evidence. Ask
   individually about every **CHOOSE A ROLE** layer and every suspect or
   unmatched mapping. Offer `spot_level` for ground, `top_level` for
   feature tops and `ignore` for unused levels. Ask for explicit approval
   of the remaining rows as a group. Then show what the proposal prints
   under "Heights written beside walls, fences and hedges": for each
   layer, how many texts give a height above the ground, how many the
   level of the top, what they lie beside and their wording. The text on
   every layer is read. Ask the user whether that reading is right. Where
   a layer is marked NOT USED, offer the class `note` for it.
3. Wait for all answers. Never confirm an unanswered mapping or treat
   silence or a saved profile as approval. Never edit `layer-map.yaml`
   by hand. Run `survey2scene confirm-map --job "DIR"` with one
   `--assign "LAYER=class"` per user choice or correction. Include all
   previous choices if confirming again. If an answer cannot be represented,
   stop and explain. Confirmation prints the heights again, with the
   classes as confirmed, and writes `height-labels.yaml` in the job
   folder: show it to the user before the build. How close a label must
   lie and the greatest height it may give are
   `survey.height_label_reach_m` and `survey.height_label_max_m` in
   `contract.yaml`; write there only what the user states. Then run
   `survey2scene run --job "DIR"` again.
4. For other stops, relay the reason and requested action. On exit 1,
   report the error. Never bypass a stop.
5. On exit 0, report the DXF path and the path of `model.dae` beside it
   (the same model for SketchUp: File > Import, COLLADA; it is in metres at
   the origin, and the run prints the offset back to survey coordinates),
   assumed dimensions by type and count, how many walls, fences and hedges
   take their height from a label and how many are assumed (the `heights`
   stage in the build log), the share not built with affected
   layers and reasons, the problems by kind from `problem_summary`, and
   what `survey_review` in the build log decided and asks. Identify
   user-approved ignored layers separately.
6. Grade the round: run
   `python evaluator/run_checks.py --job "DIR" --round N --kind delivery`
   with the `.venv` Python. Report the verdict, each failing or unknown
   blocker with its measured value, and the path of `verdict.json`. Do not
   edit anything under `evaluator/` to change a result.
7. Then ask what should change. A layer's class goes through
   `confirm-map`; a survey setting or a default dimension is the user's
   stated value written into `contract.yaml`. Run again: it builds the
   next round and keeps the earlier ones.
