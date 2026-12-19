---
name: survey-to-dxf
description: Convert a DXF or DWG survey into a 3D DXF for ZWCAD or AutoCAD with user review of the contract and layer mapping.
---

Run `survey2scene run --job "DIR"`. For a new job, add `--survey "FILE"`
when the user specifies a drawing. Quote paths and substitute actual values.

1. On exit 2 for a new contract, show the four printed settings. Ask the
   user to verify them. Apply only their corrections before the first
   build and rerun the command.
2. On exit 2 for a proposal, show every row in a table with kind, name,
   proposed class, entity count, rule and available level evidence. Ask
   individually about every **CHOOSE A ROLE** layer and every suspect or
   unmatched mapping. Offer `spot_level` for ground, `top_level` for
   feature tops and `ignore` for unused levels. Ask for explicit approval
   of the remaining rows as a group.
3. Wait for all answers. Never confirm an unanswered mapping or treat
   silence or a saved profile as approval. Never edit `layer-map.yaml`
   by hand. Run `survey2scene confirm-map --job "DIR"` with one
   `--assign "LAYER=class"` per user choice or correction. Include all
   previous choices if confirming again. If an answer cannot be represented,
   stop and explain. After confirmation run
   `survey2scene run --job "DIR"` again.
4. For other stops, relay the reason and requested action. On exit 1,
   report the error. Never bypass a stop.
5. On exit 0, report the DXF path, assumed dimensions by type and count,
   the share not built with affected layers and reasons, and the problem
   count. Identify user-approved ignored layers separately.
