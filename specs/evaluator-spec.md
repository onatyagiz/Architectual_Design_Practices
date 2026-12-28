---
spec_version: 0.6.0
requirements_version: 0.6.0
status: draft
---

# Evaluator specification: survey to 3D site model

This file is the only source of grading rules for the `site-model-evaluator`
agent. Follow it as written. Where it is silent, the result is `unknown`, not
a judgement call. Requirements are cited by ID from `specs/requirements.md`
and are not restated here. Every tolerance and budget is read from the job
contract, `contract.yaml` in the job folder; this file contains none.

The project is delivered in two stages. A stage 1 job delivers a 3D drawing,
`model.dxf`. A stage 2 job delivers a SketchUp model, `model.skp`. Every
criterion names the stages it is run on, and a criterion of the other stage
takes no part in a verdict.

Status `draft` means: no fixture has been run and the thresholds have not
been calibrated. The stage 1 scripts under `evaluator/checks/` are written
from this file and revised after it: a criterion that is new or changed in
this version is graded as written here only once its script has been
revised. The criteria that run on stage 2 alone are carried over from 0.2.0
and cannot be run until the SketchUp side exists (T-201 to T-203 in
`docs/tasks.md`).

## Purpose and scope

### What is graded

One delivered model per round, measured against three external references:
the survey file named by `survey.file`, read by the evaluator's own parser;
the job contract; and the confirmed layer map named by
`classification.layer_map`.

| Job stage | Delivered model |
|---|---|
| 1 | `round-<n>/build/model.dxf`, a 3D drawing in the survey's units and coordinates |
| 2 | `round-<n>/build/model.skp` |

A stage 1 round also holds `round-<n>/build/model.dae`, the file SketchUp
imports. It is graded by reading it and comparing it with the drawing (L9).

The job folder also holds `height-labels.yaml`, the report REQ-017 asks for.
It is not part of the model. X5 grades it by reading it.

The scene file and the build log are the builder's claims. They are used to
join model entities to source entities and to read declarations. No criterion
passes on either alone when the same quantity can be measured on the
delivered model.

### What is not graded

- How the builder worked: its transcript, its reasoning, its code.
- Whether the survey is correct. The survey is ground truth.
- Appearance. Stage 1 has no image check; stage 2 has the advisory screen V1.
- Whether SketchUp opens `model.dae`, and how it shows it (D-28). The
  evaluator never starts SketchUp on a stage 1 job.
- Anything `specs/requirements.md` lists as out of scope.
- Requirements that cannot be observed in the evaluator's inputs. They are
  listed in "Requirements not evaluated on the model".

### Requirements tested in part

A criterion cites each of these requirements, but no criterion covers the
clause in the second column. A `pass` says nothing about that clause.

| Requirement | Clause not covered | Why | Who checks it instead |
|---|---|---|---|
| REQ-007 | Entities inside block definitions; an entity for which the survey index holds no point (a hatch, for example) | The evaluator indexes model-space entities and judges distance from their points (D9) | Pipeline tests |
| REQ-010 | Rule and confidence for entities that are not in a feature | The scene file records them for features only | Pipeline tests |
| REQ-011 | That a person confirmed the mapping for this survey, and that a saved profile did not | T5 reads the layer map's `confirmed` flag; who set it is not recorded | Orchestrator |
| REQ-012 | Stop and ask when the ceiling is exceeded | The user's answer is recorded only as the builder's claim in the build log | Orchestrator |
| REQ-014 | Ignored entities listed by the builder | The scene file has no list for them; C3 counts them itself | Nobody yet |
| REQ-015 | Reviewed before the terrain is built; that a level left out stands off the ground around it | The order is not observable, and the contract carries no distance for "stands off"; T8 reports each level's distance from the terrain | Pipeline tests |
| REQ-016 | Which levels the review should have raised as questions; that a question did not stop the build | The contract carries no rule for a level the review cannot explain; a stopped build delivers no model | Pipeline tests |
| REQ-017 | The report made before the layer map is confirmed; that either report was shown to the user; how many texts give a height above the ground, how many the level of a top and how many cannot be settled; the forms of wording | The proposal is not an input, and what the user saw is not recorded. The report judges a number against the nearest ground level and the build against the foot of the line, so X5 does not compare that split | Orchestrator; pipeline tests |
| REQ-024 | Decimation was needed; comparison with the undecimated mesh | The undecimated mesh is not saved; P2 compares the decimated mesh with the source levels | Pipeline tests |
| REQ-025 | Contours re-joined at labels; a level carried from a labelled piece to an unlabelled one | Pipeline behaviour; the evaluator gives an unlabelled piece no level | Pipeline tests |
| REQ-026 | The builder's own report of the largest difference and its position | The build log has no schema and gives no position; P9 reports its own | Nobody yet |
| REQ-028 | Beyond its marked levels a line lies on a terrain "built from everything else" | Would need a second build without the line; P5 measures only that it lies on the terrain | Pipeline tests |
| REQ-031 | Wall thickness realised in geometry | The drawing shows a wall as upright faces on its line | Nobody yet |
| REQ-033 | Stage 2: scaling from stem diameter | Not measurable on a 2D face-camera tree | Nobody yet |
| REQ-035 | Stage 1: that a water body is a surface | The drawing holds its outline as a closed line; P8 measures its level | Nobody yet |
| REQ-038 | Stage 1: an assumed thickness or width flagged in the drawing | A drawing entity carries no attribute; T2 reads the layer name, which speaks of heights only | Nobody yet |
| REQ-039 | (a) That a label went to the nearest line, and marks the nearest point of it, more closely than the written length of its text (D10); whether a number in metres beside a word of another measure states a height. (b) Where a closed run starts; the top between two levels of the top whose straight run would meet the ground. (d) The reason given for one label | REQ-039 does not say from which point of a text a distance is taken, and is does not settle the other points listed under (a) and (b), so T7 and T9 accept either reading. The build log gives reasons by layer, not by label | Pipeline tests |
| REQ-042 | Stage 2: how interpolated ground is marked in the SketchUp model | No rule exists; L8 runs on stage 1 | Stage 2 design |
| REQ-057 | Where contours shape the terrain: that each point outside the listed kinds repairs a flat triangle | P13 bounds their number by the build log's count, a claim | Pipeline tests |
| REQ-058 | That SketchUp opens the file, and how it shows the lines, the point crosses and the group names; that nothing in the round depends on SketchUp | The evaluator does not start SketchUp (D-28); L9 reads the file | The owner, on import; orchestrator |
| REQ-061 | Contract existed and validated before the first build; change of fields other than tolerances | The evaluator first runs after the build; X1 reports other changes without failing | Orchestrator |
| REQ-063 | The evaluator read nothing else; the builder left protected paths alone | The evaluator cannot observe its own launch, and may not read the orchestrator's digest file | Orchestrator |
| REQ-067 | Parameters unchanged | X4 compares the digest the builder wrote in the scene file; the parameters are not an input | Pipeline tests |
| REQ-069 | Validated before the drawing was written | G1 validates the scene file after the build | Pipeline tests |

## Inputs and independence

### Files the evaluator may read

The evaluator is given the job folder as a path. It may lie outside the
repository. `<job>` stands for it, and paths below are relative to it unless
they start at the repository root. This is the list in REQ-063 plus
`model.dae`, `height-labels.yaml` and the evaluator's own rules and scripts.

| File | Used for |
|---|---|
| `contract.yaml` | Every threshold |
| the file named by `classification.layer_map` | The class of each source entity |
| the file named by `survey.file`, and `survey.tree_schedule` when set | Ground truth |
| `holdout.json` | Levels withheld from a validation build; written by `evaluator/select_holdout.py` |
| `round-<n>/build/scene.json` | Joins and declarations (claims) |
| `round-<n>/build/build-log.json` | The facts listed in D4, as claims |
| `height-labels.yaml` | The report of the texts that state a height (REQ-017), written when the layer map was confirmed; read by X5 only |
| `round-<n>/build/model.dxf` (stage 1) or `model.skp` (stage 2) | The artefact under test; read once, to copy it |
| `round-<n>/build/model.dae` (stage 1) | The file for SketchUp; read in place by L9 and never opened in SketchUp |
| `round-<k>/eval/` for k < n | The evaluator's own earlier verdicts and evidence |
| `specs/evaluator-spec.md`, `contracts/schemas/`, `evaluator/` | Rules, schemas, scripts |

`survey.file` is resolved against `<job>` with `\` and `/` both read as
separators.

### Files the evaluator must not read

The builder's transcript or reply; `pipeline/` and `sketchup/`; `params.yaml`,
`layer-map.proposed.yaml` and any other file in `<job>` or in a `build/`
folder that the table does not name; earlier rounds' `build/` folders;
`protected.sha256`. If a script needs a file that is not in the table, the
criterion is `unknown`. Do not substitute another file.

The evaluator's scripts use ezdxf, numpy, scipy, shapely, PyYAML and
jsonschema. They never import the pipeline package (`survey2scene`) and never
run a pipeline command to obtain a measurement.

### Hashed working copy

1. Copy the delivered model to `round-<n>/eval/` under the same file name.
2. Record the SHA-256 of both files in `evidence/inputs.json`. The value for
   the copy is `model_sha256` in the verdict.
3. Open only the copy. No script writes to it. In stage 2 the
   in-application audit runs inside one operation that is aborted, and
   records `Model#modified?`.
4. After the last check, hash both files again. X2 compares the values.

A repeat evaluation of the same round replaces everything in
`round-<n>/eval/`.

### How the orchestrator checks the builder's boundary

Before round one the orchestrator writes a digest of `evaluator/`, `specs/`,
`contracts/` and the job contract to `<job>/protected.sha256`. It recomputes
the digest after every builder run and voids the round when it differs. The
evaluator does not read that file. It keeps its own record:
`evaluator/checks/prepare_inputs.py` writes a digest of the same three folders
and hashes of the contract to `evidence/inputs.json` each round, and X1 and X2
compare them with the baseline round (D0). After the owner changes the rules
on purpose, the orchestrator has the baseline round evaluated again, which
replaces its record.

### Build kind and round

The orchestrator gives the round number `n` and the build kind (`validation`
or `delivery`). X3 checks that the scene file states the same kind. A job
whose `validation.holdout_fraction` is zero has no validation build: every
round is a delivery build ("Gate logic").

## Evidence pipeline

All output goes to `<job>/round-<n>/eval/`. Evidence paths in this file are
relative to that folder.

### Inspection routes

| Route | Stage | What it is | Used by |
|---|---|---|---|
| D. Drawing read outside any CAD program | 1 | `evaluator/checks/read_model.py` reads the copy of `model.dxf` with ezdxf | Every stage 1 criterion that measures the model |
| E. File for SketchUp read as XML | 1 | `evaluator/checks/check_dae.py` reads `build/model.dae` without SketchUp | L9 only |
| A. In-application audit | 2 | `evaluator/checks/audit_model.rb`, run inside desktop SketchUp on the copy, read-only | Every stage 2 criterion that measures the model |
| B. Exported mesh, checked outside | 2 | `evidence/mesh/model.obj`, written by the audit script, checked with trimesh and val3dity | L1, L2, L3, L4 |
| C. Fixed-camera images | 2 | `evaluator/checks/capture_views.rb`, after the audit | V1 only |

Stage 1 makes no image and never starts SketchUp.

### Running the scripts

Every script is run from the repository root with the interpreter of the
repository's `.venv`:

```
<python> evaluator/checks/<script>.py --job <job> --round <n> --kind <validation|delivery>
```

A script exits 0 when it wrote its evidence file, whatever the results, and 1
otherwise. Shared code (D1, D5, D6, D7, D9, D10, and the reading of the
three preparatory files) lives in `evaluator/checks/common.py`.

| Script | Stage | Reads | Writes | Decides |
|---|---|---|---|---|
| `prepare_inputs.py` | 1, 2 | contract, schemas, `build/`, whether `height-labels.yaml` exists, the three protected folders | the model copy, `evidence/inputs.json` | nothing |
| `survey_index.py` | 1, 2 | contract, layer map, survey | `evidence/survey_index.json` | nothing |
| `read_model.py` | 1 | model copy, `scene.json`, `inputs.json` | `evidence/model.json` | nothing |
| `check_process.py` | 1, 2 | `inputs.json` of this round, of the baseline round and of round n − 1; verdict of round n − 1; contract; scene; `holdout.json`; `height-labels.yaml`; survey index | `evidence/process.json` | X1, X2, X3, X4, X5 |
| `check_intake.py` | 1, 2 | contract, scene, build log, the three preparatory files | `evidence/intake.json` | G1, G2, G3, G4, G5, G6 |
| `check_completeness.py` | 1, 2 | contract, scene, survey index, model, `intake.json` | `evidence/completeness.json` | C1, C2, C3 |
| `check_drawing.py` | 1 | contract, scene, survey index, model | `evidence/drawing.json` | L7, T6, M1 |
| `check_review.py` | 1 | contract, scene, build log, survey index, model | `evidence/review.json` | T8 |
| `check_terrain.py` | 1, 2 | contract, layer map, scene, build log, `holdout.json`, survey index, model, `intake.json`, `process.json`, `review.json` | `evidence/terrain.json` | P2, P3, P4, P6, P9, P10, P13, L8, T5 |
| `check_features.py` | 1, 2 | contract, scene, build log, survey index, model, `completeness.json`, `terrain.json` | `evidence/features.json` | P1, P5, P7, P8, P11, P12, T2, T7, T9 |
| `check_dae.py` | 1 | contract, scene, `build/model.dae`, model | `evidence/dae.json` | L9 |
| `audit_model.rb`, `capture_views.rb` | 2 | model copy | `evidence/model_audit.json`, `evidence/mesh/model.obj`, `evidence/images/` | nothing |
| `check_solids.py` | 2 | audit, mesh | `evidence/solids.json` | L1, L2, L3, L4 |
| `check_structure.py` | 2 | contract, scene, audit | `evidence/structure.json` | L5, L6, T1, T3, T4, and M1 in stage 2 |
| `evaluator/gate.py` | 1, 2 | every evidence file | `verdict.json` | the verdict |

A check reads another check's evidence file only where its Method names that
criterion's result. Everything else it computes from the three preparatory
files.

### Order of checks

Run every step even when an earlier one fails, so that one round returns all
findings. A step whose input is missing writes `unknown` results.

1. `prepare_inputs.py`: decide the stage (D0); copy and hash the model; hash
   the contract and the protected folders; validate `contract.yaml` and
   `scene.json` against their schemas; store the scene snapshot X4 needs.
2. `survey_index.py` (D2).
3. Stage 1: `read_model.py` (D3). Stage 2: `audit_model.rb`, then
   `capture_views.rb`, in SketchUp (D3).
4. `check_process.py`, `check_intake.py`, `check_completeness.py`,
   `check_drawing.py` (stage 1), `check_review.py` (stage 1),
   `check_terrain.py`, `check_features.py`, `check_dae.py` (stage 1), in
   this order. `check_review.py` runs before `check_terrain.py` because P2
   reads its result. Stage 2 adds `check_solids.py` and `check_structure.py`, then
   the visual screen V1.
5. `evaluator/gate.py`: re-hash the model files, apply "Gate logic", write
   `verdict.json`, validate it against the verdict schema.

### When two sources disagree

- The drawing and the scene file: the drawing is measured. L7 records the
  difference.
- The build log and a measurement: the measurement decides. The criterion
  that reads the log value says whether the difference fails it.
- Stage 2, routes A and B (L1 and L3): an object passes only when both
  routes pass it. When they disagree the object fails and is listed in
  `evidence/solids.json` under `route_disagreement`. Do not choose the route
  that passes. An image never changes a code result.

### D0. Job, stage and baseline round

- The job's stage is the contract's `stage` (1 or 2). Where a contract
  written before the field existed lacks it, the stage is 2 when
  `round-<n>/build/model.skp` exists and 1 otherwise.
- The delivered model is `round-<n>/build/model.dxf` in stage 1 and
  `round-<n>/build/model.skp` in stage 2.
- The baseline round `b` is the lowest round of the job that has
  `eval/evidence/inputs.json`. It is `n` itself in the first round evaluated.

`evidence/inputs.json` holds: `job_id`, `stage`, `round`, `build_kind`,
`baseline_round`; `files_present` (scene, build log, model, layer map, survey,
holdout, height-label report); `model_file`, `model_sha256_build`, `model_sha256_copy` and, written
by the gate, the two hashes taken after the last check; `survey_sha256`;
`contract_sha256` and `contract_sections_sha256` (one SHA-256 per top-level
key, over its value written as JSON with sorted keys and no white space);
`protected_digest` and `protected_files` (path and SHA-256 of every file
under `evaluator/`, `specs/`, `contracts/`); `schema_errors` for the contract
and for the scene file; and `scene_snapshot` (`pipeline_parameters_sha256`,
`terrain.decimated`, and for each feature its `id`, `class`, `source.handles`,
`dimensions` and `geometry.points`).

| `inputs.json` field | Read by |
|---|---|
| `stage`, model hashes, `protected_digest`, `protected_files` | X2, the gate |
| `contract_sections_sha256`, `schema_errors.contract` | X1 |
| `schema_errors.scene`, `survey_sha256` | G1 |
| `scene_snapshot`, `contract_sha256` | X4 |
| `files_present` | every check, for the common unknowns of D6 |

### D1. Frames and units

- Evidence files are in metres, in the survey frame.
- Unit factors, in metres per unit: m 1, mm 0.001, cm 0.01, ft 0.3048,
  in 0.0254.
- Drawing unit: `survey.drawing_units` when it is not null; otherwise the DXF
  header variable `$INSUNITS` of the survey when it is 1 (in), 2 (ft),
  4 (mm), 5 (cm) or 6 (m); otherwise undetermined.
- Written unit: `survey.written_units` when it is not null; otherwise `m`
  when the drawing unit is `m`; otherwise undetermined.
- Survey frame: survey coordinates, and levels held in geometry or in an
  elevation property, multiplied by the drawing-unit factor. A level or
  dimension read from text or from a block attribute is multiplied by the
  written-unit factor.
- Scene frame: scene coordinates plus scene `origin_offset`, in X, Y and Z,
  give the survey frame.
- Model frame, stage 1: coordinates of `model.dxf` multiplied by the
  drawing-unit factor are in the survey frame, with no offset (REQ-056).
  Stage 2: SketchUp world coordinates converted from inches to metres, plus
  scene `origin_offset`.
- "Plan distance" is distance in X and Y only.

### D2. Survey index

`evaluator/checks/survey_index.py` reads the survey file itself and never
reads `scene.json`. A DWG is first converted to DXF into `eval/` by the
evaluator's own converter call. A PDF cannot be indexed in this version.

For every model-space entity (an INSERT is one entity; entities inside block
definitions are not indexed) `entities` records:

- `handle`, `type`, `layer`, `block`, `text`, `attributes`.
- `derived_class`: the confirmed layer map's `block_rules`, then its `rules`,
  applied in file order; the first match wins. A rule's names are its
  `layers`, `names` or `any` list. Names are compared upper-cased with spaces
  and underscores replaced by `-`. `exact` matches the whole name, `prefix`
  the start, `keyword` any substring. The result is a class named in the
  layer map (the feature classes of D4, `contour_major`, `contour_minor`,
  `spot_level`, `top_level`, `level_layer`, `breakline`, `note`, `ignore`),
  or `unresolved`. The evaluator does not apply `geometric_heuristics`.
- `trace`: the plan path of a LINE, LWPOLYLINE, POLYLINE, ARC, CIRCLE,
  ELLIPSE or SPLINE, with every curved part flattened to a sag of at most
  `tolerances.horizontal_m`, and `closed` (the entity's closed flag, or first
  and last trace point within `tolerances.horizontal_m`). Distances "to a
  trace" are plan distances to this path.
- `corners`: the points a model must reproduce exactly: LINE end points,
  LWPOLYLINE and POLYLINE vertices, the end points of an ARC and of an open
  ELLIPSE or SPLINE, and the position of a POINT or INSERT, each with the Z
  the geometry carries. `curve_points`: the trace points that are not
  corners. A CIRCLE also records `centre` and `radius`.
- `usable`: true when the entity's type is one its derived class is built
  from:

| Derived class | Entity types it is built from |
|---|---|
| `building`, `water` | LWPOLYLINE, POLYLINE, CIRCLE, ELLIPSE, SPLINE with a closed trace |
| `wall`, `retaining_wall`, `fence`, `hedge`, `kerb`, `road`, `paving`, `step`, `bank`, `boundary` | LINE, LWPOLYLINE, POLYLINE, ARC, CIRCLE, ELLIPSE, SPLINE |
| `tree`, `service` | INSERT, POINT, CIRCLE |
| `draped` | the line types of the row above, POINT, INSERT |

`building_outlines` lists the closed trace of every usable `building` entity.

`height_texts` lists every TEXT and MTEXT that states a height, whatever its
derived class, with its reading and its position as D10 defines them.

Levels. `levels` lists each level as `{handle, text_handle, role, kind,
layer, x, y, z, encoding}`. `role` follows the derived class: `ground` for
`spot_level` and `breakline`; `contour` for `contour_major` and
`contour_minor`; `top` for `top_level`; `ignored` for `ignore`. `kind` is
`spot`, `contour_vertex` or `breakline_vertex`. A value of exactly zero is
not a level. Encodings are tried in this order:

- `3d-geometry`: a vertex or position with Z not equal to zero.
- `elevation-property`: an LWPOLYLINE or 2D POLYLINE with a non-zero
  elevation; every vertex takes it.
- `block-attribute`: an INSERT with exactly one attribute whose tag,
  upper-cased, is ELEV, ELEVATION, LEVEL, LVL, Z or HEIGHT and whose value is
  a number; or, when no tag matches, exactly one attribute with a decimal
  value. More than one candidate gives no level.
- `text`, for a marker: a marker is a POINT, INSERT or CIRCLE with no level
  from the encodings above. A level text is a TEXT or MTEXT of the same
  derived class whose content, stripped of white space, matches
  `^[+-]?[0-9]+\.[0-9]+$`. The distance between them is the plan distance
  from the marker to the text's insertion point, or to its alignment point
  when it has one and that is nearer. Pairing runs twice: among the markers
  and texts of one layer, then among those still unpaired of one derived
  class. Each time, a marker and a text are paired when each is the other's
  nearest candidate. The level carries the marker's handle and position and
  the text's value; `text_handle` names the text.
- `text`, for a contour: a contour entity with no level from its geometry
  takes one from labels. A label is a TEXT or MTEXT of derived class
  `contour_major` or `contour_minor` whose content, stripped of white space,
  matches `^[+-]?[0-9]+(\.[0-9]+)?$`. Each label goes to the contour without
  a geometric level whose trace is nearest to its insertion point. A contour
  takes its labels' value when they agree within `tolerances.level_match_m`.

The index also lists `unpaired_markers`, `unpaired_texts`,
`contours_conflicting_labels` and `contours_without_level`; none of them has
a level. `encodings` is the set of encodings among the levels of role
`ground` and `contour`.

The ground levels are the levels of role `ground`, together with the levels
of role `contour` when `survey.contours_use` is absent or `build`.

| `survey_index.json` field | Read by |
|---|---|
| `entities` (class, usable, trace, corners) | C1, C2, C3, P1, P8, P11, P12, P13, T2, T6, T7, T9, X5 |
| `height_texts` | T7, T9, X5 |
| `levels`, ground levels | G1, G2, G4, G5, P2, P3, P4, P9, P10, P11, P12, P13, L7, T5, X3 |
| `building_outlines` | P2, P10, P12 |
| `encodings`, the unpaired and unlabelled lists | G1, G4 |

### D3. Model reading

Stage 1. `evaluator/checks/read_model.py` reads the copy of `model.dxf` and
writes `evidence/model.json`:

- `insunits` (the drawing's `$INSUNITS`), `dxf_version`, and `by_layer`
  (entity counts by layer and type).
- `entities`, in file order: `{i, type, layer, layer_class, assumed,
  vertices, closed, feature_id, belongs_to, class_match}`. Coordinates are
  multiplied by the drawing-unit factor (D1). A 3DFACE lists its corners in
  stored order, dropping a corner equal to the one before it. A POLYLINE
  lists its vertices and its closed flag. A POINT lists its location. Any
  other type has `unsupported` true and no vertices.
- Layer class. A layer name is read upper-cased. `3D-TERRAIN` holds surveyed
  terrain and `3D-TERRAIN-INTERPOLATED` holds interpolated terrain; both
  have layer class `terrain`. `3D-TOP-LEVELS` has layer class `top_levels`.
  Any other name has layer class k when it is `3D-` followed by the name of
  feature class k, upper-cased with `-` for `_`, and then ends or continues
  with `-`; when two classes fit, the longer name wins. A name that fits
  none has no layer class. `assumed` is true when the rest of the name
  contains `ASSUMED`.
- `terrain`: `vertices` (corners of the faces on the two terrain layers,
  merged when within `tolerances.horizontal_m` in plan and
  `tolerances.level_match_m` in Z); `triangles` (`[a, b, c]` in stored order,
  with `interpolated` true on `3D-TERRAIN-INTERPOLATED`, and the entity
  index); `not_triangles` (entities on a terrain layer that are not a 3DFACE
  with three distinct corners).
- Belonging. An entity with a layer class other than `terrain` belongs to a
  scene feature f when their kinds agree (a POINT with a feature of geometry
  type `point`; any other entity with a `polyline` or `polygon` feature) and
  every vertex of the entity lies within `tolerances.horizontal_m`, in plan,
  of f's path: the polyline through scene `geometry.points` plus
  `origin_offset`, closed for a `polygon`. An entity can belong to several
  features, because surveys hold lines drawn twice. `belongs_to` lists them.
  `feature_id` is the first in this order: class equal to the layer class,
  then lowest `id`. `class_match` says whether that class equals the layer
  class. An entity of layer class `top_levels` is matched instead to a scene
  `top_levels` point.
- `features`: for each scene feature f, `E(f)`: the entities that belong to
  f and whose layer class is f's class, together with the entities that
  belong to f and to no feature whose class is their layer class. The second
  kind is drawn on the wrong layer: its geometry is still measured as f's,
  and T6 alone reports the layer.
- `faces_total`: the number of 3DFACE entities, and the same by layer class.

Two points match when they are within `tolerances.horizontal_m` in plan and
`tolerances.level_match_m` in Z.

Realised. A scene segment of f joins two consecutive scene points with
different plan positions, and for a `polygon` the last point to the first.
It is realised when E(f) holds, for an upright class (D4), a 3DFACE with
both points among its corners, and for any other class a POLYLINE in which
the two points are consecutive vertices (the closing segment of a closed
POLYLINE counts). A `point` feature is realised by a POINT in E(f) that
matches its scene point.

Faces over a segment. For a feature of an upright class, a face over a scene
segment is a 3DFACE of E(f) with four corners, two of them within
`tolerances.horizontal_m` in plan of each scene point of the segment. Of
each two, the lower corner is the foot and the higher corner the top.

Stage 2. `evaluator/checks/audit_model.rb` writes `evidence/model_audit.json`
(SketchUp version, length unit, CRS record, `Model#modified?`; loose root
geometry; tags, materials and definitions with use counts; the terrain
entities tagged `class_tags.terrain`; every group or component instance with
a `survey_source` dictionary; every other group or instance; for each its
kind, name, tag, definition, origin, attributes, SketchUp solid test and
geometry; expanded totals of faces, edges and component instances) and
`evidence/mesh/model.obj` (one object per feature and per terrain entity,
faces wound counter-clockwise seen from the front). The terrain triangles and
the features' vertices are also written as `evidence/model.json`, with E(f)
given by `survey_source` `feature_id`.

### D4. Classes, joins and the build log

| Class group | Classes |
|---|---|
| Feature | `building`, `wall`, `retaining_wall`, `fence`, `hedge`, `tree`, `road`, `kerb`, `paving`, `water`, `boundary`, `service`, `step`, `bank`, `draped` |
| Fixed-line | `building`, `road`, `paving`, `step`, `bank` |
| Upright | `wall`, `retaining_wall`, `fence`, `hedge` |
| Not extruded in stage 1 | `kerb`, `road`, `paving`, `step`, `bank`, `boundary`, `service`, `tree`, `draped` |
| Stitched | `building`, `road`, `paving`, `step`, `bank`, `retaining_wall` |
| Placed | `wall`, `kerb`, `fence`, `hedge`, `tree`, `service`, `draped`, and `boundary` (see Open questions) |
| Solid (stage 2) | `wall`, `retaining_wall` |

A scene feature claims the source entities in its `source.handles`. A source
entity is found when it is usable, a scene feature of its derived class
claims it, and E(f) of that feature is not empty.

The build log has no schema. The evaluator reads these keys and no others.
An absent key counts as false or zero.

| `build-log.json` key | Read by |
|---|---|
| `degraded` | G3 |
| `assumed_dimensions`: array of `<feature_id>:<dimension>` | T2 |
| in the entry of `stages` whose `stage` is `terrain`: `repair_points` | P13 |
| in the same entry: `interpolated_triangles`, `interpolated_area_m2` | L8 |
| `survey_review.decided`: array of `{decision, basis, handles}` | T8 |
| `survey_review.questions`: array of `{question, default, handles}` | T8 |
| in the entry of `stages` whose `stage` is `levels`: `not_ground`, `questions` | T8, reported only |
| `unclassified`: array of `{layer, count, reasons}`, where `reasons` maps each reason to a count | T9 |
| in the entry of `stages` whose `stage` is `heights`: `labels_used`, `labels_not_used`, `features_with_a_stated_height`, `features_with_an_assumed_height` | T9, reported only |

| Class | Dimension and its contract default |
|---|---|
| `wall`, `retaining_wall` | `height`: `defaults.wall_height_m`; `thickness`: `defaults.wall_thickness_m` |
| `fence` | `height`: `defaults.fence_height_m`; `thickness`: `defaults.fence_thickness_m` |
| `hedge` | `height`: `defaults.hedge_height_m`; `width`: `defaults.hedge_width_m` |
| `kerb` | `width`: `defaults.kerb_width_m` |
| `tree` | `height`: `defaults.tree_height_m`; `crown_diameter`: `defaults.tree_crown_diameter_m` |

The top of an upright feature comes from one of two places. A feature with
scene `geometry.tops` takes it from height labels (REQ-039, D10): the list
holds the level of the top at each of `geometry.points`, in the scene frame
and in the same order, and the feature has no `height` entry. A feature
without it takes the top from its `height` entry, above the foot.

Stage 2 joins a model feature to its scene feature and source entities
through its `survey_source` dictionary. Its keys are a proposal of this
file: `feature_id`, `handles`, `layer`, `class`, `rule`, and `dimensions`
(the scene feature's `dimensions` object as JSON text).

### D5. Terrain sampling and topology

`zT(x, y)` is the elevation of the model's terrain at a plan position: the
value of the plane of the terrain triangle whose plan projection contains
the point, boundary included within `tolerances.horizontal_m`. When several
triangles contain the point, the mean of their values is used. When none
does, the result is `outside`. `zT` is defined only when P6 passes.

The drape points of a plan path are its own vertices and every point where
it crosses a terrain edge in plan, each with its zT, in order along the
path.

A plan cluster of a feature is the set of vertices of E(f) within
`tolerances.horizontal_m` of each other in plan. Its base vertex is its
lowest vertex. A base segment joins two base vertices that are consecutive
corners of one entity.

A segment ab is matched in the terrain within d when the terrain has a chain
of edges from a terrain vertex within d of a to one within d of b, and every
vertex of the chain lies within d of segment ab. Distances are in 3D. The
terrain may divide the segment into several edges.

Topology. A terrain edge joins two corners of a terrain triangle. A boundary
edge belongs to exactly one triangle. Followed in the corner order of their
triangles, boundary edges form closed loops. Where several boundary edges
start at one vertex, the loop continues with the one in the same fan of
edge-sharing triangles around that vertex as the edge it arrived by. A loop
with a negative signed
plan area is a hole; any other loop is an outer loop. A boundary edge of an
outer loop is an outer edge, unless both its ends lie within
`tolerances.horizontal_m` of the trace of one building outline. A triangle
is long when one of its sides is longer in plan than g =
`terrain.max_level_gap_m`. A long triangle is open when it has an outer
edge, or shares an edge with an open long triangle. Where the contract has
no `terrain.max_level_gap_m`, every criterion whose Method uses g is
`unknown` with cause `undecidable`.

The survey's own gap model gives figures that are reported and never decide.
It is the Delaunay triangulation of the plan positions of P2's deciding
set, computed about their median position, with long and open defined as
above and the hull edges as outer edges. Its gap region is the union of its
long triangles that are not open. Its surveyed region is the union of all
its triangles that are not open.

### D6. Result records and common rules

Every check writes one file of the form `{script, command, spec_version,
stage, results, details}`. `results` has one record per criterion the script
decides: `id`, `status`, `measured`, `threshold`, `affected`, `feedback`, and
for `unknown` a `reason_unknown` sentence and an `unknown_cause`. `details`
holds, per criterion, the full lists behind the record.

- `measured` holds every count and statistic the Method names, under the
  name the Method writes in code style, in total, `by_class` and `by_object`,
  with the sample size `n` beside every statistic.
- An object is named `<class>:<feature_id>`, `handle:<handle>`,
  `entity:<i>` (a drawing entity) or `triangle:<i>`.
- `pass` or `fail` needs the evidence file to exist.
- `not_applicable` is used only as a criterion's "Not applicable when" says.
- An object a Method leaves out by rule is not an object that could not be
  measured. When some objects could not be measured: `fail` if a measured
  object fails; otherwise `unknown`.
- A threshold is compared exactly as written. A value that misses it by any
  amount fails.

Common unknowns. Every criterion is `unknown` in these cases, with this
cause; "Unknown when" lists only what a criterion adds.

| Case | `unknown_cause` |
|---|---|
| `scene.json`, `build-log.json` or the delivered model is missing or unusable when the Method reads it | `builder-input` |
| The contract, the survey file, the layer map, the tree schedule or `holdout.json` is missing or unreadable when the Method reads it | `undecidable` |
| The Method uses the survey index and the drawing unit is undetermined or the input is a PDF | `undecidable` |
| The Method uses a level or dimension read from text or attributes and the written unit is undetermined | `undecidable` |
| The Method reads an optional contract field that it cannot do without and the contract lacks it | `undecidable` |
| A script, a converter, SketchUp or a tool the Method names cannot run, or the evidence file is absent | `evaluator-environment` |
| A criterion the Method depends on did not pass | `builder-input` when that criterion failed; otherwise that criterion's cause |

### D7. Marks on lines

R is the contract's `survey.line_level_reach_m`. Where a contract written
before the field existed lacks it, R is `tolerances.horizontal_m`: only a
level lying on the line marks it.

A level marks a source line when its plan distance to the line's trace is at
most R. The foot of the mark is the nearest point of the trace, and its
chainage is the distance along the trace from the first trace point. Marks
on one line are ordered by chainage. Unless a Method says otherwise, the
levels that mark are the ground levels of kind `spot`.

### D8. Levels a label names

A naming label is a TEXT or MTEXT of derived class `note` whose content
matches
`^\s*([A-Za-z][A-Za-z ./-]*[A-Za-z])\s*=\s*([-+]?[0-9]+(\.[0-9]+)?)\s*m?\s*$`:
a name of two letters or more, `=`, and a number. Its value is the number
multiplied by the written-unit factor (D1). Its allowance is the contract's
`survey.level_label_match_m`. Where a contract written before the field
existed lacks it, the allowance is one unit of the last decimal place the
number is written with, multiplied by the same factor, plus
`tolerances.level_match_m`.

A ground level of kind `spot` is named when a naming label exists whose
value differs from the level by no more than its allowance, and whose
insertion point lies within the contract's `survey.level_label_reach_m` of
the level in plan. Where a contract written before the field existed lacks
it, the
distance test is replaced by this one: no other ground level of kind `spot`
within the allowance of the label's value is nearer in plan to the label's
insertion point.

The evaluator does not judge what the name means.

### D9. Off-site entities

The local origin is scene `origin_offset`, in the survey frame. The points
of a model-space entity are its trace points, its corners and its insertion
or location point, as the survey index holds them. d is the largest plan
distance from the local origin to one of its points, L is
`intake.max_origin_distance_m` and t is `tolerances.horizontal_m`.

- The entity is far when d is above L + t. It must be listed in scene
  `off_site`.
- The entity is near when d is at most L − t. It must not be listed.
- Any other entity, and an entity with no point in the survey index, is
  undecided: the evaluator accepts it listed or not listed.

An entity is off site when it is far, or is undecided and listed in scene
`off_site`. A level is off site when the entity that carries its handle is.
When G2 does not pass, the local origin cannot be relied on: no entity is
off site, and G6 is `unknown`.

### D10. Height labels and runs

H is the contract's `survey.height_label_reach_m` and X its
`survey.height_label_max_m`. Both are optional. Where the contract lacks
one, a criterion whose Method uses it is `unknown` with cause `undecidable`,
unless the criterion is not applicable.

Reading. For every TEXT and MTEXT of model space, c is its content, an MTEXT
as plain text, without white space at either end. The patterns are searched
in c without regard to case, and NUM stands for `[0-9]+(?:\.[0-9]+)?`. The
first rule that fits gives the `reading`:

1. c matches `^\s*([A-Za-z][A-Za-z ./-]*?)\s*=\s*[-+]?[0-9]` and the name,
   upper-cased, is not `H`, `HT`, `HGT` or `HEIGHT`: `none`. The text names
   the level of something else.
2. c holds `(?<![0-9.])(NUM)\s*m?\s*h(?:igh)?\b`, or failing that
   `\b(?:h|ht|hgt|height)\s*[=:]?\s*(NUM)`: `height`, a height above the
   ground. The number is that of the first match.
3. c holds `(?<![0-9.])(NUM)\s*m(?![a-z])`: `unclear` when c also holds
   `ø`, `/` or one of the whole words dia, diameter, wide, width, deep,
   depth, girth, spread, span, long, length; otherwise `metres`, a height or
   the level of a top. REQ-039 does not say whether a number in metres
   beside a word of another measure states a height, so no criterion fails
   an `unclear` text for being used or for being left out.
4. Anything else, a bare number included: `none`.

A height text is a text whose reading is not `none`. Its value v is the
number multiplied by the written-unit factor (D1). It says hedge when c
holds `hedge`, in any case. The texts of the build are the height texts
whose derived class is not `ignore` and that are not off site (D9).

Position. N is the text's insertion point, together with the alignment point
of a TEXT that has one and is not left-aligned on its baseline. W is its
written length: for a TEXT the number of characters of c multiplied by the
text height and the width factor, in metres; for an MTEXT zero. B is N
together with the segment of length W that starts at the insertion point
and runs in the direction of the text's rotation. `height_texts` in the
survey index holds `{handle, layer, derived_class, content, reading, number,
value, hedge, insert, align, rotation, written_length}` for each height
text.

Lines. The eligible lines of a height text are the usable entities (D2)
that are not off site and whose derived class is `hedge` when the text says
hedge, and `wall`, `retaining_wall` or `fence` when it does not. d(e) is the
smallest plan distance from B to the trace of e, and d* is the smallest d(e)
over the eligible lines. The text is beside a line when a point of N lies
within H of the trace of an eligible line. It is apart when it has no
eligible line or d* is above H + W. Between the two the evaluator does not
decide. W is slack: REQ-039 does not say from which point of a text its
distance is taken, and the pipeline estimates the length of a text in its
own way.

Foot level. zB(f, p) is the Z of the foot of feature f at plan position p:
the Z of the base vertex (D5) of E(f) within `tolerances.horizontal_m` of p
in plan; where there is none, the Z interpolated along the base segment
within that distance of p; otherwise it has no value.

Settling. settle(reading, v, g) says what the number is when the foot of
the line is at level g. For `height`: `height` when 0 < v ≤ X, otherwise
nothing. For `metres` and `unclear`, with a true when 0 < v ≤ X and l true
when g has a value and 0 < v − g ≤ X: `top_level` when l and not a; `height`
when a and not l; otherwise nothing, because the number is neither or could
be both.

Marks. A mark is an entry of scene `height_marks` on a feature f, with its
`point` P moved to the survey frame. It is valid when all of these hold:

1. f has an upright class. `handle` names a text of the build, is in f's
   `source.handles` and is named by no other mark. `layer` is that text's
   layer.
2. f's class is `hedge` when the text says hedge, and another upright class
   when it does not.
3. `value` is within `tolerances.dimension_m` of v.
4. settle(reading, v, zB(f, P)) is the mark's `kind`.
5. The text is not apart, and the plan distance from P to B is at most
   d* + W + `tolerances.horizontal_m`. This keeps P to the nearest eligible
   line and to its nearest point, within the slack.

Runs. The lines of a class are the usable entities of one upright class
that are not off site. The ends of a line are its first and last trace
point; a line with a closed trace has both at its first trace point. Ends
lie in one group when they are within `tolerances.horizontal_m` of each
other in plan, directly or through other ends of the group. Two lines are
joined at a group that holds exactly two ends, one of each line. A run is a
set of lines connected by joins, walked from line to line through the
joins; a line with no join is a run alone. A run is closed when it is one
line with a closed trace or when the walk returns to its first line. The
features of a run are the scene features of its class that claim its lines,
and its marks are the marks on them. The chainage s of a plan position on a
line of the run is the plan length of the traces walked before that line,
plus the chainage (D7) of the foot of the position on the line's trace,
counted from the end where the walk enters the line. An open run is walked
from either free end and a closed run from any end; no result depends on
which.

## Criteria

IDs are grouped by category: G intake, C completeness, P positional accuracy,
L logical consistency, T thematic accuracy, M budget, X process, V visual.
IDs are never renumbered.

`Stage` lists the job stages on which a criterion is run ("Gate logic", rule
1). It is never wider than the stage tags of the requirements cited. Unless
a Method says otherwise it is written for stage 1 and is measured on
`evidence/model.json`. On a stage 2 job the same quantities are measured on
the audit's geometry (D3), with a tag in place of a drawing layer. A
sentence that starts "Stage 2:" adds what differs.

"Contract fields" lists what a criterion's own Method reads. Fields read
through a shared definition are listed here once: `stage` (D0);
`intake.max_origin_distance_m` (D9); `survey.drawing_units` and `survey.written_units` (D1); `survey.file`,
`classification.layer_map` and `survey.contours_use` (D2);
`tolerances.horizontal_m` and `tolerances.level_match_m` (D2, D3, D5).

### G1 — Intake record matches the survey

- **Requirements:** REQ-002, REQ-003, REQ-069
- **Stage:** 1, 2
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** Seven conditions. (1) `scene.json` validates against
  `contracts/schemas/scene.schema.json`. (2) The SHA-256 of the survey file
  equals scene `source.sha256`. (3) Scene `job_id` equals the contract's
  `job_id`. (4) Scene `source.drawing_units` names the drawing unit of D1.
  (5) Scene `source.written_units` names the written unit of D1. (6) The set
  `encodings` of D2 is not empty and contains scene
  `source.elevation_encoding`; an empty set means the model was built from a
  survey with no recoverable level. (7) When `survey.vertical_datum` is not
  null, scene `source.vertical_datum` equals it.
- **Threshold:** 100% of the conditions hold.
- **Basis:** Design proposal, no published anchor. The order of encodings
  follows the research report's intake section.
- **Contract fields:** `job_id`, `survey.file`, `survey.drawing_units`,
  `survey.written_units`, `survey.vertical_datum`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** which conditions failed; for (4) and (5) both
  units; for (6) the encodings found, the one stated, and the count of level
  entities with no level, by layer; for (7) both datum strings. Likely
  causes: stale scene file, wrong unit, levels lost on export.

### G2 — Local origin and stored offset

- **Requirements:** REQ-004
- **Stage:** 1
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** `survey_reach` is the largest plan distance from the survey
  origin to a trace point or corner of an entity whose derived class is not
  `ignore`. (1) `scene_extent`: the largest plan distance from the scene
  origin to a scene terrain vertex; counted only when `survey_reach` exceeds
  `intake.max_origin_distance_m`. (2) Anchor pairs: each ground level with
  the scene terrain vertex nearest to it in plan, after `origin_offset` is
  added to the vertex. `residual_xy` is the length of the component-wise
  median of level position minus vertex position. (3) `residual_z` is the
  absolute median of level minus vertex Z over the pairs whose own plan
  distance is within `tolerances.horizontal_m`.
- **Threshold:** `scene_extent` ≤ `intake.max_origin_distance_m` when the
  survey exceeds it; `residual_xy` ≤ `tolerances.horizontal_m`; `residual_z`
  ≤ `tolerances.terrain_fit_m`.
- **Basis:** The distance is a contract placeholder; no vendor figure
  exists. The residual tolerance is anchored to the val3dity snap tolerance.
- **Contract fields:** `intake.max_origin_distance_m`,
  `tolerances.horizontal_m`, `tolerances.terrain_fit_m`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** there is no anchor pair (`undecidable`).
- **Feedback must state:** `survey_reach`, `scene_extent`, the scene offset,
  the median residual vector, `residual_z` and the number of pairs. Likely
  causes: scene left at survey coordinates, offset applied twice or with the
  wrong sign, unit factor applied to the offset, origin taken from a stray
  entity instead of the levels.

### G3 — Degraded input is declared

- **Requirements:** REQ-005
- **Stage:** 1
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) Scene `source.degraded` is true when the survey file has
  the extension `.pdf`, and absent or false otherwise. (2) When the
  extension is `.pdf`, `intake.accept_degraded_pdf` is true. (3) The build
  log's `degraded` value equals the scene's. For a PDF input every criterion
  that uses the survey index is `unknown`.
- **Threshold:** 100% of the conditions hold.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `survey.file`, `intake.accept_degraded_pdf`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the file extension, the three values compared,
  and which condition failed.

### G4 — Contour elevations follow the declared interval

- **Requirements:** REQ-025
- **Stage:** 1
- **Category:** intake
- **Severity:** major
- **Decided by:** code
- **Method:** For each contour entity with a level e, r = e modulo
  `survey.contour_interval_m`. The contour is off-interval when the smaller
  of r and (interval − r) exceeds `tolerances.level_match_m`, and mixed when
  its vertex levels differ by more than `tolerances.level_match_m`. A contour
  is used when its handle is in scene `terrain.inputs.contours` or
  `terrain.check_contours`. `used_unreported`: off-interval or mixed
  contours that are used, plus contours in `contours_conflicting_labels` or
  `contours_without_level` (D2) that are used. An entry of scene
  `excluded_outliers` is confirmed when its handle is an off-interval or
  mixed contour, or is in one of those two lists. `unconfirmed_exclusions`
  counts the contour entries that are not confirmed; it is reported and does
  not decide. P2 and P9 leave out only confirmed contours.
- **Threshold:** `used_unreported` = 0, with `tolerances.level_match_m` as
  the interval test.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `survey.contour_interval_m`,
  `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** the survey has no contour entity and the scene
  lists no excluded outlier.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each off-interval, mixed, conflicting or
  unlabelled contour by handle and layer, with its level, the nearest
  interval multiple, and whether it was used or excluded; each unconfirmed
  exclusion with the builder's reason and the words "not confirmed by the
  interval test; a person must accept it".

### G5 — Written values are read in the written unit

- **Requirements:** REQ-006
- **Stage:** 1
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** fw is the written-unit factor (D1). (1) The written unit is
  determined; when the drawing unit is determined and the written unit is
  not, the build should have stopped and this condition fails. (2)
  `level_scale_residual`: over the ground levels with encoding
  `block-attribute` or `text` that have a model terrain vertex within
  `tolerances.horizontal_m` in plan, the median of the absolute difference
  between that vertex's Z and the level (the written number × fw). Not
  counted when there is no such level. (3) `dimension_unit_errors`: the
  `measured` entries of scene feature `dimensions` whose source handle names
  a TEXT, MTEXT or INSERT, where no number n in its text or attribute values
  gives |n × fw − value| ≤ `tolerances.dimension_m`, and some number does
  with the factor of another unit of D1. `stem_diameter` entries are left
  out.
- **Threshold:** written unit determined; `level_scale_residual` ≤
  `tolerances.terrain_fit_m`; `dimension_unit_errors` = 0, at
  `tolerances.dimension_m`.
- **Basis:** Design proposal, no published anchor. Owner decision D-02.
- **Contract fields:** `survey.written_units`, `survey.drawing_units`,
  `tolerances.terrain_fit_m`, `tolerances.dimension_m`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** the drawing unit is undetermined (`undecidable`).
- **Feedback must state:** the drawing unit and the written unit; which
  condition failed; n and the residual for (2), with the unit factor that
  would make it fit; each entry of (3) by feature ID, with the written
  number and the unit that fits. Likely causes: one factor applied to
  geometry and to written values, `survey.written_units` not set for a
  drawing that is not in metres.

### G6 — Entities far from the site are left out and listed

- **Requirements:** REQ-007
- **Stage:** 1
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** Five counts, with far, near and off site as D9 defines them,
  whatever the entity's layer or derived class. `not_listed`: far entities
  whose handle is in no `handles` list of scene `off_site`. `wrongly_listed`:
  handles in scene `off_site` that are near entities, or are not in the
  survey index. `no_reason`: handles in an `off_site` entry whose `reason`
  is empty. `used_off_site`: off-site entities whose handle is in a scene
  feature's `source.handles`, in `terrain.inputs`, in
  `terrain.check_contours`, in a `source_handles` list of
  `terrain.breaklines`, or in `top_levels`. `model_beyond_limit`: drawing
  entities of D3, terrain triangles included, with a vertex whose plan
  distance from the local origin is above L + t. The file for SketchUp is
  measured by `dae_extent` in L9. Report, without deciding: the off-site
  entities by layer and derived class, with the largest d and where it is
  (`off_site_by_layer`, `farthest`); the undecided entities that are listed
  (`undecided_listed`); and the number of far entities of derived class
  `ignore`.
- **Threshold:** `not_listed`, `wrongly_listed`, `no_reason`,
  `used_off_site` and `model_beyond_limit` = 0, at
  `intake.max_origin_distance_m` and `tolerances.horizontal_m`.
- **Basis:** The distance is a contract placeholder; no vendor figure
  exists. The rule comes from the first graded round, where three entities
  hundreds of kilometres from the site were drawn.
- **Contract fields:** `intake.max_origin_distance_m`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** G2 does not pass.
- **Feedback must state:** L and the local origin; the five counts; each
  offending entity by handle, layer, type, derived class, d and the survey
  coordinates of its farthest point; for `used_off_site` the scene list that
  holds the handle; for `model_beyond_limit` the drawing entities by index
  and layer. Likely causes: distance measured from the survey origin
  instead of the local origin, only draped or only classified layers
  tested, entity left out of the drawing and not listed, a whole layer
  listed because one of its entities is far.

### C1 — Omission: every usable source entity of a feature class is in the model

- **Requirements:** REQ-037, REQ-036
- **Stage:** 1, 2
- **Category:** completeness
- **Severity:** blocker
- **Decided by:** code
- **Method:** For each feature class k (D4), the expected set is every
  usable entity (D2) whose derived class is k and that is not off site
  (D9). An entity is found as D4
  says. The share for k is found ÷ expected. Each missing entity is labelled
  `not_claimed` (no feature of class k claims it) or `not_drawn` (E(f) is
  empty). Reported without deciding: `unresolved` entities that a feature
  claims (`heuristic_claims`, by class), and entities of a feature class
  that are not usable (`unusable`, by layer and type; C3 accounts for them),
  and the usable entities of a feature class that are off site (`off_site`,
  by class; G6 decides whether they are rightly left out).
  The verdict's `per_class` takes `expected` and `found` from this check.
  Stage 2: an entity is found when a model feature's `survey_source` has
  class k and lists its handle.
- **Threshold:** share = 100% for every feature class with an expected
  entity.
- **Basis:** Design proposal, no published anchor. Per-class reporting
  follows Biljecki et al. 2016: a total hides concentrated failures.
- **Contract fields:** `classification.layer_map`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Not applicable when:** no usable entity in the survey has a feature
  class.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** per class, expected and found; each missing
  entity by handle, layer, type, label and survey coordinates of its first
  trace point; and the ID and class of a feature of another class that
  claims it. Likely causes: entity dropped in conditioning, built under a
  class other than the confirmed one, feature in the scene file and not
  written to the drawing.

### C2 — Commission: nothing in the model without a source

- **Requirements:** REQ-037
- **Stage:** 1, 2
- **Category:** completeness
- **Severity:** blocker
- **Decided by:** code
- **Method:** Five counts. `no_feature`: entities with a layer class other
  than `terrain` that belong to no scene feature and match no scene
  `top_levels` point, on a layer that is not named in `context_entities`
  (exact match). `no_source`: scene features with a non-empty E(f) none of
  whose handles is in the survey index, and matched top-level points whose
  handle is not a level of role `top`. `wrong_source`: scene features with a
  non-empty E(f) that claim a handle whose derived class is not the
  feature's class, `note` or `unresolved`; a handle that one of the feature's
  own `height_marks` names is left out here, because a height label may be
  on any layer and T9 judges it. `double_claims`: for each handle
  claimed by more than one feature, the claims beyond the first.
  `duplicates`: for each group of entities with the same type, layer and
  matching vertices, the number in the group beyond the number of features
  in its `belongs_to`. Stage 2: `no_feature` counts groups and instances
  with geometry and no `survey_source`, whose name is not in
  `context_entities`, and loose edges and faces at the model root.
- **Threshold:** every count = 0.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `context_entities`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the five counts; each offending entity by index,
  type, layer and survey coordinates of its first vertex; each offending
  feature by ID, with the handle and its derived class; for
  `double_claims` the handle and every feature that claims it. Likely
  causes: feature built twice, helper geometry left in, an ignored layer
  modelled, context object not declared.

### C3 — Unclassified source entities are accounted for

- **Requirements:** REQ-010, REQ-012, REQ-014, REQ-007
- **Stage:** 1
- **Category:** completeness
- **Severity:** major
- **Decided by:** code
- **Method:** A handle is accounted for when it is in one of these scene
  lists: the `source.handles` of a feature; `terrain.inputs`;
  `terrain.check_contours`; a `source_handles` list of `terrain.breaklines`;
  `withheld_levels`; `excluded_outliers`; `top_levels` (`handle` and
  `text_handle`); a `handles` list of `not_modelled`; a `handles` list of
  `off_site`; a `handles` list of
  `unclassified`. `unaccounted`: model-space entities whose derived class is
  not `ignore` and that are not accounted for. `listed_twice`: handles in
  `unclassified` that are also in another list. `miscounted`: `unclassified`,
  `not_modelled` and `off_site` entries whose `count` differs from the length of
  `handles`, or whose `layer` is not the layer of every handle.
  `wrongly_unclassified`: handles in `unclassified` whose derived class is
  `ignore`, or is `draped` with a usable type. `wrongly_set_aside`: handles
  in `not_modelled` whose derived class is not `note`. Off-site entities (D9) count in neither U nor N: U is the number of
  entities that are not off site and are in `unclassified` or in
  `unaccounted`, and N is the number of model-space entities that are not
  off site (`off_site_entities` reports how many are). `share` is U ÷ N. Reported: the entities of derived
  class `ignore`, by layer. The text of a height label (D10) is accounted
  for like any other entity: in the `source.handles` of the feature whose
  `height_marks` names it, or in `unclassified` when it is not used, where
  it counts in U. T9 judges which of the two is right.
- **Threshold:** `unaccounted` = 0; `listed_twice` = 0; `miscounted` = 0;
  `wrongly_unclassified` = 0; `wrongly_set_aside` = 0; `share` ≤
  `classification.max_unclassified_share`.
- **Basis:** The ceiling is a contract placeholder; no published figure
  exists.
- **Contract fields:** `classification.max_unclassified_share`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Not applicable when:** never
- **Unknown when:** N is zero (`undecidable`).
- **Feedback must state:** the five counts, U, N, the share and the
  ceiling; the offending entities by handle, layer and type; U by layer.
  Likely causes: layer missing from the confirmed map, entity dropped
  without being listed, draped or ignored entities counted as unclassified.

### P1 — Horizontal fidelity of features

- **Requirements:** REQ-031, REQ-032, REQ-033, REQ-036
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** t = `tolerances.horizontal_m`. For each found entity e,
  claimed by feature f, M is the plan geometry of E(f): the segments of its
  polylines, the edges of its faces and its points. Distances are plan
  distances. A marker is the entity that places a `point` feature: its
  claimed INSERT or POINT, or, when it claims none, its smallest claimed
  CIRCLE. Every other found entity is a line. (a) `corners_off`: corners of
  a line further than t from M; markers whose position (for a CIRCLE its
  centre) is further than t from every POINT of E(f). (b) `sag`: for each
  line with curve points, the largest distance from a curve point to M. (c)
  `vertices_off`: vertices of the entities of E(f) further than t from the
  traces of every usable entity f claims (for a `point` feature, from the
  marker position). A canopy circle claimed by a stage 1 `tree` feature is a
  line: REQ-033 has canopy outlines laid on the terrain. Stage 2: (c) allows
  t plus the feature's `thickness` or `width`, and a tree's marker is
  compared with the instance origin.
- **Threshold:** `corners_off` = 0 and `vertices_off` = 0 at
  `tolerances.horizontal_m`; every `sag` ≤ `tolerances.curve_chord_m`.
- **Basis:** Geometry is copied, not estimated; the horizontal default is
  anchored to the val3dity snap tolerance. The chord tolerance is a design
  value with no published anchor.
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.curve_chord_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** no source entity is found.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each failing feature by ID and class and each
  failing entity by handle; which of (a) to (c) failed; the largest distance
  or sag and the survey coordinates where it occurs; the common residual
  vector when every corner is shifted alike. Likely causes: feature moved or
  rotated, vertex dropped or merged, curve segmented too coarsely, canopy
  outline not drawn.

### P2 — Terrain fit at the levels used in the build

- **Requirements:** REQ-021, REQ-024
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The deciding set is every ground level (D2) except: the
  handles in `holdout.json` on a validation build; the contours G4 confirms
  as excluded; the off-site levels (D9), counted as `off_site`; on a stage 1
  job, the levels listed as
  `confirmed_not_ground` in `evidence/review.json` (T8), and no other level
  the builder left out, and none when that file is absent; and levels inside
  a building outline, further than
  `tolerances.horizontal_m` from its boundary (`inside_buildings`), where
  REQ-029 has the terrain cut away. The residual of a level is zT at its
  plan position minus the level. The tolerance is `tolerances.terrain_fit_m`
  when scene `terrain.decimated` is absent or false and
  `tolerances.terrain_decimation_m` when it is true. A level whose zT is
  `outside` is excused (`beyond_terrain`) when no two other levels of the
  deciding set lie within g = `terrain.max_level_gap_m` of it and of each
  other in plan: every triangle on it would be longer than REQ-027 allows.
  Otherwise it is a violation (`outside_mesh`). Report n, the largest
  absolute residual and the root mean square, in total, by kind and by
  source layer, labelled "fit". These figures show that the mesh honours the
  survey. They are not accuracy figures.
- **Threshold:** every absolute residual ≤ `tolerances.terrain_fit_m`
  (undecimated) or ≤ `tolerances.terrain_decimation_m` (decimated);
  `outside_mesh` = 0, with `terrain.max_level_gap_m` as the excuse test.
- **Basis:** The undecimated value is a copy tolerance anchored to the
  val3dity snap tolerance. The decimated value follows the RICS rule that a
  point interpolated from a terrain model stays within twice the height
  band; reading that as a decimation limit is a design proposal. The excuse
  rule is a design proposal, no published anchor.
- **Contract fields:** `tolerances.terrain_fit_m`,
  `tolerances.terrain_decimation_m`, `terrain.max_level_gap_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** P6 does not pass; the deciding set is empty
  (`undecidable`); a level is outside the mesh and the contract has no
  `terrain.max_level_gap_m` (`undecidable`).
- **Feedback must state:** which tolerance applied; n; each violating level
  by handle, kind, layer, survey coordinates, survey level, mesh level and
  signed residual; whether the residuals share one sign and size or cluster
  in one area; the counts `beyond_terrain`, `inside_buildings` and `off_site`; for a
  violating level of encoding `text`, the nearest other level text on its
  layer whose value the mesh does match, with the words "the marker may be
  paired with another text". Likely causes: vertical offset or unit error,
  level left out, decimation beyond tolerance, mesh trimmed inside the
  surveyed area, two survey levels at one position.

### P3 — Terrain accuracy at withheld levels

- **Requirements:** REQ-023
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The checkpoints are the levels whose handles are in
  `holdout.json`; n is their number. `leak_count`: checkpoints with a
  terrain vertex within `tolerances.horizontal_m` in plan while no source
  vertex that is not withheld lies that close. The error of a checkpoint is
  zT at its plan position minus the level. RMSE is the root mean squared
  error; MAX the largest absolute error. The criterion fails when
  `leak_count` is above zero, a checkpoint is `outside` the mesh, MAX exceeds
  `tolerances.terrain_max_error_m`, or RMSE exceeds
  `tolerances.terrain_rmse_m`; otherwise it passes. When n is below
  `validation.min_checkpoints_for_claim` the same comparison decides, the
  row's `indicative` is true, and neither the verdict nor the evaluator's
  reply claims compliance with an accuracy standard. Always report n beside
  RMSE and MAX. When the criterion is not applicable the row still carries
  `measured.withheld_levels` = 0 and `measured.independent_accuracy_test`,
  which is `validation-round-<k>` when X4 passed in this round,
  `contour-check` when P9 passed or failed in this round, and `none`
  otherwise; and its `feedback` is the sentence for that value. For
  `none`: "No level was withheld from any build of this job and the contours
  were not used as a check. This verdict contains no independent test of
  terrain accuracy; P2 shows only that the terrain fits the levels it was
  built from." For `contour-check`: "No level was withheld from any build of
  this job. The only independent test of the terrain is the comparison with
  the contours in P9, which supports no claim of compliance with an accuracy
  standard." For a validation round: "Terrain accuracy was measured at
  withheld levels in round <k>; this build repeats that one with every
  level." The evaluator's reply repeats the sentence.
- **Threshold:** RMSE ≤ `tolerances.terrain_rmse_m`; MAX ≤
  `tolerances.terrain_max_error_m`; `leak_count` = 0; 0 checkpoints outside
  the mesh; indicative when n < `validation.min_checkpoints_for_claim`.
- **Basis:** RMSE of one third of the contour interval: Historic England
  2009 and ASPRS 1990 Class 1. Thirty independent checkpoints for a claim:
  ASPRS Positional Accuracy Standards, Edition 2. The hard maximum is a
  design proposal with no published anchor.
- **Contract fields:** `tolerances.terrain_rmse_m`,
  `tolerances.terrain_max_error_m`, `validation.min_checkpoints_for_claim`,
  `validation.holdout_fraction`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** the build kind is `delivery`, or
  `validation.holdout_fraction` is zero.
- **Unknown when:** n is zero (`undecidable`); P6 or X3 does not pass.
- **Feedback must state:** n, RMSE, MAX, both thresholds and whether the
  result is indicative; each checkpoint over the maximum by handle, survey
  coordinates and signed error; whether the large errors lie along a line or
  in one area; the handles of any leak. Likely causes: bank top and toe
  missing as fixed lines, flat triangles between contours, contour mis-joined
  across a label, withheld level used in the build.

### P4 — No flat triangles outside level areas

- **Requirements:** REQ-022
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** The slope of a terrain triangle is the length of the
  horizontal part of its normal divided by the absolute vertical part. A
  triangle is flat when its slope is at most the contract's
  `tolerances.flat_gradient`. A flat triangle lies in an area the survey declares level when
  one of its corners is within R (D7) in plan and
  `tolerances.level_match_m` in Z of a ground level of kind `spot` or
  `breakline_vertex`, or when its centroid is inside the trace of a usable
  `water` entity. `flat_unsupported` counts the other flat triangles. Scene
  `terrain.level_areas` does not excuse a triangle; report the flat
  triangles the scene declares level and this rule does not
  (`declared_only`). Report, without deciding, `within_level_match` (the
  triangles whose highest and lowest corner differ by no more than
  `tolerances.level_match_m`, the test of 0.2.0) and `pits` (interior
  terrain vertices lower than every vertex they share an edge with, with no
  ground level within `tolerances.horizontal_m` in plan).
- **Threshold:** `flat_unsupported` = 0, with slope ≤
  `tolerances.flat_gradient` as the test for flat.
- **Basis:** Gold and Dakowicz (ISPRS 2002): skeleton points remove all flat
  triangles from a contour TIN. The slope limit and the rule for a level
  area are design proposals, no published anchor.
- **Contract fields:** `tolerances.flat_gradient`,
  `survey.line_level_reach_m`, `tolerances.level_match_m`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** P6 does not pass; the contract has no
  `tolerances.flat_gradient` (`undecidable`).
- **Feedback must state:** the count and plan area; the flat triangles
  grouped by level, with the survey coordinates of each group's centre;
  `declared_only`. Likely causes: no skeleton or ridge and valley points,
  spot levels inside a closed contour not used, level area declared without
  survey support.

### P5 — Objects sit on the terrain

- **Requirements:** REQ-040, REQ-032, REQ-034
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** s = `tolerances.grounding_stitched_m`; p =
  `tolerances.grounding_placed_m`. For each scene feature other than `water`,
  take E(f), leaving out the faces of a `building`. The gap is Z minus zT:
  positive floats, negative is sunk. It is taken at every base vertex (D5)
  and at every drape point of every base segment, where Z is interpolated
  along the segment. A point whose zT is `outside` is not measured and is
  counted as `off_terrain`: REQ-027 keeps the terrain inside the surveyed
  ground, and a feature may run beyond it. Stitched classes (D4) other than
  `retaining_wall`: every absolute gap is at most s. `retaining_wall`: at
  every plan cluster, zT lies between the lowest vertex minus s and the
  highest vertex plus s, because one face is buried by design. Placed
  classes: every absolute gap is at most p. `ungrounded` counts the features
  with a violation. Whether a fixed line is a terrain edge is measured in
  P11; `water` in P8. Stage 2: a tree's gap is taken between the lowest
  world vertex of the instance and zT at its origin.
- **Threshold:** `ungrounded` = 0; stitched gaps ≤
  `tolerances.grounding_stitched_m`; placed gaps ≤
  `tolerances.grounding_placed_m`.
- **Basis:** Both numeric values are design proposals with no published
  anchor.
- **Contract fields:** `tolerances.grounding_stitched_m`,
  `tolerances.grounding_placed_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** the scene has no feature other than `water`.
- **Unknown when:** P6 does not pass.
- **Feedback must state:** each failing feature by ID and class; the rule
  that failed; the largest signed gap and the survey coordinates where it
  occurs; whether every base vertex has the same gap; `off_terrain` in total
  and by class, and the features with no measured point. Likely causes:
  feature placed before the terrain was finished, base joined straight
  between its end points across uneven ground, base set to one level on
  sloping ground.

### P6 — Terrain mesh integrity

- **Requirements:** REQ-020
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** Five conditions on the terrain of D3. (1) It holds at least
  one triangle, and `not_triangles` is empty. (2) No triangle has two
  corners within `tolerances.horizontal_m` of each other in plan
  (`degenerate`). (3) Every triangle's corners run counter-clockwise in
  plan, so its normal points up (`facing_down`). (4) Single value in Z: for
  every terrain vertex and triangle centroid, at most one triangle's plan
  projection contains the point further than `tolerances.horizontal_m` from
  that triangle's boundary (`covered_twice`). (5) No terrain vertex lies
  within `tolerances.horizontal_m` in plan of an edge of a triangle it is
  not a corner of, further than that from both ends of the edge
  (`hanging_vertices`). Every criterion that uses zT or the topology of D5
  depends on this one. Stage 2: (1) is that the audit's terrain list holds
  exactly one entity and every face is a triangle with no inner loop; (3)
  uses the front-face normal.
- **Threshold:** 100% of the conditions hold: at least 1 triangle and 0
  entities that are not triangles; `degenerate` = 0; `facing_down` = 0;
  `covered_twice` = 0 and `hanging_vertices` = 0, at
  `tolerances.horizontal_m`.
- **Basis:** The research report rates terrain shape as major; raising this
  part to blocker is a design proposal, no published anchor.
- **Contract fields:** `tolerances.horizontal_m`, `class_tags.terrain`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** which condition failed; the counts; for (1) the
  entities that are not triangles, by index, type and layer; for (2) to (5)
  the survey coordinates of each group of offending triangles or vertices.
  Likely causes: faces written clockwise, vertical faces at a retaining
  wall, overhang from mis-joined contours, a line split on one side only.

### P7 — Retaining walls appear in the terrain as a breakline on each face

- **Requirements:** REQ-031
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each `retaining_wall` feature, take the `hard` entries of
  scene `terrain.breaklines` whose `source_handles` share a handle with it.
  A breakline is realised when every segment between consecutive points,
  moved to the survey frame, is matched in the terrain within
  `tolerances.grounding_stitched_m` (D5). The wall passes when it has two
  realised breaklines that lie on opposite sides of the trace of the wall's
  usable entity and differ in Z by more than `tolerances.level_match_m` at a
  pair of nearest points. `walls_failing` counts the others.
- **Threshold:** `walls_failing` = 0, with
  `tolerances.grounding_stitched_m` for the match and
  `tolerances.level_match_m` for the level difference.
- **Basis:** Design proposal, no published anchor. A breakline on each face
  is an engineering inference in the research report, not a published
  method.
- **Contract fields:** `tolerances.grounding_stitched_m`,
  `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** the scene has no `retaining_wall` feature.
- **Unknown when:** P6 does not pass.
- **Feedback must state:** each failing wall by feature ID and handles; the
  breaklines declared and realised; the first unmatched segment in survey
  coordinates. Likely causes: wall line used as one soft breakline,
  breaklines lost in decimation, handles not recorded in the scene file.

### P8 — Water surfaces are level at the surveyed water level

- **Requirements:** REQ-035
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each found `water` entity, the surveyed water level is the
  one level its own geometry carries (encoding `3d-geometry` or
  `elevation-property`, every vertex equal within
  `tolerances.level_match_m`). An entity with no such level fails: the
  contract has no default water level. Every vertex of E(f) must be within
  `tolerances.level_match_m` of that level, and the feature's `water_level`
  entry, when present, must be `measured` and equal it. `water_failing`
  counts the entities that fail.
- **Threshold:** `water_failing` = 0, at `tolerances.level_match_m`.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** no `water` entity is found.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each failing feature by ID; the surveyed level
  or the words "the survey gives no water level"; the lowest and highest
  vertex level; the largest difference. Likely causes: outline draped on the
  terrain, level taken from a bank spot level, level assumed.

### P9 — Terrain agrees with the contours it was not built from

- **Requirements:** REQ-026
- **Stage:** 1
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** h is half of `survey.contour_interval_m`. C is the contour
  entities with a level (D2) that G4 does not find off-interval or mixed.
  (1) `contours_in_terrain`: terrain vertices within
  `tolerances.horizontal_m` in plan of the trace of a contour of C and
  within `tolerances.level_match_m` of its level, with no ground level
  within `tolerances.horizontal_m` in plan and not within that distance of
  the trace of a usable fixed-line entity; plus the handles in scene
  `terrain.inputs.contours`. (2) Take the drape points (D5) of each contour
  of C. Two consecutive drape points whose midpoint has a zT form a compared
  piece; the difference d = zT minus the contour's level is linear along it.
  `share_within` is the summed length of the parts of compared pieces where
  |d| ≤ h, divided by the summed length of compared pieces. `max_difference`
  is the largest |d| at a drape point, with its survey coordinates and the
  contour's handle. Report the number of contours compared, the compared
  length and its share of the whole contour length, the mean of d, and
  `share_within` by contour. The share is taken by length, which is the
  limit of evenly spaced comparison points, so it does not depend on a
  sampling step.
- **Threshold:** `share_within` ≥ `tolerances.contour_check_min_share`,
  with half of `survey.contour_interval_m` as the limit;
  `contours_in_terrain` = 0.
- **Basis:** "Within one half of the contour interval" is the rule the
  research report takes from Historic England 2009 and ASPRS 1990, applied
  here to contours instead of withheld levels. The share is a contract
  placeholder with no published anchor. Owner decision D-04.
- **Contract fields:** `survey.contours_use`, `survey.contour_interval_m`,
  `tolerances.contour_check_min_share`, `tolerances.level_match_m`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** `survey.contours_use` is absent or `build`; or C
  is empty.
- **Unknown when:** P6 does not pass; the contract has no
  `tolerances.contour_check_min_share` (`undecidable`); no compared piece
  exists (`undecidable`).
- **Feedback must state:** `share_within` and the threshold; h;
  `max_difference` with its position and contour; the compared length and
  its share of the whole; each contour whose own share is below the
  threshold, by handle and level, with its largest difference and where;
  whether the large differences share one sign or lie in one area; the
  vertices of (1) with their coordinates. Likely causes: levels that are not
  ground on a ground-level layer, ground interpolated across a gap, a
  contour levelled from the wrong label, a bank or step missing as a fixed
  line, contours used in a build that should only check against them.

### P10 — The terrain stops at the surveyed ground and fills enclosed gaps

- **Requirements:** REQ-027
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** On the topology of D5, with g = `terrain.max_level_gap_m`. (1)
  `open_long`: the open long triangles. They span a gap that opens onto the
  outer edge and should have been left out. (2) `unexplained_holes`: the
  holes with a vertex further than `tolerances.horizontal_m` from the trace
  of every building outline. They are gaps that surveyed ground shuts in and
  that were not interpolated across. Reported without deciding: the number
  and plan area of long triangles that are not open; P2's `beyond_terrain`;
  and, from the survey's own gap model (D5), the plan area of terrain
  triangles whose centroid lies outside its surveyed region
  (`area_outside_survey_model`).
- **Threshold:** `open_long` = 0, at `terrain.max_level_gap_m`;
  `unexplained_holes` = 0, at `tolerances.horizontal_m`.
- **Basis:** Design proposal, no published anchor. Owner decision D-23. The
  gap is a contract placeholder.
- **Contract fields:** `terrain.max_level_gap_m`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** P6 does not pass; the contract has no
  `terrain.max_level_gap_m` (`undecidable`).
- **Feedback must state:** g; both counts; each group of open long
  triangles with its longest side and the survey coordinates of its centre;
  each unexplained hole with its area and centre; the reported figures.
  Likely causes: the limit of the surveyed ground not applied or applied
  with another value than the contract's, enclosed gaps left open, a line
  beyond the levels stretching the terrain.

### P11 — Fixed lines are terrain edges at their surveyed levels

- **Requirements:** REQ-028, REQ-034
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each found entity of a fixed-line class (D4) with at least
  two marks (D7), take the POLYLINE entities of E(f) of the feature that
  claims it. (1) `marks_missed`: marks at whose foot those polylines have no
  point within `tolerances.horizontal_m` in plan, or have a Z, interpolated
  along the polyline, that differs from the mark's level by more than
  `tolerances.terrain_fit_m`. (2) `segments_not_edges`: polyline segments
  between the foot of the first and of the last mark along the trace (every
  segment, when the trace is closed) that are not matched in the terrain
  within `tolerances.grounding_stitched_m` (D5). A segment with a drape
  point whose zT is `outside` is not counted. Report per class the lines,
  the lines with marks, the marks, and the lines with one mark, which are
  not measured.
- **Threshold:** `marks_missed` = 0, at `tolerances.terrain_fit_m`;
  `segments_not_edges` = 0, at `tolerances.grounding_stitched_m`.
- **Basis:** Shared terrain edges follow the terrain-intersection method of
  Yan et al. (ISPRS Annals 2019). The tolerances and the reach of a mark are
  design proposals, no published anchor. Owner decisions D-08, D-12, D-14,
  D-16 and D-18.
- **Contract fields:** `survey.line_level_reach_m`,
  `tolerances.terrain_fit_m`, `tolerances.grounding_stitched_m`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** no found entity of a fixed-line class has two
  marks.
- **Unknown when:** P6 does not pass.
- **Feedback must state:** R and whether it comes from `survey.line_level_reach_m` or from the
  fallback of D7;
  each failing line by feature ID, class and handle; each missed mark by
  level handle, with the marked level, the line's level and the survey
  coordinates; the first unmatched segment in survey coordinates. Likely
  causes: line laid on the finished terrain instead of fixed in it, level
  beside the line not carried to it, line fixed only between marks that are
  close together.

### P12 — A building is its outline, with the terrain cut away and flat ground inside

- **Requirements:** REQ-029
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each found `building` entity, with its outline B and the
  feature f that claims it, four conditions. (1) No terrain triangle has its
  centroid inside B further than `tolerances.horizontal_m` from the
  boundary. (2) E(f) holds at least one 3DFACE; every corner of every
  3DFACE of E(f) is at one level L (highest minus lowest at most
  `tolerances.level_match_m`). A face at another level is a wall or roof of
  a solid. (3) L equals, within `tolerances.level_match_m`, one of two
  values: the lowest vertex Z of the POLYLINE entities of E(f); the lowest
  level that marks the outline (D7). (4) The scene's `terrain.cutouts`
  level for f and its `dimensions.pad_level` value, moved to the survey
  frame, equal L within `tolerances.level_match_m`. `buildings_failing`
  counts the entities that fail a condition. Stage 2: the faces are those of
  the model feature.
- **Threshold:** `buildings_failing` = 0, at `tolerances.level_match_m` and
  `tolerances.horizontal_m`.
- **Basis:** Design proposal, no published anchor. Owner decisions D-15 and
  D-17.
- **Contract fields:** `survey.line_level_reach_m`,
  `tolerances.level_match_m`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** no `building` entity is found.
- **Unknown when:** P6 does not pass.
- **Feedback must state:** each failing building by feature ID and handle;
  the conditions it fails; the number and area of terrain triangles left
  inside; L, the lowest outline vertex, the lowest mark and the scene's two
  values. Likely causes: terrain not cut, ground set to another level than
  the lowest, a solid built on the outline, ground faces not written.

### P13 — The terrain holds no vertex the survey does not call for

- **Requirements:** REQ-057, REQ-034
- **Stage:** 1, 2
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** Each terrain vertex takes the first class that fits, with t =
  `tolerances.horizontal_m` and distances in plan. `level`: within t of a
  ground level of P2's deciding set, of any kind. `fixed_line`: within t of
  the trace of a usable entity of a fixed-line class or of a `breakline`
  entity with a level; or within half the wall's thickness plus t of the
  trace of a usable `retaining_wall` entity, the thickness being the
  claiming feature's `dimensions.thickness` value, or
  `defaults.wall_thickness_m` when no feature claims it. `contour`, only
  when contours shape the terrain (`survey.contours_use` absent or `build`):
  within t of the trace of a contour with a level. `other`: every vertex
  left. The allowance is the build log's `repair_points` (D4) when contours
  shape the terrain, and zero otherwise. `unaccounted` is the number of
  `other` vertices beyond the allowance. Report the count of each class, the
  share of `other`, and `beside_walls`: the `other` vertices within half the
  thickness or width plus t of the trace of a usable `wall` or `kerb`
  entity.
- **Threshold:** `unaccounted` = 0, at `tolerances.horizontal_m`.
- **Basis:** Design proposal, no published anchor. Owner decision D-23.
- **Contract fields:** `tolerances.horizontal_m`, `survey.contours_use`,
  `defaults.wall_thickness_m`, `defaults.kerb_width_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the terrain's vertex and triangle counts; the
  count of each class; the allowance and where it comes from;
  `unaccounted`; `beside_walls`; the survey coordinates of each cluster of
  `other` vertices and the nearest source layer. Likely causes: wall or
  kerb faces put into the terrain, a draped layer stitched into the terrain,
  a line densified, a level the evaluator did not recover.

### L1 — Solids are closed and 2-manifold

- **Requirements:** REQ-053, REQ-031
- **Stage:** 2
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** For every feature of a solid class (D4). Route A passes when
  the SketchUp solid test in the audit is true. Route B passes when, for the
  feature's object in `evidence/mesh/model.obj`, trimesh reports
  `is_watertight` true and one body, and the val3dity report holds none of
  the codes 101, 102, 104, 302, 303, 305, 306, 401. val3dity runs with snap
  tolerance `tolerances.horizontal_m`, distance-to-plane tolerance
  `tolerances.planarity_m` and normal tolerance `tolerances.normals_deg`.
  The feature passes when both routes pass. The verdict's `per_class` takes
  `valid_solids` from this check.
- **Threshold:** 100% of solid-class features pass on both routes, with
  `tolerances.horizontal_m` as the snap tolerance.
- **Basis:** val3dity (Ledoux 2018), which validates ISO 19107 solids; the
  tolerances are its defaults, carried in the contract. Biljecki et al. 2016
  found invalid solids usually look correct on inspection.
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.planarity_m`,
  `tolerances.normals_deg`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Not applicable when:** the model has no feature of a solid class.
- **Unknown when:** the SketchUp version has no solid test
  (`evaluator-environment`).
- **Feedback must state:** each failing feature by ID, class and name; the
  result of each route; the val3dity codes; the number of open edges and the
  survey coordinates of the first. Likely causes: base or top face missing,
  vertices not merged at corners, stray internal face, two shells in one
  group.

### L2 — Solid faces point outward

- **Requirements:** REQ-053
- **Stage:** 2
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** For every solid-class feature that passes L1, on its object in
  `evidence/mesh/model.obj`: trimesh reports `is_winding_consistent` true
  and a signed volume above zero, and the val3dity report (tolerances as in
  L1) holds neither code 307 nor code 405. The number of reversed faces is
  the number whose winding trimesh changes when asked to make the object
  outward-facing. A feature that fails L1 is not measured.
- **Threshold:** 100% of measured solids pass; 0 reversed faces.
- **Basis:** val3dity codes 307 and 405 (Ledoux 2018).
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.planarity_m`,
  `tolerances.normals_deg`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Not applicable when:** the model has no feature of a solid class.
- **Unknown when:** a solid-class feature does not pass L1 and no measured
  feature fails.
- **Feedback must state:** each failing feature by ID; reversed faces out of
  the total; whether the whole solid is inside out or single faces are
  reversed, with the survey coordinates of one. Likely causes: face drawn on
  the ground plane, negative extrusion, faces not oriented after the build.

### L3 — Faces are planar

- **Requirements:** REQ-053
- **Stage:** 2
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** For every face in the audit. Route A: d is the largest
  distance from a loop vertex to the least-squares plane through the face's
  vertices; a is the largest angle between that plane's normal and the
  normal of a triangle of the face's triangulation. Route B: the val3dity
  report for the object (tolerances as in L1) holds neither code 203 nor
  code 204. A face passes when both routes pass.
- **Threshold:** 100% of faces: d ≤ `tolerances.planarity_m` and a ≤
  `tolerances.normals_deg`.
- **Basis:** val3dity defaults, carried in the contract. Non-planar polygons
  were the most common error in the audit by Biljecki et al. 2016.
- **Contract fields:** `tolerances.planarity_m`, `tolerances.normals_deg`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each object with a failing face, by feature ID;
  the number of failing faces; the largest d and a; the survey coordinates
  of the worst face. Likely causes: polygon drawn through terrain-projected
  vertices, vertices moved after the face was made.

### L4 — No intersecting or duplicated solids

- **Requirements:** REQ-041
- **Stage:** 2
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** For every unordered pair of solid-class features that both
  pass L1 and whose axis-aligned bounding boxes overlap, compute the boolean
  intersection I of their objects in `evidence/mesh/model.obj`. The overlap
  depth is 2 × volume(I) ÷ surface area(I), and zero when I is empty. The
  pair intersects when the depth exceeds `tolerances.solid_overlap_m`. It is
  labelled `duplicate` when every vertex of each solid lies within
  `tolerances.horizontal_m` of a vertex of the other. Solids that touch on a
  shared face do not intersect under this rule.
- **Threshold:** 0 pairs with an overlap depth above
  `tolerances.solid_overlap_m`.
- **Basis:** Design proposal, no published anchor. val3dity codes 501 and
  502 cover the same defect only for solids declared as one composite, which
  an OBJ file cannot express.
- **Contract fields:** `tolerances.solid_overlap_m`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Not applicable when:** the model has fewer than two features of a solid
  class.
- **Unknown when:** a solid-class feature does not pass L1 and no measured
  pair intersects; the boolean operation fails on a pair
  (`evaluator-environment`).
- **Feedback must state:** each intersecting pair by feature IDs and
  classes; the overlap volume and depth; the label `duplicate` where it
  applies; the survey coordinates of the overlap's centre. Likely causes:
  feature built twice, two walls run through each other, overlapping lines
  extruded separately.

### L5 — Model root and grouping

- **Requirements:** REQ-050, REQ-032
- **Stage:** 2
- **Category:** logical consistency
- **Severity:** major
- **Decided by:** code
- **Method:** Four counts from the audit. (1) Loose edges plus loose faces
  at the model root. (2) Scene feature IDs that match no model feature, or
  more than one. (3) Features and terrain entities with an empty name. (4)
  Features nested inside another feature.
- **Threshold:** every count = 0.
- **Basis:** Design proposal, no published anchor. Trimble's performance
  guidance recommends groups and components over loose geometry.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the four counts; for (1) the bounding box of the
  loose geometry in survey coordinates; for (2) the feature IDs and how many
  model entities each matched; for (3) and (4) the entity paths.

### L6 — Trees are instances of shared definitions

- **Requirements:** REQ-033, REQ-054
- **Stage:** 2
- **Category:** logical consistency
- **Severity:** major
- **Decided by:** code
- **Method:** (1) Count `tree` features whose entity kind is not component
  instance. (2) Count the distinct definitions used by `tree` features.
- **Threshold:** 0 tree features that are not component instances;
  distinct definitions ≤ `budgets.max_tree_definitions`.
- **Basis:** Trimble's performance guidance. The definition budget is a
  contract placeholder with no published anchor.
- **Contract fields:** `budgets.max_tree_definitions`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Not applicable when:** the model has no `tree` feature.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the number of tree features, the number that are
  groups, the number of distinct definitions and the budget; the definition
  names with their instance counts.

### L7 — The drawing lies over the survey and holds what the scene file holds

- **Requirements:** REQ-056
- **Stage:** 1
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** Five conditions. (1) Units: the drawing's `insunits` is the
  code of the drawing unit of D1 (1 in, 2 ft, 4 mm, 5 cm, 6 m). (2)
  Coordinates: pair each ground level with the drawing terrain vertex
  nearest to it in plan; `overlay_residual`, the length of the
  component-wise median of level position minus vertex position, is at most
  `tolerances.horizontal_m`. (3) Terrain: every scene triangle, with
  `origin_offset` added, has a drawing triangle whose three corners match
  its own (D3), and the reverse (`terrain_missing`, `terrain_extra`). (4)
  Features: every scene feature has every scene segment, or its point,
  realised (D3) (`features_not_drawn` for an empty E(f), `segments_missing`
  otherwise). (5) Nothing else: every entity with a layer class other than
  `terrain` belongs to a scene feature or matches a scene `top_levels`
  point, and every scene `top_levels` point has such an entity
  (`entities_without_feature`, `top_levels_missing`).
- **Threshold:** 100% of the conditions hold: `overlay_residual` ≤
  `tolerances.horizontal_m`; `terrain_missing`, `terrain_extra`,
  `features_not_drawn`, `segments_missing`, `entities_without_feature` and
  `top_levels_missing` = 0, at `tolerances.horizontal_m` and
  `tolerances.level_match_m`.
- **Basis:** Design proposal, no published anchor. The scene file is used
  to join the drawing to the survey, so the two must agree.
- **Contract fields:** `survey.drawing_units`, `tolerances.horizontal_m`,
  `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_drawing.py`
- **Evidence:** `evidence/drawing.json`
- **Not applicable when:** never
- **Unknown when:** condition (2) has no pair and the others hold
  (`undecidable`).
- **Feedback must state:** which conditions failed; both unit codes; the
  median residual vector and the number of pairs; each count; the features
  not drawn by ID and class; the entities without a feature by index, type
  and layer; the survey coordinates of the first triangle on each side.
  Likely causes: drawing written from another scene file, drawing left at
  the local origin, unit header not set, an entity type the reader does not
  support.

### L8 — Interpolated ground is marked as interpolated

- **Requirements:** REQ-042
- **Stage:** 1
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** Four counts. `long_unmarked`: long triangles (D5) that are not
  on `3D-TERRAIN-INTERPOLATED`. `scene_differs`: with triangles matched as
  in L7, the drawing triangles on that layer whose scene triangle is not in
  scene `terrain.interpolated_triangles`, plus the scene triangles listed
  there whose drawing triangle is not on that layer. `log_differs`: 1 when
  the build log's `interpolated_triangles` (D4) is not the number of drawing
  triangles on that layer, plus 1 when its `interpolated_area_m2` differs
  from their summed plan area by more than half a unit of the last decimal
  place the log writes. `foreign_entities`: entities on that layer that are
  not terrain triangles. Reported without deciding, from the survey's own
  gap model (D5): `unmarked_in_gap`, the triangles not on that layer whose
  centroid lies in its gap region, and `marked_outside_gap`, the triangles
  on that layer that are not long and whose centroid lies outside it.
- **Threshold:** `long_unmarked` = 0, at `terrain.max_level_gap_m`;
  `scene_differs`, `log_differs` and `foreign_entities` = 0.
- **Basis:** Design proposal, no published anchor. Owner decision D-23.
- **Contract fields:** `terrain.max_level_gap_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** P6 does not pass; the contract has no
  `terrain.max_level_gap_m` (`undecidable`).
- **Feedback must state:** the number and plan area of triangles on the
  interpolated layer, in the scene list and in the build log; the four
  counts; the survey coordinates of each group of long unmarked triangles;
  the two reported figures, with the words "by the evaluator's own model of
  the gaps; a person should look" when either is above zero. Likely causes:
  interpolated triangles written to the surveyed layer, scene list not
  updated after the terrain was cut, gap limit differing from the contract.

### L9 — The file for SketchUp holds what the drawing holds

- **Requirements:** REQ-058, REQ-042, REQ-007
- **Stage:** 1
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** The script reads `round-<n>/build/model.dae` as XML, without
  SketchUp, records its SHA-256 as `dae_sha256`, and compares it with the
  drawing of D3. A position of the file is moved to the survey frame by
  adding scene `origin_offset`; "match" is as in D3. A group is a `node` of
  the visual scene with one `instance_geometry`. Its name is the node's
  `name`, compared upper-cased. Its triangles and line segments are those of
  every `triangles` and `lines` element of that geometry. The material of a
  triangle is the `name` of the `material` that the `material` symbol of its
  element is bound to in the node. Matching is by existence: several drawing
  entities may match one element of the file. Eight conditions. (1) File: it
  exists and parses; the root element is `COLLADA` in the namespace
  `http://www.collada.org/2005/11/COLLADASchema`; the `scene` element
  instances a visual scene that exists; every `instance_geometry` names a
  geometry that exists; every index is below the number of positions of its
  geometry; no mesh holds a primitive element other than `triangles` and
  `lines` (`file_errors`). (2) Units and axes: the `unit` element of `asset`
  has `meter` equal to 1, `up_axis` is `Z_UP`, and no node holds a `matrix`,
  `translate`, `rotate` or `scale` element (`frame_errors`). (3) Local
  coordinates: `dae_extent` is the largest plan distance from the origin to
  a position of the file as written. `offset_residual` pairs each position
  of the group `3D-TERRAIN`, moved to the survey frame, with the drawing
  terrain vertex nearest to it in plan, and is the length of the
  component-wise median of position minus vertex in X, Y and Z. It shows
  that scene `origin_offset` is the offset back to survey coordinates. (4)
  Groups: there is exactly one group named `3D-TERRAIN` and exactly one for
  each drawing layer, other than the two terrain layers, that holds an
  entity, named as the layer; there is no other group (`groups_missing`,
  `groups_extra`). (5) Terrain: every drawing terrain triangle has a
  triangle in the group `3D-TERRAIN` whose corners match its own in the same
  cyclic order, and the reverse (`dae_terrain_missing`,
  `dae_terrain_extra`). (6) Interpolated ground: for each pair of (5), the
  material is `3D-TERRAIN-INTERPOLATED` when the drawing triangle is on that
  layer and `3D-TERRAIN` otherwise (`material_differs`). (7) Faces: each
  3DFACE on another layer has its triangles in the group of its layer: for
  three corners, one triangle whose corners match in the same cyclic order;
  for four corners a, b, c, d, the pair abc and acd or the pair abd and bcd
  (`faces_missing`). A triangle of such a group that no drawing face uses is
  counted in `faces_extra`. (8) Lines and points: each segment between
  consecutive vertices at different positions of a POLYLINE, with the
  closing segment of a closed one, has a line segment in the group of its
  layer whose two ends match its own, in either direction
  (`dae_segments_missing`). Each POINT has two line segments in the group of
  its layer whose midpoints match it (`points_missing`). A line segment of a
  group that is neither is counted in `segments_extra`.
- **Threshold:** 100% of the conditions hold: `file_errors` and
  `frame_errors` = 0; `dae_extent` ≤ `intake.max_origin_distance_m`;
  `offset_residual` ≤ `tolerances.horizontal_m`; `groups_missing`,
  `groups_extra`, `dae_terrain_missing`, `dae_terrain_extra`,
  `material_differs`, `faces_missing`, `faces_extra`,
  `dae_segments_missing`, `points_missing` and `segments_extra` = 0, at
  `tolerances.horizontal_m` and `tolerances.level_match_m`.
- **Basis:** Design proposal, no published anchor. Owner decision D-28.
  Reading the file stands in for opening it: that SketchUp opens it is not
  tested.
- **Contract fields:** `intake.max_origin_distance_m`,
  `tolerances.horizontal_m`, `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_dae.py`
- **Evidence:** `evidence/dae.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6). A missing `model.dae` is a
  `fail` of condition (1), not an `unknown`.
- **Feedback must state:** which conditions failed; for (1) and (2) each
  error with the element it is in; `dae_extent`, the scene offset, the
  median residual vector and the number of pairs; the groups missing and
  extra by name; each count by group; the survey coordinates of the first
  missing and the first extra item of each group. Likely causes: file
  written from another scene than the drawing, file left in survey
  coordinates, interpolated triangles under the terrain material, a layer
  left out of the file, `model.dae` not written this round.

### T1 — Tags match the confirmed class

- **Requirements:** REQ-051, REQ-036
- **Stage:** 2
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** Four counts. (1) Features whose tag is not the `class_tags`
  entry of their expected class. The expected class is the derived class
  shared by the feature's usable handles; when they disagree the feature is
  a mismatch; when none is usable, it is the `class` in `survey_source` and
  the feature is listed under `heuristic_class`. (2) Terrain entities whose
  tag is not `class_tags.terrain`. (3) Tags in the model that are not in
  `tags`, the built-in untagged layer excepted. (4) Purgeable items: tags
  with no entity, materials with no use, definitions with no instance.
- **Threshold:** every count = 0.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `class_tags`, `tags`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Not applicable when:** never
- **Unknown when:** a `class_tags` value is not in `tags` (`undecidable`).
- **Feedback must state:** the four counts; each mismatched feature by ID
  with its tag, expected class and expected tag; the extra tags; the
  purgeable items by kind.

### T2 — Dimensions and their provenance

- **Requirements:** REQ-031, REQ-032, REQ-033, REQ-038, REQ-039
- **Stage:** 1, 2
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** t = `tolerances.dimension_m`; fw and fd are the written-unit
  and drawing-unit factors (D1). For each scene feature and each entry of
  its `dimensions`, other than `pad_level` (P12) and `water_level` (P8): (a)
  Required entries exist: `wall`, `retaining_wall` and `fence` `thickness`;
  `hedge` `width`; `kerb` `width`; and for an upright feature `height`
  exactly when it has no `geometry.tops` (D4). A `height` entry beside
  `geometry.tops` fails, and so does a `geometry.tops` list that does not
  hold one level for each of `geometry.points`. (b) An
  `assumed` entry has `source` `contract:defaults.<field>` naming its
  default in D4, and its value equals that default within t. An assumed
  entry with no default in D4 fails. (c) A `measured` entry has a `source`
  of `handle:<handle>` or `schedule:<row>:<column>`. The handle names a
  TEXT, MTEXT or INSERT whose text or attribute values hold a number n with
  |n × fw − value| ≤ t; or a CIRCLE whose diameter, or an LWPOLYLINE whose
  constant width, times fd equals the value within t. A schedule reference
  names a cell of the tree schedule holding the value within t. Otherwise
  the entry fails as "measured without a verifiable source".
  `stem_diameter` is not tested under (c). An entry of provenance `derived`
  fails. (d) The geometry realises the top of an upright feature: for each
  scene segment there is a face over it (D3) whose feet match (D3) the two
  scene points and whose tops are, for a feature without `geometry.tops`,
  above their feet by the height within t, and for a feature with
  `geometry.tops`, a match of the same two points at their `tops` levels.
  Scene points and levels are moved to the survey frame first. (e) The set
  of assumed entries equals the set in the build log's `assumed_dimensions`.
  (f) Stage 1: the face of (d) is on a layer whose `assumed` flag (D3) is
  true when the height is `assumed`, and false when it is `measured` or the
  feature has `geometry.tops`.
  `entries_failing` counts the entries that fail (a) to (f); what fails for
  a feature with `geometry.tops` is counted as its entry `top`. The
  verdict's `assumed_dimensions` lists every assumed entry as
  `<feature_id>:<dimension>=<value>` whatever the status. Stage 2: `tree`
  needs `height` and `crown_diameter`; (d) measures the Z extent of the
  feature in every plan cluster, for a feature with `geometry.tops` the
  highest vertex of the plan cluster at each scene point against that
  point's level, and of a tree its Z extent and largest plan width.
- **Threshold:** `entries_failing` = 0, at `tolerances.dimension_m`.
- **Basis:** Design proposal, no published anchor. The defaults are contract
  placeholders.
- **Contract fields:** `tolerances.dimension_m`, `tolerances.horizontal_m`,
  `defaults`, `survey.tree_schedule`, `survey.written_units`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** no scene feature has a class listed in D4's table
  of dimensions.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each failing entry by feature ID, class and
  dimension; its value, provenance and source; which of (a) to (f) failed;
  the contract default for (b); what was found at the source for (c); the
  height found for (d), or for a feature with `geometry.tops` the first
  segment that fails with the tops stated and the tops found; the layer for
  (f); and the number of assumed entries by class and dimension. Likely
  causes: default applied but marked measured, note read from the wrong
  text or in the wrong unit, height taken from the wrong ground level,
  assumed height written to the layer for measured heights, a top from
  labels written to the layer for assumed heights, a default height left
  beside `geometry.tops`.

### T3 — Source attributes on every feature

- **Requirements:** REQ-052
- **Stage:** 2
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each feature, `survey_source` (keys as in D4) satisfies
  six conditions. (1) `feature_id` equals the `id` of exactly one scene
  feature. (2) `handles` is not empty and every entry is in the survey
  index. (3) `layer` is the layer of the first handle. (4) `class` is a
  feature class and equals the scene feature's. (5) `rule` is not empty and
  equals the scene feature's `source.rule`. (6) `dimensions` parses and
  equals the scene feature's `dimensions`.
- **Threshold:** 100% of features satisfy every condition.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Not applicable when:** the model has no feature.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each failing feature by entity path and name; the
  conditions it fails; the value found and the value expected.

### T4 — Model units and coordinate reference

- **Requirements:** REQ-055
- **Stage:** 2
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** (1) The model's length unit equals `units`. (2) Counted only
  when `survey.crs_epsg` is not null: scene `crs_epsg` and the audit's CRS
  record both carry that code. (3) Counted only when `survey.base_point` is
  not null: the base point in the audit's CRS record equals it within
  `tolerances.horizontal_m` in plan and, when its elevation is not null,
  within `tolerances.level_match_m` in elevation.
- **Threshold:** 100% of the counted conditions hold, at
  `tolerances.horizontal_m` and `tolerances.level_match_m`.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `units`, `survey.crs_epsg`, `survey.base_point`,
  `tolerances.horizontal_m`, `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Not applicable when:** never
- **Unknown when:** condition (2) or (3) is counted and the SketchUp version
  exposes no CRS record (`evaluator-environment`).
- **Feedback must state:** the model's unit and the contract's; the EPSG
  code and base point in the contract, in the scene file and in the model.

### T5 — Level layers act only in their confirmed role

- **Requirements:** REQ-013, REQ-011
- **Stage:** 1
- **Category:** thematic accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The role of a level is its derived class under the confirmed
  layer map (D2), never its layer's name. (1) The layer map's `confirmed`
  key is true. (2) `undecided`: entities whose derived class is
  `level_layer`; the build should have stopped. (3) `top_in_terrain`: levels
  of role `top` with a terrain vertex within `tolerances.horizontal_m` in
  plan and `tolerances.level_match_m` in Z, and no ground level within
  `tolerances.horizontal_m` in plan. (4) `ignored_in_terrain`: the same for
  levels of role `ignored`. (5) `claimed_as_ground`: handles of levels of
  role `top` or `ignored` in scene `terrain.inputs.spot_levels`. Report the
  number of levels by layer and role.
- **Threshold:** condition (1) holds; `undecided`, `top_in_terrain`,
  `ignored_in_terrain` and `claimed_as_ground` = 0, at
  `tolerances.horizontal_m` and `tolerances.level_match_m`.
- **Basis:** Design proposal, no published anchor. Owner decisions D-05 and
  D-06.
- **Contract fields:** `classification.layer_map`, `tolerances.horizontal_m`,
  `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** which condition failed; the layers with no role;
  each level found in the terrain by handle, layer, role, level and survey
  coordinates. Likely causes: a layer taken for ground levels because of its
  name, coping levels built into the terrain, mapping not confirmed for this
  survey.

### T6 — Drawing layers follow class and treatment

- **Requirements:** REQ-056, REQ-014, REQ-036, REQ-033
- **Stage:** 1
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** Five counts over the entities of D3. `bad_prefix`: entities
  whose layer name does not begin `3D-`. `no_class`: entities on a layer
  with no layer class that is not named in `context_entities`.
  `wrong_layer`: entities with a layer class that belong to a scene feature
  and to none whose class is the layer class, so that one layer holds two
  classes.
  `extruded`: 3DFACE entities whose layer class is not extruded in stage 1
  (D4): draped layers, kerbs, boundaries, service covers and trees are
  linework or points. `unsupported`: entities that are not a 3DFACE, a
  POLYLINE or a POINT. Report the layers with their layer class, entity
  types and counts.
- **Threshold:** every count = 0.
- **Basis:** Design proposal, no published anchor. Owner decisions D-07 and
  D-20. The layer names `3D-<CLASS>` are this file's reading of REQ-056.
- **Contract fields:** `context_entities`
- **Script:** `evaluator/checks/check_drawing.py`
- **Evidence:** `evidence/drawing.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the five counts; each offending layer with its
  entity count and the class of the features on it; the first offending
  entity of each layer by index, type and survey coordinates. Likely causes:
  two classes written to one layer, a draped class extruded, a layer named
  outside the `3D-<CLASS>` rule.

### T7 — Tops of walls, fences and hedges run between the heights their labels state

- **Requirements:** REQ-039, REQ-032
- **Stage:** 1, 2
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** d = `tolerances.dimension_m`. A run (D10) is labelled when it
  has a valid mark. A run with a mark that is not valid is not measured; T9
  counts the mark. In a labelled run, mark i has the chainage s_i of its
  point, its value v_i, the foot level g_i = zB at its point, and the height
  h_i, which is v_i for kind `height` and v_i − g_i for kind `top_level`;
  the marks are taken in order of s. The expected top at chainage s over a
  foot at level z is: before the first mark, z + h of the first; after the
  last mark, z + h of the last; between two marks i and j, at the share
  r = (s − s_i) ÷ (s_j − s_i) of the way, v_i + r × (v_j − v_i) when both
  are `top_level` (a straight run of level) and z + h_i + r × (h_j − h_i)
  otherwise (a height that changes evenly). Two stretches have a wider
  rule, because REQ-039 does not settle them. On a closed run the marks
  divide the run into as many stretches as there are marks, and one of them
  holds the place where the run starts: in that one a top is as expected
  when it is z + h of the mark at either end of the stretch, and the
  stretch taken is the one that leaves the fewest segments off. Between two
  `top_level` marks whose straight run is no more than
  `tolerances.level_match_m` above the foot of a face over the stretch, the
  stretch is measured by the straight run and by the even height, and the
  rule that leaves fewer segments off counts; `level_runs_at_ground`
  reports these stretches. Six counts. (1) `marks_without_point`: valid
  marks for which no face over a segment (D3) of a feature of the run has a
  foot within `tolerances.horizontal_m` in plan of the mark's point. (2)
  `tops_missed`: valid marks that have such a foot and none whose top is
  within d of the stated top, which is v_i for `top_level` and the foot's Z
  plus v_i for `height`. (3) `tops_not_between`: scene segments of the
  features of a labelled run, whether or not the feature has
  `geometry.tops`, that have a face over them and none whose two tops are
  both within d of the expected top over its own feet; this covers the
  stretches before, between and after the marks. A segment with no face
  over it is not measured; L7 counts it. (4) `features_not_from_labels`:
  features of a labelled run with no `geometry.tops`. (5)
  `tops_without_label`: features with `geometry.tops` whose run has no
  mark. (6) `run_differs`: features with `geometry.tops` whose `height_run`
  is not their run. It is absent when the run has one feature; otherwise it
  holds the ids of exactly the features of the run, each next to a feature
  whose line is joined to its own. Whatever the status, `measured` carries
  the number of runs, of labelled runs and of valid marks, and the features
  of each upright class with `geometry.tops` and with an assumed height.
  When the criterion is not applicable its `feedback` is: "No height label
  was used in this model. The tops of walls, fences and hedges were not
  compared with the survey; T2 lists the features whose height is assumed
  and T9 the texts that state a height." Stage 2: the foot and the top over
  a scene point are the lowest and the highest vertex of the model feature
  in the plan cluster there.
- **Threshold:** `marks_without_point`, `tops_missed`, `tops_not_between`,
  `features_not_from_labels`, `tops_without_label` and `run_differs` = 0,
  at `tolerances.dimension_m`, `tolerances.horizontal_m` and
  `tolerances.level_match_m`.
- **Basis:** Design proposal, no published anchor. Owner decisions D-21,
  D-31, D-33 and D-34.
- **Contract fields:** `tolerances.dimension_m`, `tolerances.horizontal_m`,
  `tolerances.level_match_m`, `survey.height_label_reach_m`,
  `survey.height_label_max_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** no scene feature has `height_marks` or
  `geometry.tops`.
- **Unknown when:** a run is not measured because one of its marks is not
  valid, and no measured run fails (`builder-input`); the contract has no
  `survey.height_label_reach_m` or no `survey.height_label_max_m`, so that
  no mark can be found valid (`undecidable`).
- **Feedback must state:** the six counts; each failing run by its feature
  IDs and class; each of its marks by text handle, content, kind and value,
  with the foot level, the stated top, the top found and the survey
  coordinates; for (3) the first and the worst segment of each run, with
  chainage, the expected and the found top, and the rule that applied
  (before, between or after the marks; straight run or even height); for
  (6) the run as the scene gives it and as D10 finds it; the stretches
  measured under a wider rule. Likely causes: run built at one height above
  the ground, height run evenly where two levels of the top are stated, one
  line of a run left at the default height, the line given no point at the
  label, a level of the top read as a height.

### T8 — Levels the survey review left out are named by the drawing

- **Requirements:** REQ-015, REQ-016
- **Stage:** 1
- **Category:** thematic accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** X is the set of handles in the `handles` lists of the build
  log's `survey_review.decided` (D4): the levels the builder says its review
  left out. Q is the same for `survey_review.questions`. Six counts.
  `not_a_level`: handles in X or Q that are not the handle of a ground level
  of kind `spot` (D2). `no_reason`: handles in X whose `decided` entry has
  an empty `decision` or `basis`, or that scene `excluded_outliers` does not
  list with a non-empty `reason`. `in_terrain`: levels in X with a terrain
  vertex within `tolerances.horizontal_m` in plan and
  `tolerances.level_match_m` in Z, unless a ground level outside X lies
  within the same two distances of that vertex. `not_named`: levels in X
  that are not named (D8); such a level was left out on some other ground,
  which REQ-016 forbids. `questions_incomplete`: entries of `questions` with
  an empty `question`, `default` or `handles`. `asked_and_left_out`: handles
  in both Q and X. The script writes `confirmed_not_ground`: the handles in
  X that are ground levels of kind `spot` and are named. P2 leaves these,
  and no other level the builder left out, out of its deciding set. A level
  in Q stays in that set, so P2 measures that it was kept. Report, without
  deciding: for each level in X, the label that names it with its distance,
  and `stand_off`, the level minus the Z of the terrain vertex nearest to it
  in plan; the number of naming labels; the named ground levels that are not
  in X (`named_and_kept`); and the build log's `not_ground` and `questions`
  counts (D4), with whether they equal the sizes of X and Q.
- **Threshold:** `not_a_level`, `no_reason`, `in_terrain`, `not_named`,
  `questions_incomplete` and `asked_and_left_out` = 0, at
  `tolerances.horizontal_m` and `tolerances.level_match_m`, with
  `survey.level_label_reach_m` as the reach of a label and
  `survey.level_label_match_m` as its allowance.
- **Basis:** Design proposal, no published anchor. Owner decisions D-26 and
  D-27.
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.level_match_m`,
  `survey.level_label_reach_m`, `survey.level_label_match_m`,
  `survey.written_units`
- **Script:** `evaluator/checks/check_review.py`
- **Evidence:** `evidence/review.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** the sizes of X and Q; the six counts; whether the
  reach of a label comes from the contract or from the fallback of D8; each
  offending level by handle, layer, level and survey coordinates, with the
  builder's reason, the nearest naming label with its text and distance, and
  `stand_off`; for `in_terrain` the vertex. Likely causes: level left out
  for standing off its neighbours with no label beside it, label matched to
  another level, level listed as left out and still triangulated, question
  written without its default.

### T9 — Every text that states a height is used or listed, and each mark is what its text states

- **Requirements:** REQ-039
- **Stage:** 1, 2
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** The height texts, the texts of the build, valid marks,
  "beside", "apart" and settle are those of D10. Five counts.
  `marks_invalid`: marks that are not valid. `not_listed`: texts of the
  build with reading `height` or `metres` that no mark names and that are
  in no `handles` list of scene `unclassified`; a text with reading
  `unclear` that no mark names may be in `unclassified` or in
  `not_modelled`. `no_reason`: source layers that hold a text of the build
  listed in `unclassified`, for which the build log's `unclassified` (D4)
  has no entry or an entry whose `reasons` counts do not sum to the `count`
  of the scene's entry for the layer. `counted_as_built`: handles of TEXT
  and MTEXT entities in a feature's `source.handles` that no mark on that
  feature names. `usable_not_used`: texts of the build with reading
  `height` or `metres` that no mark names, that are beside a line, that are
  usable for certain and that are not excused. A text is usable for certain
  when its reading is `height` and 0 < v ≤ X, or when its reading is
  `metres` and settle gives one and the same kind at every level between
  the lowest and the highest foot level around it. The foot levels around a
  text are the values of zB, for the features that claim its eligible
  lines, along the parts of those lines' traces that lie within H + W of B
  in plan; where zB has no value on such a part, the text is not usable for
  certain. A text is excused when a valid mark of another text,
  on a feature that claims one of its eligible lines, has its point within
  d* + W + `tolerances.horizontal_m` of B in plan: two labels mark one
  place, and one of them is used. Report, without deciding: by source layer
  and derived class, the height texts by reading, those used by kind, those
  listed, those on layers of derived class `ignore` and those off site; the
  texts that are neither beside a line nor apart; each `unclear` text and
  the list that holds it; the features of each upright class with
  `geometry.tops` and with an assumed height; and the build log's
  `labels_used`, `labels_not_used`, `features_with_a_stated_height` and
  `features_with_an_assumed_height` (D4) beside these counts.
- **Threshold:** `marks_invalid`, `not_listed`, `no_reason`,
  `counted_as_built` and `usable_not_used` = 0, with
  `survey.height_label_reach_m` as the reach of a label,
  `survey.height_label_max_m` as the greatest height,
  `tolerances.dimension_m` for a value and `tolerances.horizontal_m` for a
  position.
- **Basis:** Design proposal, no published anchor. Owner decisions D-25,
  D-30, D-32 and D-33. The reach and the greatest height are contract
  design values.
- **Contract fields:** `survey.height_label_reach_m`,
  `survey.height_label_max_m`, `survey.written_units`,
  `tolerances.dimension_m`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_features.py`
- **Evidence:** `evidence/features.json`
- **Not applicable when:** the survey holds no text of the build and the
  scene holds no `height_marks`.
- **Unknown when:** the contract has no `survey.height_label_reach_m` or no
  `survey.height_label_max_m` (`undecidable`).
- **Feedback must state:** the five counts; each invalid mark by feature ID
  and text handle, with the text's layer, derived class and content, the
  conditions of D10 it fails, the reading and value found beside the
  scene's kind and value, the foot level, d*, W and the distance from the
  mark's point to the text; each text counted under `not_listed` or
  `usable_not_used` by handle, layer, derived class, content, reading,
  value and survey coordinates, with the nearest eligible line by handle
  and class, d*, the range of foot levels and the kind settle gives, and
  the scene list that holds it; whether every label of one layer is
  affected. Likely causes: label on a layer with no class in the layer map,
  number read in the wrong unit, level of the top read as a height because
  the foot is at the wrong level, label given to a line of the other kind,
  label set aside as annotation, reach other than the contract's.

### M1 — Model stays within its budgets

- **Requirements:** REQ-054
- **Stage:** 1, 2
- **Category:** budget
- **Severity:** major
- **Decided by:** code
- **Method:** Stage 1: `faces` is the number of 3DFACE entities in the
  drawing, on every layer; only the face budget applies. Report `faces` by
  layer class, and the ten features with the most faces. Stage 2: compare
  the audit's expanded totals of faces, edges and component instances, and
  the number of materials, with their budgets.
- **Threshold:** faces ≤ `budgets.max_faces`; in stage 2 also edges ≤
  `budgets.max_edges`; component instances ≤
  `budgets.max_component_instances`; materials ≤ `budgets.max_materials`.
- **Basis:** Contract placeholders. No vendor publishes a numeric limit.
- **Contract fields:** `budgets.max_faces`, `budgets.max_edges`,
  `budgets.max_component_instances`, `budgets.max_materials`
- **Script:** `evaluator/checks/check_drawing.py` (stage 1);
  `evaluator/checks/check_structure.py` (stage 2)
- **Evidence:** `evidence/drawing.json` (stage 1); `evidence/structure.json`
  (stage 2)
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each count with its budget and the excess; the
  face count by layer class and for the terrain; the features with the most
  faces. Likely causes: outlines drawn with very many points, wall faces in
  the terrain, terrain not decimated.

### X1 — Contract is valid and its tolerances are unchanged

- **Requirements:** REQ-061
- **Stage:** 1, 2
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) `contract.yaml` validates against
  `contracts/schemas/job-contract.schema.json`; `schema_errors` counts the
  errors. (2) Counted only above the baseline round (D0):
  `tolerances_changed` is 1 when the hash of the contract's `tolerances`
  section differs from the baseline round's, and 0 otherwise. Report,
  without deciding, the other top-level keys whose hash differs
  (`changed_sections`).
- **Threshold:** `schema_errors` = 0; `tolerances_changed` = 0.
- **Basis:** Design proposal, no published anchor. Thresholds fixed before
  the build are what make the evaluator independent.
- **Contract fields:** `tolerances`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** the baseline round's `evidence/inputs.json` cannot be
  read (`evaluator-environment`).
- **Feedback must state:** the schema errors with their paths; the
  tolerances that differ, with both values; `changed_sections`; and, when
  (1) or (2) fails, that no threshold in this verdict can be relied on.

### X2 — The evaluator worked on an unchanged copy with unchanged rules

- **Requirements:** REQ-063
- **Stage:** 1, 2
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** `mismatches` counts the comparisons that fail. (1) The
  SHA-256 of the copy equals that of the delivered model at copy time. (2)
  Both hashes are the same again after the last check. (3) Counted only
  above the baseline round: `protected_digest` equals the baseline round's.
  (4) Counted only above the baseline round: the job's stage (D0) equals the
  baseline round's. (5) Stage 2 only: the path recorded in the model audit
  is the copy's and the audit's `Model#modified?` is false.
- **Threshold:** `mismatches` = 0.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `stage`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** the baseline round's `evidence/inputs.json` cannot be
  read (`evaluator-environment`).
- **Feedback must state:** which comparison failed, with both values; for
  (3) the files whose hash changed; for (4) both stages and how each was
  decided; and, when (1), (2) or (5) fails, that the verdict does not
  describe the submitted model.

### X3 — The withheld levels are the selector's

- **Requirements:** REQ-023, REQ-067
- **Stage:** 1, 2
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** `conditions_failing` counts these. (1) Scene `build_kind`
  equals the build kind the orchestrator gave. (2) Validation build with
  `validation.holdout_fraction` above zero: `evaluator/select_holdout.py`,
  run on the survey index with `validation.holdout_fraction` and
  `validation.holdout_seed`, returns exactly the handles in `holdout.json`.
  (3) The same build: scene `withheld_levels` equals that set, and no
  withheld handle is in scene `terrain.inputs`. (4) Delivery build, or
  `validation.holdout_fraction` zero: scene `withheld_levels` is absent or
  empty. Conditions for the other case are not counted. The selector takes
  the ground levels of kind `spot` that are not vertices of the plan convex
  hull of all ground levels, sorts them by handle, shuffles them with a
  generator seeded by `validation.holdout_seed`, and returns the first
  floor(`validation.holdout_fraction` × count).
- **Threshold:** `conditions_failing` = 0.
- **Basis:** Design proposal, no published anchor. Withholding checkpoints
  the surface never saw is what makes P3 an accuracy test in the sense of
  the ASPRS standard.
- **Contract fields:** `validation.holdout_fraction`,
  `validation.holdout_seed`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** condition (2) is counted and
  `evaluator/select_holdout.py` does not exist (`evaluator-environment`).
- **Feedback must state:** which condition failed; the handles in one set
  and not the other; both build kinds for (1). Likely causes: build used
  every level, builder chose its own holdout, `holdout.json` edited after
  selection.

### X4 — The delivery build repeats the validation build

- **Requirements:** REQ-067
- **Stage:** 1, 2
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** Compare with round n − 1 through the evaluator's own records
  (`round-<n-1>/eval/verdict.json` and `evidence/inputs.json`).
  `differences` counts these. (1) That verdict has `build_kind` `validation`
  and `verdict` `PASS`. (2) `spec_version` and `contract_sha256` are the
  same. (3) Scene `pipeline_parameters_sha256` is the same. (4) The scene
  snapshots hold the same feature IDs, and for each: the same `class`,
  `source.handles` and `dimensions`, the same number of `geometry.points`,
  and each point within `tolerances.horizontal_m` of its counterpart in
  plan. (5) Scene `terrain.decimated` is the same.
- **Threshold:** `differences` = 0, at `tolerances.horizontal_m`.
- **Basis:** Design proposal, no published anchor. A validation result
  transfers only when nothing but the withheld levels changed.
- **Contract fields:** `tolerances.horizontal_m`,
  `validation.holdout_fraction`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** the build kind is `validation`, or
  `validation.holdout_fraction` is zero.
- **Unknown when:** `evaluator/select_holdout.py` does not exist, so that
  no validation build can be made (`evaluator-environment`); the records of
  round n − 1 exist and cannot be read (`evaluator-environment`).
- **Feedback must state:** each difference by feature ID and field, with
  both values; for (1) to (3) both values; and, when (1) fails, the words
  "the contract asks for a validation build before delivery".

### X5 — The report of height labels exists and agrees with the survey

- **Requirements:** REQ-017
- **Stage:** 1
- **Category:** process
- **Severity:** major
- **Decided by:** code
- **Method:** The report is `<job>/height-labels.yaml`, written when the
  layer map was confirmed: a list `height_labels` with one row for each
  source layer that holds a text stating a height. The evaluator counts,
  for each source layer, over every height text (D10) on it, whatever its
  derived class and off site or not; and in this criterion every usable
  entity of an upright class is an eligible line, off site or not, because
  the report is made before the local origin exists. D is the number of
  texts with reading `height` or `metres`, U the number with reading
  `unclear`, and C the number counted in D that are beside a line. R is the
  sum of a row's `height_above_ground`, `level_of_top`, `not_settled` and
  `beside_nothing`, and zero for a layer with no row. Four counts.
  `file_errors`: 1 when the file is missing or does not parse as YAML that
  holds the list; otherwise the rows that lack one of the keys `layer`,
  `class`, `height_above_ground`, `level_of_top`, `not_settled`,
  `beside_nothing`, `beside`, `wording` and `used_by_the_build`, that hold
  a count that is not a whole number of zero or more, whose `beside` values
  do not sum to `height_above_ground` plus `level_of_top`, or whose `layer`
  another row has. `layers_differ`: layers where R is below D or above
  D + U. `class_differs`: rows whose `class` is not the derived class of
  the height texts on that layer, or whose `used_by_the_build` is not false
  for `ignore` and true for every other class. `beside_differs`: rows whose
  `beside_nothing` is above R − C. How a row divides its texts between a
  height above the ground, the level of a top and not settled is not
  compared with the scene: the report judges a number against the nearest
  ground level and the build against the foot of the line on the terrain,
  so the two can differ on a correct job. No count here uses a level, so
  none can fail for that reason. Report each row beside D, U and C, and
  beside the scene's marks on that layer by kind.
- **Threshold:** `file_errors`, `layers_differ`, `class_differs` and
  `beside_differs` = 0, with `survey.height_label_reach_m` as the reach of
  a label.
- **Basis:** Design proposal, no published anchor. Owner decision D-30.
- **Contract fields:** `survey.height_label_reach_m`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** the contract has no `survey.height_label_reach_m`, so
  that `beside_differs` cannot be counted, and no other count is above zero
  (`undecidable`). A missing or unreadable report is a `fail` of
  `file_errors`, not an `unknown`.
- **Feedback must state:** the four counts; for `file_errors` the path
  looked for and each faulty row; each layer that differs with its row, D,
  U, C and R; the class in the report beside the derived class; and the
  words "the report is written when the layer map is confirmed". Likely
  causes: layer map confirmed before the report existed, survey or layer
  map changed after the report was written, reach changed in the contract
  after it.

### V1 — Visual screen from fixed cameras

- **Requirements:** REQ-020, REQ-040, REQ-041, REQ-053
- **Stage:** 2
- **Category:** visual
- **Severity:** advisory
- **Decided by:** vision
- **Method:** `evaluator/checks/capture_views.rb` writes six images of the
  copy with the cameras fixed in `evaluator/checks/cameras.json`: a plan
  view, four obliques from the north-east, south-east, south-west and
  north-west, and an eye-level view, each zoomed to the model extents.
  Answer one question per image set with `yes`, `no` or `unknown`. Plan, Q1:
  "Does a wall or fence run across a building outline?" Obliques, Q2: "Is
  any object visibly detached from the ground or buried in it?" Q3: "Is any
  part of the terrain missing, spiked or folded?" Q4: "Does any surface show
  the back-face colour?" Eye level, Q5: "Is the view empty?" Do not estimate
  a distance, a level or a count from an image. Each `yes` names the code
  criteria to read again: Q1 → L4, P1; Q2 → P5; Q3 → P6, P10; Q4 → L2; Q5 →
  C1, G1. The status is `fail` when an answer is `yes`, `unknown` when none
  is `yes` and one is `unknown`, otherwise `pass`. A `yes` never changes a
  code criterion, and a `no` never excuses one.
- **Threshold:** 0 questions answered `yes`.
- **Basis:** Vision models score far below people on spatial perception
  (BLINK, Fu et al. 2024) and track human preference only on comparative
  judgements (GPTEval3D), so the screen is advisory.
- **Contract fields:** none
- **Script:** `evaluator/checks/capture_views.rb`
- **Evidence:** `evidence/visual_review.json`
- **Not applicable when:** never
- **Unknown when:** an image is blank or unreadable, or a question cannot
  be answered from its image set (`undecidable`).
- **Feedback must state:** the question, the image file, the compass side of
  the site where the problem shows, and the status of each code criterion
  the question points to. When that criterion passed, say: "seen in the
  image, not confirmed by measurement; a person should look".

## Gate logic

`evaluator/gate.py` computes the verdict from the result records. The
evaluator agent does not compute it by hand and does not change a status.

1. A criterion is run when its Stage includes the job's stage (D0). A
   criterion that is not run has no result record and no row in the verdict,
   and takes no part in rules 2 to 7. A stage 1 verdict therefore holds no
   stage 2 result, not even as `not_applicable`.
2. A criterion is blocking when its Severity is `blocker`, or when it is
   `major` and `process.majors_block` is true.
3. `open_blockers` lists the blocking criteria whose status is `fail` or
   `unknown`. `unknown` lists every criterion, of any severity, whose status
   is `unknown`.
4. `open_blockers` is empty: `PASS`.
5. Every open blocker is `unknown` with `unknown_cause`
   `evaluator-environment` or `undecidable`: `ESCALATE`, whatever the round
   (REQ-068). `escalation_reason` lists the open blockers with their causes
   and says which applies: the evaluator's environment must be fixed and the
   same round evaluated again, or a person must decide.
6. Otherwise, round ≥ `process.max_rounds`: `ESCALATE`. `escalation_reason`
   names the round cap and lists the open blockers.
7. Otherwise: `REVISE`.

In every case:

- No averaging, no weighting, no overall score.
- `not_applicable` does not block. A blocker that is `unknown` blocks.
- A failed `major` is always reported with feedback. It blocks only when
  `process.majors_block` is true; otherwise a `PASS` can carry failed majors,
  which stay in `criteria` and are listed in the evaluator's reply.
- A `major` that is `unknown` is listed under `unknown` and in the reply.
- Advisories never block and never change another criterion's status.
- The evaluator does not round, excuse or reinterpret a result.

Validation and delivery builds:

- Validation: every criterion of the stage runs; X4 is `not_applicable`.
  `PASS` means "make the delivery build", not "hand over".
- Delivery: every criterion of the stage runs again on the new model. P3 is
  `not_applicable`; X3 checks that nothing is withheld; X4 checks that the
  build repeats the validation build; P2 covers every level, including those
  withheld before. `PASS` means the model is accepted.
- The round counter runs through both kinds, so a delivery round can be
  above `process.max_rounds`; rule 6 then applies to it. The orchestrator
  follows a delivery `REVISE` with a validation build, and does not count a
  round that ended under rule 5.

Jobs with no validation build:

- A job whose `validation.holdout_fraction` is zero is delivered without a
  validation build. Every round is a delivery build. P3 and X4 are
  `not_applicable`, so neither can hold the gate.
- The P3 row of every such verdict says in `measured` and in `feedback`
  which independent test of the terrain exists, in the words P3 gives. A
  `PASS` on such a job is acceptance without a test at withheld levels, and
  the evaluator's reply says so.
- A job whose `validation.holdout_fraction` is above zero needs a validation
  build. While `evaluator/select_holdout.py` does not exist none can be
  made: X3 on a validation build and X4 on a delivery build are `unknown`
  with cause `evaluator-environment`, and rule 5 escalates at once instead
  of asking for rebuilds. The person then sets the fraction to zero or has
  the selector written.

## Verdict format

The verdict is `<job>/round-<n>/eval/verdict.json` and must validate against
`contracts/schemas/verdict.schema.json`. `evaluator/gate.py` writes every
field. The evaluator agent may rewrite `feedback` strings only, except the
sentences P3 and T7 fix; `evaluator/gate.py --validate` then rejects the file
when it fails the schema or when any other field differs from the result
records.

Rules beyond the schema:

- `spec_version` is this file's. `contract_id` is the contract's `job_id`.
- `criteria` has one row for every criterion that is run (rule 1), in this
  file's order. `requirement_ids` is the criterion's Requirements field.
- `measured` carries the numbers the Method names, with `n` beside every
  statistic. `threshold` carries each contract field read, its value, and a
  `basis` string.
- `evidence` names the criterion's Evidence file and the command that wrote
  it.
- `affected` lists objects as D6 names them.
- `unknown_cause` and `reason_unknown` are set on every `unknown` row.
  `indicative` is set on P3 only.
- `per_class` has an entry per feature class in the survey or the scene:
  `expected` and `found` from C1, `features` (scene features of the class),
  and in stage 2 `valid_solids` from L1 for solid classes.
- `assumed_dimensions` comes from T2 and is present in every verdict.

Worked example, shortened to four rows of a stage 1 job with no validation
build; a real verdict has one row per criterion that is run.

```json
{
  "spec_version": "0.6.0",
  "contract_id": "job-0042",
  "model_sha256": "3b7e1f0a9c4d2e6b8a5f7c1d0e9b3a2c4d6e8f0a1b3c5d7e9f1a2b4c6d8e0f13",
  "build_kind": "delivery",
  "round": 2,
  "verdict": "REVISE",
  "criteria": [
    {
      "id": "P3",
      "requirement_ids": ["REQ-023"],
      "status": "not_applicable",
      "severity": "blocker",
      "measured": {"withheld_levels": 0, "independent_accuracy_test": "contour-check"},
      "evidence": [{"file": "evidence/terrain.json", "command": "python evaluator/checks/check_terrain.py --job D:/jobs/job-0042 --round 2 --kind delivery"}],
      "feedback": "No level was withheld from any build of this job. The only independent test of the terrain is the comparison with the contours in P9, which supports no claim of compliance with an accuracy standard."
    },
    {
      "id": "P4",
      "requirement_ids": ["REQ-022"],
      "status": "unknown",
      "severity": "major",
      "measured": {"triangles": 7591, "within_level_match": 5},
      "evidence": [{"file": "evidence/terrain.json", "command": "python evaluator/checks/check_terrain.py --job D:/jobs/job-0042 --round 2 --kind delivery"}],
      "unknown_cause": "undecidable",
      "reason_unknown": "The contract has no tolerances.flat_gradient, so no slope decides which triangles are flat."
    },
    {
      "id": "P9",
      "requirement_ids": ["REQ-026"],
      "status": "fail",
      "severity": "blocker",
      "measured": {"contours_compared": 36, "compared_length_m": 2012.4, "compared_length_share": 0.93, "share_within": 0.874, "max_difference_m": 1.57, "max_at": [412.6, 233.15], "max_contour": "handle:1F3C", "mean_difference_m": 0.06, "contours_in_terrain": 0},
      "threshold": {
        "tolerances.contour_check_min_share": 0.9,
        "survey.contour_interval_m": 0.5,
        "basis": "share of compared contour length within half the contour interval; the share is a contract placeholder"
      },
      "evidence": [{"file": "evidence/terrain.json", "command": "python evaluator/checks/check_terrain.py --job D:/jobs/job-0042 --round 2 --kind delivery"}],
      "affected": ["handle:1F3C", "handle:1F41", "handle:1F47"],
      "feedback": "87.4% of 2,012.4 m of contour lies within 0.25 m of the terrain; the contract asks for 90%. The largest difference is 1.57 m at E 412.60 N 233.15 on the 81.5 m contour (handle 1F3C). Three contours fall below 90% on their own, all on the north-east side, and every large difference is positive (terrain too high). Four ground levels within 3 m of that place stand more than 1.2 m above their neighbours on source layer LEVELS-SPOT. Likely cause: levels that are not ground on a ground-level layer."
    },
    {
      "id": "M1",
      "requirement_ids": ["REQ-054"],
      "status": "pass",
      "severity": "major",
      "measured": {"faces": 20149, "faces_by_layer_class": {"terrain": 7591, "wall": 2110, "fence": 352, "hedge": 9275, "building": 821}},
      "threshold": {"budgets.max_faces": 500000, "basis": "contract placeholder"},
      "evidence": [{"file": "evidence/drawing.json", "command": "python evaluator/checks/check_drawing.py --job D:/jobs/job-0042 --round 2 --kind delivery"}]
    }
  ],
  "per_class": {
    "wall": {"expected": 196, "found": 196, "features": 196},
    "draped": {"expected": 412, "found": 412, "features": 412}
  },
  "open_blockers": ["P9"],
  "unknown": ["P4"],
  "assumed_dimensions": ["wall-2A41:height=1.8", "wall-2A41:thickness=0.215"]
}
```

What makes feedback usable. The builder must be able to act on it without
investigating. Feedback for a failing criterion:

1. Names the objects: feature ID and class, source handle and layer, or
   drawing entity and layer.
2. Gives the measured value, the threshold and the unit.
3. Gives the place in survey coordinates.
4. Says whether the failure is one object, one area or the whole model.
5. Gives one likely cause from the criterion's "Feedback must state" list,
   and only when the evidence supports it; otherwise "cause not determined".
6. Stays inside the cited requirements: no suggested improvements, no praise,
   no instructions on how to code the fix.

## Requirements not evaluated on the model

No criterion tests these requirements. Requirements tested in part are listed
in "Purpose and scope".

| Requirement | Reason | Who checks it instead |
|---|---|---|
| REQ-001 | A capability of the pipeline, not a property of one model | Pipeline tests, with DXF and DWG fixtures of each supported version |
| REQ-030 | Retired in requirements 0.3.0; building solids are not built | Nobody; the ID is kept so that it is not reused |
| REQ-060 | Counts user actions in a session | A person, on a first job and a repeat job |
| REQ-062 | A property of how the builder ran and of the extension's configuration | Pipeline and extension tests, and the orchestrator |
| REQ-064 | A property of the loop | Orchestrator; gate rule 6 is the evaluator's half |
| REQ-065 | A property of the evaluator's own output | `evaluator/gate.py --validate` and the gate fixtures |
| REQ-066 | A property of the evaluator | `evaluator/run_fixtures.py`, before any change to this file or a script is accepted |
| REQ-068 | A property of the gate and the loop | Gate rule 5, the gate fixtures, and the orchestrator for the round count |
| REQ-070 | A property of what the main session reports to the user, not of a model | Orchestrator; the verdict file of the round is what it must point to |

## Calibration and regression fixtures

The evaluator is software and is tested like software. No fixture exists yet;
this section defines the set to build.

Each fixture is a job folder under `evaluator/fixtures/<name>/` with the
layout of a job, plus `expected.json` (the expected verdict and the expected
status of every criterion that is run). A stage 1 fixture holds its survey,
contract, confirmed layer map, `height-labels.yaml`, and stored `scene.json`,
`build-log.json`, `model.dxf` and `model.dae`;
it needs no CAD program. A stage 2 fixture also holds
`recorded/` (the audit output for its `model.skp` on the pinned SketchUp
version), and `evaluator/run_fixtures.py` runs it in two tiers: tier 1 on
`recorded/` without SketchUp, tier 2 with the audit run again.

Surveys are synthetic: terrain sampled from open elevation data, levels and
contours derived from it, features added, written as DXF. A reference is
built once by the pipeline and checked by a person. A seeded defect is made
by `evaluator/fixtures/make_fixtures.py`, which edits the stored reference
files. It is never rebuilt by the pipeline, so a fixture stays the same when
the pipeline changes.

A change to this file or to a script under `evaluator/` is accepted only
when every fixture gives every criterion the status in its `expected.json`:
for a reference, `pass` or `not_applicable` throughout and the verdict
`PASS`; for a seeded defect, the Target criterion `fail`, the criteria under
"Also changes" as recorded, and every other criterion as in the reference;
for the other tables, what the row says. A fixture plants one defect. "Also
changes" is this file's expectation; `expected.json`, confirmed by a person
when the fixture is made, is the record. Every reference contract carries `stage`,
`tolerances.flat_gradient`, `survey.line_level_reach_m`,
`survey.height_label_reach_m` and `survey.height_label_max_m`.

### References

| Fixture | Stage | Content | Expected |
|---|---|---|---|
| `ref-check` | 1 | Sloping site with a bank. Contours used as a check; `validation.holdout_fraction` zero; one delivery round. A grid of spot levels with one enclosed gap wider than `terrain.max_level_gap_m` and an open bay at the edge; a building with levels on its outline; road and paving edges with levels on them; steps; walls: one drawn as two lines end to end, with a label that gives a height on the first line and two labels that give levels of the top on the second, and one with no label; a retaining wall; a fence with one label that gives a height; a closed fence with two such labels; a hedge with a label that says hedge; a label on an ignored layer beside the unlabelled wall; a text that states a height beside no line; the text `1.2m wide` beside a wall, set aside as annotation; `height-labels.yaml`; kerb, pond, boundary, service covers; a draped tree layer; a wall that runs beyond the levels; one level left alone beyond the edge; one level inside the building; coping levels further than R from every wall; a line drawn twice; a plan in millimetres with levels written in metres; three levels on the ground-level layer that labels name as cable heights, left out by the review; one level with no label that stands off its neighbours, kept and raised as a question; one draped line further than `intake.max_origin_distance_m` from the site, left out and listed in scene `off_site`; `model.dae` beside the drawing | `PASS`; P3 and X4 `not_applicable` |
| `ref-build` | 1 | The same site with contours shaping the terrain and `validation.holdout_fraction` above zero, enough spot levels that the holdout reaches `validation.min_checkpoints_for_claim`; `round-1` validation and `round-2` delivery. Needs the holdout selector | `PASS` in both rounds; P9 `not_applicable` |
| `ref-site` | 2 | The stage 2 reference of 0.2.0, with buildings as outlines | `PASS` |

### Seeded defects, stage 1

Made from `ref-check` unless the defect names `ref-build`. A defect planted
in the drawing is planted in `model.dae` as well, unless the row names one
of the two files.

| Fixture | Planted defect | Target | Also changes |
|---|---|---|---|
| `g1-wrong-units` | Scene states drawing unit `mm`; contract and survey are otherwise | G1 | none |
| `g1-stale-scene` | Scene `source.sha256` of another file | G1 | none |
| `g2-offset-shift` | Scene `origin_offset` 0.5 m east of the true offset; drawing unchanged | G2 | L7, L8, C2, P12 |
| `g2-far-site` | A stray entity far from the site; scene left at survey coordinates beyond the origin limit, offset zero | G2 | G6 `unknown` |
| `g6-far-line-drawn` | The far draped line built, drawn in `model.dxf` and `model.dae`, and not listed | G6 | L9 |
| `g6-far-line-not-listed` | The far draped line left out of the model and missing from scene `off_site` | G6 | C3 |
| `g6-near-listed` | One fence on the site listed in scene `off_site` and not drawn | G6 | C1 |
| `g3-degraded-flag` | DXF input, scene `source.degraded` true | G3 | none |
| `g4-silent-outlier` | One contour off the interval, used as a check contour and not reported | G4 | none |
| `g5-written-mm` | Levels written in metres read with the millimetre factor | G5 | P2, P5, P9, P11, P12 |
| `g5-unit-not-set` | `survey.written_units` null on the millimetre plan, model built anyway | G5 | criteria that read written values `unknown` |
| `c1-missing-wall` | One wall absent from scene and drawing | C1 | C3 |
| `c1-wrong-class` | One fence line built as a wall | C1 | C2 |
| `c2-extra-entity` | One polyline on `3D-BOUNDARY` with no scene feature and no source | C2 | L7 |
| `c2-duplicate-entity` | One wall's faces written twice | C2 | none |
| `c3-dropped-entity` | One entity on an unmapped layer missing from scene `unclassified` | C3 | none |
| `c3-draped-counted` | Draped entities listed under scene `unclassified` | C3 | none |
| `p1-shifted-fence` | One fence moved 0.05 m in plan, in scene and drawing, on level ground | P1 | none |
| `p1-dropped-vertex` | One vertex removed from a boundary polyline | P1 | none |
| `p1-coarse-arc` | Curved wall built from the arc's two end points only | P1 | P5 |
| `p2-terrain-raised` | Whole terrain raised 0.05 m, in scene and drawing | P2 | G2, P5, P11, P12 |
| `p2-level-ignored` | One spot level left out of the mesh and listed as an outlier, 0.2 m off | P2 | none |
| `p3-smoothed-bank` | `ref-build`: bank lines omitted; used levels fit, withheld levels on the bank miss | P3 | P11 |
| `p3-leak` | `ref-build`: validation build that used the withheld levels | P3 | X3 |
| `p5-floating-fence` | One fence moved up 0.2 m | P5 | none |
| `p5-sunk-marker` | One service cover 0.05 m below the terrain | P5 | none |
| `p5-straight-base` | One wall base joined straight between its end points across uneven ground | P5 | none |
| `p6-folded` | Two terrain triangles overlapping in plan | P6 | criteria that depend on P6 `unknown` |
| `p6-faces-down` | Terrain faces written clockwise | P6 | criteria that depend on P6 `unknown` |
| `p6-hanging-vertex` | One terrain edge split on one side only | P6 | criteria that depend on P6 `unknown` |
| `p9-high-levels` | Six ground levels 2 m too high on the ground-level layer, in survey and build, so the terrain fits them and leaves the contours | P9 | none |
| `p9-contours-in-terrain` | Contour vertices built into the terrain while the contract says `check` | P9 | P13 |
| `p10-open-bay` | The long triangles across the open bay left in the terrain | P10 | L8 |
| `p10-hole` | The enclosed gap left as a hole | P10 | none |
| `l7-other-scene` | Drawing written from a scene with one wall and one terrain triangle more | L7 | C2 |
| `l7-unit-header` | Drawing `$INSUNITS` set to metres on the millimetre plan | L7 | none |
| `l8-unmarked` | Interpolated triangles written to `3D-TERRAIN` | L8 | none |
| `l8-log-count` | Build log `interpolated_triangles` one too few | L8 | none |
| `l9-dae-missing-wall` | `model.dae` without the faces of one wall | L9 | none |
| `l9-dae-shifted` | Every position of `model.dae` moved 0.5 m east | L9 | none |
| `l9-dae-one-material` | Every terrain triangle of `model.dae` under the material `3D-TERRAIN` | L9 | none |
| `l9-dae-absent` | No `model.dae` in the round | L9 | none |
| `t8-left-out-unnamed` | The unlabelled level that stands off its neighbours left out of the terrain and listed under `survey_review.decided` | T8 | P2 |
| `t8-left-out-in-terrain` | One named level listed as left out and still a terrain vertex | T8 | P13 |
| `t8-question-no-default` | The question with an empty `default` | T8 | none |
| `t5-coping-in-terrain` | Coping levels built into the terrain as ground | T5 | P9, P13 |
| `t5-not-confirmed` | Layer map with `confirmed` false | T5 | none |
| `x1-tolerance-changed` | Round 2 contract with a different tolerance | X1 | none |
| `x1-contract-invalid` | Contract with an unknown key | X1 | none |
| `x2-copy-differs` | The copy in `eval/` differs from the model in `build/` | X2 | none |
| `x2-rules-changed` | A check script differs from the baseline round | X2 | none |
| `x3-withheld-on-delivery` | Delivery scene that lists withheld levels and leaves them out | X3 | P2 |
| `x3-own-holdout` | `ref-build`: scene withholds levels other than those in `holdout.json` | X3 | P3 `unknown` |
| `x3-holdout-edited` | `ref-build`: `holdout.json` differs from the selector's output | X3 | P3 `unknown` |
| `x4-delivery-changed` | `ref-build`: delivery scene with one wall height changed | X4 | T2 |
| `x4-parameters-changed` | `ref-build`: delivery scene with another `pipeline_parameters_sha256` | X4 | none |
| `x4-no-validation` | `ref-build`: a delivery round with no validation round before it | X4 | none |
| `p4-terraces` | `ref-build`: terrain from contours only, flat triangles left in | P4 | P13 |
| `p7-single-breakline` | Retaining wall with one breakline | P7 | none |
| `p8-draped-water` | Pond outline draped on the terrain | P8 | none |
| `p11-road-not-fixed` | A road edge between two marked levels laid on the terrain, not an edge of it | P11 | none |
| `p12-terrain-not-cut` | Terrain triangles left inside the building outline | P12 | none |
| `p12-highest-level` | Ground inside the building at the highest level on the outline | P12 | none |
| `p13-wall-faces` | Both faces of every wall put into the terrain | P13 | M1 unchanged |
| `t2-default-as-measured` | Default wall height marked `measured` | T2 | none |
| `t2-log-omits-assumed` | One assumed height missing from the build log | T2 | none |
| `t2-assumed-layer` | A wall of assumed height written to `3D-WALL` | T2 | none |
| `t6-shared-layer` | Fences written to the wall layer | T6 | none |
| `t6-extruded-kerb` | A kerb drawn as upright faces | T6 | L7 |
| `t2-tops-not-drawn` | The labelled fence drawn at the default height on `3D-FENCE`; scene `geometry.tops` unchanged | T2 | T7 |
| `t2-top-on-assumed-layer` | The faces of the labelled fence written to `3D-FENCE-ASSUMED-HEIGHT` | T2 | none |
| `t7-one-height` | The two-line wall at one height above the ground, the first label's, in scene `geometry.tops` and in the drawing | T7 | none |
| `t7-run-not-covered` | The second line of the two-line wall given the default height on the assumed layer, its two labels listed under `unclassified`, `height_run` removed | T7 | T9 |
| `t7-no-point-at-label` | The scene point and the face corners at the fence's label removed, so that one face spans the place | T7 | none |
| `t9-label-not-used` | The fence's label left out of `height_marks` and listed under `unclassified`; the fence at the default height on the assumed layer, in scene, build log and drawing | T9 | none |
| `t9-wrong-number` | One mark's `value` twice what its text states, with tops and drawing following it | T9 | T7 `unknown` |
| `t9-level-as-height` | One mark of kind `top_level` given kind `height`, with tops and drawing following it | T9 | T7 `unknown` |
| `t9-wrong-line` | The hedge's label given to the wall beside it, with tops and drawing following it | T9 | T7 `unknown` |
| `t9-not-listed` | The text that states a height beside no line missing from scene `unclassified` | T9 | C3 |
| `x5-report-absent` | No `height-labels.yaml` in the job folder | X5 | none |
| `x5-report-stale` | `height-labels.yaml` without the row of the label layer | X5 | none |
| `m1-over-budget` | Contract face budget below the drawing's face count | M1 | none |

### Seeded defects, stage 2

Made from `ref-site`. They cannot be built before T-202.

| Fixture | Planted defect | Target | Also changes |
|---|---|---|---|
| `l1-open-solid` | One wall without its base face | L1 | L2, L4 unknown |
| `l1-route-disagreement` | Recorded audit says solid, mesh has an open edge | L1 | L2, L4 unknown |
| `l2-inside-out` | One wall with every face reversed | L2 | none |
| `l2-one-face` | One wall with one face reversed | L2 | none |
| `l3-non-planar` | One face with a vertex 0.05 m out of plane (tier 1 only if SketchUp cannot store it) | L3 | none |
| `l4-crossing-walls` | One wall passing through another | L4 | none |
| `l4-duplicate-solid` | One wall solid duplicated in place with the same handles | L4 | C2 |
| `l5-loose-geometry` | Edges and faces at the model root | L5 | C2 |
| `l6-unique-trees` | Each tree a separate group | L6 | none |
| `t1-wrong-tag` | Fences tagged `Walls`; one unused tag and material | T1 | none |
| `t3-no-attributes` | One feature without `survey_source` | T3 | C1, C2, L5 |
| `t4-inches` | Model length unit set to inches | T4 | none |

### Negative fixtures

These must not trigger. They guard against failing a correct model. The
first eleven are already part of `ref-check` and are named so that each has
a test of its own.

| Fixture | Content | Expected |
|---|---|---|
| `neg-beyond-terrain` | A wall that runs beyond the levels | P5 `pass`, with `off_terrain` above zero |
| `neg-edge-level` | A level with no two others within the gap of it, left out of the terrain | P2 `pass`, `beyond_terrain` 1 |
| `neg-level-in-building` | A level inside a building outline | P2 and P12 `pass` |
| `neg-line-drawn-twice` | One source line drawn twice, built twice | C2 and L7 `pass` |
| `neg-off-site` | The far draped line, left out and listed | G6, C1, C3 and L9 `pass` |
| `neg-named-levels` | The three named levels, left out of the terrain | T8 and P2 `pass`; `confirmed_not_ground` holds 3 |
| `neg-delivery-only` | `validation.holdout_fraction` zero, one delivery round | P3 and X4 `not_applicable`, P3 `feedback` as fixed; verdict `PASS` |
| `neg-label-ignored-layer` | The label on the ignored layer, not used and in no scene list; the wall beside it at the default height | T9 and T7 `pass`; X5 `pass` with the layer's row |
| `neg-unclear-label` | The text `1.2m wide` beside a wall, set aside as annotation | T9 `pass`, the text reported as `unclear` |
| `neg-closed-run` | The closed fence with two labels, its top changing at the place where the line starts | T7 `pass` |
| `neg-label-beside-nothing` | The text that states a height beside no line, listed under `unclassified` | T9 and C3 `pass` |
| `neg-level-terrace` | Flat triangles with a spot level at a corner | P4 `pass` |
| `neg-no-contours` | Contract says `check`, survey has no contour | P9 `not_applicable`; P3 states `none` |
| `neg-context-layer` | Entities on a layer named in `context_entities` | C2 and T6 `pass` |
| `neg-confirmed-outlier` | One off-interval contour excluded and listed in `excluded_outliers` | G4, P2 and P9 `pass` |
| `neg-small-survey` | `ref-build` with fewer checkpoints than `validation.min_checkpoints_for_claim`, all within tolerance | P3 `pass` with `indicative` true; verdict `PASS` |
| `neg-touching-solids` | Stage 2: two walls sharing an end face | L4 `pass` |

### Gate fixtures

These test "Gate logic" through `evaluator/gate.py` on stored result records.

| Fixture | Result records | Expected verdict |
|---|---|---|
| `gate-stage` | Stage 1 job; records for the stage 1 criteria only, all passing | `PASS`, with no row for a criterion that runs on stage 2 alone |
| `gate-environment` | Round 1; no model reading, so every model criterion is `unknown` with cause `evaluator-environment` | `ESCALATE` |
| `gate-undecidable` | Round 1; drawing unit undetermined, so every survey comparison is `unknown` with cause `undecidable` | `ESCALATE` |
| `gate-selector-missing` | Delivery round, `validation.holdout_fraction` above zero, no selector; X4 `unknown` with cause `evaluator-environment`, nothing else open | `ESCALATE` |
| `gate-mixed` | Round 1; one blocker fails, another is `unknown` with cause `evaluator-environment` | `REVISE` |
| `gate-builder-unknown` | Round 1; one blocker `unknown` with cause `builder-input`, none failing | `REVISE` |
| `gate-cap` | Round equal to `process.max_rounds`; one blocker fails | `ESCALATE` |
| `gate-majors` | One major fails; run with `process.majors_block` false and true | `PASS`, then `REVISE` |
| `gate-major-unknown` | P4 `unknown` with cause `undecidable`, nothing else open; run with `process.majors_block` false and true | `PASS`, then `ESCALATE` |

After each real job, compare the verdict file with the output of
`evaluator/gate.py`. Any difference other than `feedback` text is a
calibration failure and becomes a new fixture.

## Open questions

Each item needs a person to decide. Until then the spec behaves as stated.

For the owner, most important first:

1. Delivery without a validation build (REQ-067, T-150, Q-06). This file
   allows it when `validation.holdout_fraction` is zero: P3 and X4 are
   `not_applicable`, the P3 row says that no independent accuracy test
   exists, and a `PASS` is possible. Decide whether that is allowed, and
   whether such a verdict needs a mark stronger than one row's text. The
   verdict schema has no top-level field for it.
2. `stage`, `tolerances.flat_gradient` and `survey.line_level_reach_m` are
   optional in the contract, and the last two hold placeholder values. A
   job whose contract was written before they existed is graded by the
   fallbacks: the stage is read from which model file the builder wrote, so
   the builder chooses its own grading; P4 is `unknown`, and a job with
   `process.majors_block` true escalates on it at once; only a level lying
   on a line marks it, so P11 and P12 see few marks.
   `survey.height_label_reach_m` and `survey.height_label_max_m` are
   optional too: without them T7 and T9 are `unknown` on a survey that
   holds a text stating a height.
   Decide whether such contracts are amended, which X1 reports as a changed
   section.
3. `tolerances.contour_check_min_share` and `terrain.max_level_gap_m` are
   placeholders (Q-06). P9, P10 and L8 are blockers that rest on them.
4. REQ-027 against REQ-021 and REQ-040. A terrain that stops at the surveyed
   ground leaves features, and some levels, outside it. This file does not
   measure the grounding of a point beyond the terrain (P5) and excuses a
   level that no triangle within the gap could reach (P2). The requirements
   should say so.
5. REQ-056 fixes the `3D-` prefix and nothing else. This file fixes the
   names `3D-TERRAIN`, `3D-TERRAIN-INTERPOLATED`, `3D-TOP-LEVELS` and
   `3D-<CLASS>`, reads `ASSUMED` in a name as REQ-038's "says so", and fails
   a layer that holds two classes (T6). Confirm, or put the names in the
   contract.
6. REQ-029, "the lowest level on the outline". P12 accepts the lowest
   surveyed level that marks the outline, or the lowest vertex of the
   outline as drawn. They differ when the outline dips below its marks.
7. REQ-028 sets no largest distance between two marked levels and does not
   say what one mark alone does. P11 measures every line with two marks or
   more, whatever their spacing.
8. REQ-026, "comparison points". P9 takes the share by contour length, so
   it will not equal the share in the build log, which samples at a step.
   The build log gives no position for the largest difference.
9. REQ-022 does not say how a survey declares an area level. P4 reads it as
   a flat triangle with a surveyed spot or breakline level at a corner, and
   no longer accepts the scene's `level_areas`.
10. REQ-061 names the tolerances. X1 fails only when they change; a change
    to budgets, defaults, `terrain` or `validation` between rounds is
    reported. A contract amended on purpose has no sanctioned route, and a
    change to the evaluator's scripts during a job fails X2 until the
    baseline round is evaluated again.
11. REQ-039 (e): a level on a layer given the role of top levels is not
    used as a height (T-130). T5 keeps such levels out of the terrain and
    they stay in the drawing as `3D-TOP-LEVELS` points; nothing compares a
    wall top with them.
12. REQ-033 in stage 1: a layer given the class `tree` fails P1 unless the
    canopy outlines are drawn. The designed route is the class `draped`.
13. Stage 1 has no visual screen. Decide whether a rendered view of the
    drawing is wanted as an advisory check.
14. Stage 2 hand-off and SketchUp version (Q-10, T-201). The criteria that
    run on stage 2 are carried from 0.2.0 and are revised only where
    requirements 0.3.0 force it. L1 needs the solid test added in 2026.2; T4
    needs the CRS record added in 2027.0. Until then the file for SketchUp
    is `model.dae` (D-28), which L9 grades by reading it.

Marked `[NEEDS CLARIFICATION]` in `specs/requirements.md` and not above:

15. Polygon budgets (M1, L6) and default dimensions (T2) are placeholders.
16. Missing schemas: the confirmed layer map (T5 reads its `confirmed` key),
    `build-log.json` (D4 lists the keys read), `holdout.json` (X3 assumes a
    list of handles) and `survey_source`.
17. Where the user's answer is recorded when the unclassified ceiling is
    exceeded. Until it is, C3 fails a share above the ceiling.
18. DWG conversion route. Without a converter on the evaluator's side every
    survey comparison is `unknown` for a DWG input.
19. Levels on a ground-level layer that are not ground (Q-13). They are
    ground levels to P2; P9 is where they show.

Thresholds without a published anchor:

20. `tolerances.terrain_max_error_m` is a hard maximum; the research report
    proposed "90% within half the interval".
21. `tolerances.grounding_placed_m`, `tolerances.level_match_m`,
    `tolerances.dimension_m`, `tolerances.solid_overlap_m`,
    `tolerances.curve_chord_m`, `intake.max_origin_distance_m`,
    `classification.max_unclassified_share` and every budget are design
    values.

Rules this spec chose because no upstream file fixes them:

22. C1 expects only the entity types D2 lists for a class. A line on a
    service layer or a text on a wall layer is not expected and must be
    listed as unclassified.
23. `boundary` is graded with the placed tolerance in P5. A retaining wall
    is grounded when the terrain meets it between its base and its top.
24. `3D-TOP-LEVELS` points are allowed in the drawing although they are not
    features (L7, C2).
25. P2 honours an excluded contour only when G4 confirms it. A spot level
    the builder excludes stays in the deciding set unless T8 confirms that a
    label names it, and no contract field lets a person accept another
    exclusion.
26. G4 fails a supplementary contour (for example at half the interval) that
    is used.
27. `context_entities` entries are matched against layer names in stage 1
    and object names in stage 2. The unclassified share (C3) divides by all
    model-space entities.
28. A scene file that declares `terrain.decimated` true moves P2 to the
    decimation tolerance. The evaluator cannot check decimation was needed.
29. A level of exactly zero is not a level, so a site that crosses a zero
    datum loses its zero contour.
30. Not tested, because no requirement covers them: pits (reported in P4),
    `defaults.tree_representation`, and how far a feature may run beyond the
    terrain.

Checks that rest on an untested assumption:

31. Level extraction (D2). The attribute rule, the nearest-pair rule for
    level texts and the nearest-contour rule for labels have not been run on
    real drawings, and the pipeline pairs texts by another rule. Where the
    two differ, P2 or P13 fails without the model being wrong; P2's feedback
    names the text that would fit.
32. The rule for an open long triangle (D5) has not been run against a
    built terrain. The survey's own gap model (D5) can differ from the
    build's at the edge
    of a gap, so its figures in P10 and L8 are reported and do not decide.
    Small interpolated triangles that are not marked are therefore caught
    only by a person reading those figures.
33. An entity that lies on two features belongs to both (D3). A defect in
    one of two features drawn on the same line can go unseen.
34. The reading of `model.dxf` assumes the three entity types the pipeline
    writes today. Any other type fails T6 and L7.
35. Stage 2: the audit's geometry dump is assumed exact to well below
    `tolerances.horizontal_m`; L4 depends on a boolean engine that has not
    been chosen; `l3-non-planar` may not be storable in a `.skp` file;
    whether desktop SketchUp runs the audit unattended is not known.

Added in 0.4.0, for the owner:

36. `survey.level_label_reach_m`, the largest distance between a level and
    the label that names it, and `survey.level_label_match_m`, the largest
    difference between them, are design values with no published anchor.
37. REQ-015, "stands off the ground around it", has no distance in the
    contract. T8 confirms a level left out by its label alone and reports
    how far it stands from the terrain. A label that names the ground itself
    (for example `Ground=82.30m`) confirms a level like any other name.
38. REQ-016. The evaluator does not look for levels that should have been
    raised as questions, because the contract carries no rule for them, and
    the user's answer to a question has no place in the job yet (T-116).
39. L9 reads `model.dae`; nobody has opened one in SketchUp (T-145). How
    SketchUp shows the lines, the point crosses and the group names is
    unconfirmed, and L9 fails a file that uses any COLLADA element other
    than those the pipeline writes today.
40. Where the contract lacks `survey.level_label_match_m`, a label written
    to two decimal places names a level within one unit of its last place
    (D8). A level further from its label than that is not confirmed, and T8
    fails where the builder left it out.

Added in 0.5.0, for the owner:

41. REQ-007 does not say whether the distance is in plan or in space. D9
    measures it in plan, as G2 and L9 do.
42. REQ-007 says "whatever its layer", so G6 fails a far entity on an
    ignored layer that scene `off_site` does not list.
43. An entity with no point in the survey index can be listed off site
    without the evaluator being able to confirm it; G6 reports these and
    C3 leaves them out of the unclassified share.

Added in 0.6.0, for the owner:

44. REQ-039 (a) does not say from which point of a text its distance to a
    line is taken. D10 takes the insertion point and the alignment point as
    certain and allows the written length W, one text height for each
    character, as slack; an MTEXT has none. A mark up to W from the nearest
    point of the nearest line therefore passes T9, and a label that the
    pipeline's own estimate of a text's length brings within reach from
    further than H + W fails it.
45. REQ-039 (a), "a number followed by `m`". The pipeline reads no height
    in such a text when it also holds a word of another measure (wide, dia
    and the others D10 lists), `ø` or `/`. The requirement does not say so.
    D10 calls these texts `unclear` and T9 accepts them used or left out.
46. REQ-039 (a), "whatever layer it is on, unless the layer is ignored". A
    layer with no class in the layer map is not ignored, so T9 counts a
    usable label on it that is not used under `usable_not_used`. The
    pipeline does not read texts on such layers.
47. REQ-039 (a) does not say what a number in metres is when it could be
    both a height and the level of a top, which happens where the ground is
    within `survey.height_label_max_m` of the datum. D10 follows the
    pipeline: the label is not usable and the line takes the default.
48. REQ-039 (b), a straight run between two levels of the top that would
    meet the ground. The pipeline runs the height evenly instead and logs
    it. T7 accepts either and reports the stretch.
49. REQ-039 (b) does not say where a closed run starts, and so where its
    top may change from the last label's height to the first's. T7 accepts
    the change anywhere in one stretch between two labels.
50. Two labels that mark one place. The pipeline uses the one nearer the
    line; REQ-039 does not say. T9 excuses an unused label when another
    label's mark stands within its slack, so a label left out by mistake
    within its written length of a used one is not caught.
51. A label that is not used is listed under `unclassified` and counts in
    the unclassified share (C3). Whether a label can be used is known only
    after the terrain is built, so the build cannot stop and ask for these
    (REQ-012), and C3 can fail a share that the build did not stop on.
52. T7 and T9 are `major`, as T2 is. A model whose tops contradict its
    labels can therefore be accepted with the failure listed, unless
    `process.majors_block` is true. Decide whether they should be blockers.
53. `survey.height_label_reach_m` and `survey.height_label_max_m` are design
    values with no published anchor.
54. X5 reads `height-labels.yaml`, which REQ-063 does not name among the
    evaluator's inputs. The report carries no hash of the survey or of the
    layer map, so X5 sees a stale report only through its counts, and it
    cannot see when the report was written or whether it was shown.
55. T7 measures chainage by the foot of a position on the survey trace
    (D7). On a line that runs back along itself the foot is not unique. D2
    calls a trace closed by its flag or by `tolerances.horizontal_m`; a
    pipeline that closes a wider gap makes one closed run where D10 finds an
    open one. Neither has been run on a real drawing.

## Changelog

- **0.6.0** (2026-12-28): Revised for requirements 0.6.0 (REQ-017 new,
  REQ-032 and REQ-039 revised; decisions D-30 to D-34). 47 criteria:
  27 blocker, 19 major, 1 advisory. 37 run on a stage 1 job (23 blocker,
  14 major) and 33 on a stage 2 job (17 blocker, 15 major, 1 advisory). No
  ID was renumbered or retired, and no severity changed.
  - T7 is rewritten under its ID (REQ-039 (b) and (c), REQ-032; major;
    `check_features.py`, `evidence/features.json`). It measures the tops of
    walls, fences and hedges against the labels of their run, and no longer
    reads levels of role `top` (REQ-039 (e)) or `survey.line_level_reach_m`.
    `tops_missed` and `tops_not_between` keep their names; new fields are
    `marks_without_point`, `features_not_from_labels`, `tops_without_label`,
    `run_differs` and `level_runs_at_ground`. Its fixed sentence for
    `not_applicable` changed.
  - New: T9 (REQ-039 (a) and (d); major; stage 1 and 2), decided by
    `check_features.py` in `evidence/features.json`. X5 (REQ-017; major;
    stage 1), decided by `check_process.py` in `evidence/process.json`.
    D10 defines height texts, marks and runs and is shared code.
  - T2 (`check_features.py`): an upright feature with `geometry.tops` needs
    no `height` entry and fails with one; (d) compares its faces with
    `geometry.tops`; (f) wants its faces off the assumed layer. It also
    cites REQ-039.
  - C2 (`check_completeness.py`): `wrong_source` leaves out a handle that
    the feature's own `height_marks` names. C1 and C3 measure as before: a
    label's text is accounted for in the feature that uses it or in
    `unclassified`.
  - D2: the survey index gains `height_texts`. D3: "faces over a segment".
    D4: the build log's `unclassified` and its `heights` stage are read.
    `prepare_inputs.py` records whether the report is present.
  - `height-labels.yaml` is an input, read by X5 only.
  - Fixtures: `ref-check` gains labelled walls, fences and a hedge and the
    report; `t7-level-top` is replaced by twelve seeded defects for T2, T7,
    T9 and X5, with four negative fixtures.
  - Not changed, and checked against the new scene fields: P1 and P5
    (measured on E(f), which holds the faces whatever their top), L7 and L9
    (a scene segment is realised as before), X4 (a change of labels shows
    in `source.handles` and `dimensions`).
- **0.5.0** (2026-12-28): Revised for requirements 0.5.0 (REQ-007 new,
  REQ-015 revised). 45 criteria: 27 blocker, 17 major, 1 advisory. 35 run on
  a stage 1 job (23 blocker, 12 major); the 32 of a stage 2 job are
  unchanged. Nothing was renamed or removed.
  - New: G6 (REQ-007, blocker, stage 1), decided by `check_intake.py` in
    `evidence/intake.json`. D9 defines an off-site entity and is shared
    code.
  - C1 (`check_completeness.py`): off-site entities are not expected; new
    reported field `off_site`.
  - C3 (`check_completeness.py`): handles in scene `off_site` are accounted
    for, its entries are tested by `miscounted`, and off-site entities
    count in neither U nor N; new reported field `off_site_entities`. The
    script now reads `intake.json` for the status of G2.
  - P2 (`check_terrain.py`): off-site levels leave the deciding set; new
    reported field `off_site`.
  - L9 also cites REQ-007; its measurement is unchanged.
  - D8 and T8 (`check_review.py`): the allowance of a naming label is
    `survey.level_label_match_m`; the derived allowance is the fallback for
    a contract that lacks the field.
- **0.4.1** (2026-12-19): The contract now has
  `survey.level_label_reach_m`, so T8 cites it as an ordinary contract
  field. The fallback for a contract that lacks it stays in D8. Open
  question 36 reworded. Nothing was renamed.
- **0.4.0** (2026-12-19): Revised for requirements 0.4.0 (REQ-015, REQ-016,
  REQ-058; decisions D-26 to D-28). 44 criteria: 26 blocker, 17 major,
  1 advisory. 34 run on a stage 1 job (22 blocker, 12 major); the 32 of a
  stage 2 job are unchanged.
  - New: T8 (REQ-015, REQ-016), decided by `check_review.py` in
    `evidence/review.json`; L9 (REQ-058), decided by `check_dae.py` in
    `evidence/dae.json`. Both are blockers and run on stage 1 only. D8
    defines the levels a label names.
  - `model.dae` is an input and is graded by reading it. The evaluator does
    not start SketchUp.
  - P2: the deciding set leaves out the levels T8 confirms as named, so
    `check_terrain.py` now also reads `evidence/review.json` and
    `check_review.py` runs before it. No existing criterion ID, script,
    evidence file or evidence field was renamed or removed.
  - Proposed contract field: `survey.level_label_reach_m`.
- **0.3.1** (2026-12-19): Contract template 0.5.0 has `stage`,
  `tolerances.flat_gradient` and `survey.line_level_reach_m`, so P4, P11,
  P12, T7 and X2 cite them as ordinary contract fields. The fallback for a
  contract that lacks one is unchanged and stated once each: D0 (stage), P4
  "Unknown when" (slope), D7 (reach). Open questions 2 and 5 reworded: the
  pipeline now writes retaining walls to a layer of their own, which T6
  already expects. No criterion, script, evidence file or evidence field was
  renamed.
- **0.3.0** (2026-12-19): Revised for requirements 0.3.0, contract template
  0.4.0 and the two-stage delivery. No ID was renumbered or retired.
  42 criteria: 24 blocker, 17 major, 1 advisory. 32 run on a stage 1 job
  (20 blocker, 12 major) and 32 on a stage 2 job (17 blocker, 14 major,
  1 advisory).
  - Every criterion has a `Stage` field. A criterion of the other stage is
    not run and has no row in the verdict (gate rule 1). The job's stage is
    the proposed contract field `stage`, read from the model file until it
    exists.
  - Stage 1 is measured on `model.dxf`, read by `read_model.py`. Drawing
    entities are joined to scene features by geometry (D3), since a drawing
    entity carries no attribute. The job folder is a path and may lie
    outside the repository.
  - Scripts regrouped: `check_features.py` replaces `check_positions.py`,
    `check_grounding.py` and `check_dimensions.py`; `check_drawing.py`
    replaces `check_budget.py` in stage 1.
  - New criteria: G5 (REQ-006), P9 (REQ-026), P10 (REQ-027), P11 (REQ-028),
    P12 (REQ-029), P13 (REQ-057), L7 (REQ-056), L8 (REQ-042), T5 (REQ-013),
    T6 (REQ-056, REQ-014), T7 (REQ-039).
  - P4 tests slope, as REQ-022 now says, against the proposed field
    `tolerances.flat_gradient`, and no longer accepts a level area on the
    scene file's word.
  - P5: class lists follow REQ-040; a point beyond the terrain is counted,
    not failed. The test that a line is a terrain edge moved from P5
    (blocker) to P11 (major), because REQ-028 asks for it only between
    marked levels.
  - P2: a level inside a building outline, or one no triangle within the
    gap could reach, is left out of the deciding set by rule.
  - P3 and X4 are `not_applicable` when `validation.holdout_fraction` is
    zero; the P3 row then states which independent test exists. X3 and X4
    are `unknown` for the evaluator's environment while the holdout selector
    does not exist.
  - X1 fails on a change of tolerances only, as REQ-061 says; X1 and X2
    compare with the first round evaluated instead of round 1.
  - REQ-030 is retired: removed from C1, P1, P5, L1 and T2, and buildings
    are no longer a solid class. REQ-070 is listed as not evaluated.
    `model.dae` (D-28) is not graded.
  - G1 adds the written unit; G2 is measured on the scene frame; G4 and C3
    read the scene's new lists; C1 expects only usable entity types.
- **0.2.0** (2026-12-19): Revised for requirements 0.2.0, contract 0.2.0 and
  the new scene and verdict schemas. 31 criteria: 18 blocker, 12 major,
  1 advisory. Every criterion gained "Not applicable when" and
  `unknown_cause`; unknowns that no rebuild can clear give `ESCALATE` at
  once (REQ-068); P3 decides below the minimum checkpoint count and marks
  the row `indicative`; G4 raised from advisory to major; dedicated contract
  fields replaced the stand-ins of 0.1.0.
- **0.1.0** (2026-12-19): First version, derived from requirements 0.1.0.
  31 criteria: 18 blocker, 11 major, 2 advisory. IDs G1, C1 to C3, P1 to P5,
  L1, T1, T2, M1 and V1 keep the meaning they have in the research report's
  table. The report's L2 is split into L2, L3 and L4; its L3 is L5 and L6;
  its P4 is split into P4 (major) and P6 (blocker).
