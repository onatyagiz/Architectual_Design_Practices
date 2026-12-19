---
spec_version: 0.2.0
requirements_version: 0.2.0
status: draft
---

# Evaluator specification: survey to SketchUp site model

This file is the only source of grading rules for the `site-model-evaluator`
agent. Follow it as written. Where it is silent, the result is `unknown`, not
a judgement call. Requirements are cited by ID from `specs/requirements.md`
and are not restated here. Every tolerance and budget is read from the job
contract at `jobs/<job-id>/contract.yaml`; this file contains none.

Status `draft` means: no audit script exists yet, no fixture has been run, and
the thresholds have not been calibrated. Do not use this version on a real job
until the fixture suite in "Calibration and regression fixtures" passes.

## Purpose and scope

### What is graded

One saved model, `jobs/<job-id>/round-<n>/build/model.skp`, measured against
three external references: the survey file named by `survey.file`, read by the
evaluator's own parser; the job contract; and the confirmed layer map named by
`classification.layer_map`.

The scene file and the build log are the builder's claims. They are used to
join model objects to source entities and to read declarations. No criterion
passes on either alone when the same quantity can be measured on the model.

### What is not graded

- How the builder worked: its transcript, its reasoning, its code.
- Whether the survey is correct. The survey is ground truth.
- Appearance beyond the advisory screen in V1.
- Anything `specs/requirements.md` lists as out of scope.
- Requirements that cannot be observed in the evaluator's inputs. They are
  listed in "Requirements not evaluated on the model".

### Requirements tested in part

A criterion cites each of these requirements, but no criterion covers the
clause in the second column. A `pass` says nothing about that clause.

| Requirement | Clause not covered | Why | Who checks it instead |
|---|---|---|---|
| REQ-010 | Rule and confidence for entities that are not in a feature | The scene file records them for features only | Pipeline tests |
| REQ-012 | Stop and ask when the ceiling is exceeded | The user's answer is not recorded anywhere | Orchestrator |
| REQ-024 | Decimation was needed; comparison with the undecimated mesh | The undecimated mesh is not saved; P2 compares the decimated mesh with the source levels | Pipeline tests |
| REQ-025 | Contours re-joined at labels | Pipeline behaviour, not visible in the model | Pipeline tests |
| REQ-031 | Wall thickness realised in geometry | No measurement rule holds for both centre-line and face-line placement | Nobody yet |
| REQ-033 | Scaling from stem diameter | Not measurable on a 2D face-camera tree | Nobody yet |
| REQ-061 | Contract existed and validated before the first build | The evaluator first runs after the build | Orchestrator (skill steps 1 and 3) |
| REQ-063 | The evaluator read nothing else; the builder left protected paths alone | The evaluator cannot observe its own launch, and REQ-063 does not let it read the orchestrator's digest file | Orchestrator (skill step 5) |
| REQ-067 | Parameters unchanged | X4 compares the digest the builder wrote in the scene file; the parameters themselves are not an input | Pipeline tests |
| REQ-069 | Validated before the SketchUp build started | G1 validates the scene file after the build | Pipeline tests |

## Inputs and independence

### Files the evaluator may read

Paths are relative to `jobs/<job-id>/` unless they start at the repository
root. This is the list in REQ-063 plus the evaluator's own rules and scripts.

| File | Used for |
|---|---|
| `contract.yaml` | Every threshold |
| the file named by `classification.layer_map` | The expected class of each source entity |
| the file named by `survey.file`, and `survey.tree_schedule` when set | Ground truth |
| `holdout.json` | Levels withheld from a validation build; written by `evaluator/select_holdout.py` |
| `round-<n>/build/scene.json` | Joins and declarations (claims) |
| `round-<n>/build/build-log.json` | Three listed facts (D4), as claims |
| `round-<n>/build/model.skp` | The artefact under test; read once, to copy it |
| `round-<k>/eval/` for k < n | The evaluator's own earlier verdicts and evidence |
| `specs/evaluator-spec.md`, `contracts/schemas/`, `evaluator/` | Rules, schemas, scripts |

### Files the evaluator must not read

The builder's transcript or reply; `pipeline/` and `sketchup/`; earlier
rounds' `build/` folders; `protected.sha256`; anything else not in the table.
If a script needs a file that is not in the table, the criterion is `unknown`.
Do not substitute another file.

### Hashed working copy

1. Copy `round-<n>/build/model.skp` to `round-<n>/eval/model.skp`.
2. Record the SHA-256 of both in `evidence/inputs.json`. The value for the
   copy is `model_sha256` in the verdict.
3. Open only the copy. No script saves it. The in-application audit runs
   inside one operation that is aborted, and records `Model#modified?`.
4. After the last check, hash both files again. X2 compares the values.

A repeat evaluation of the same round (after an `ESCALATE` caused by the
evaluator's environment) replaces everything in `round-<n>/eval/`.

### How the orchestrator checks the builder's boundary

Before round one the `survey-to-3d` skill writes a digest of `evaluator/`,
`specs/`, `contracts/` and the job contract to `protected.sha256`. It
recomputes the digest after every builder run and voids the round when it
differs. The evaluator does not read that file. It keeps its own record:
`evaluator/checks/prepare_inputs.py` writes a digest of the same three folders
and the contract hash to `evidence/inputs.json` each round, and X1 and X2
compare them with round 1.

### Build kind and round

The orchestrator gives the round number `n` and the build kind (`validation`
or `delivery`). X3 checks that the scene file states the same kind, and X4
checks that a delivery build follows a validation round that passed.

## Evidence pipeline

All output goes to `jobs/<job-id>/round-<n>/eval/`. Evidence paths in this
file are relative to that folder. Every script records its command line in
its output file.

### Inspection routes

| Route | What it is | Used by |
|---|---|---|
| A. In-application audit | `evaluator/checks/audit_model.rb`, run inside desktop SketchUp on the copy, read-only. Reports what SketchUp says (solid test, tags, definitions, attributes, units) and dumps geometry | Every criterion that measures the model |
| B. Exported mesh, checked outside | `evidence/mesh/model.obj`, written by the audit script from its geometry dump, checked with trimesh and val3dity | L1, L2, L3, L4 |
| C. Fixed-camera images | `evaluator/checks/capture_views.rb`, after the audit | V1 only |

Route B uses a mesh written by the evaluator's script, not SketchUp's OBJ
exporter, because it is not known whether the native exporter keeps group
names (see Open questions).

### Order of checks

Run every step even when an earlier one fails, so that one round returns all
findings. A step whose input is missing writes `unknown` results.

1. `evaluator/checks/prepare_inputs.py`: copy and hash the model; hash the
   contract and the protected folders; validate `contract.yaml` and
   `scene.json` against their schemas; store the scene snapshot X4 needs
   (`pipeline_parameters_sha256`, `terrain.decimated`, and for each feature
   its `id`, `class`, `source.handles`, `dimensions` and `geometry.points`).
   Writes `evidence/inputs.json`.
2. `evaluator/checks/survey_index.py` (D2). Writes
   `evidence/survey_index.json`.
3. `evaluator/checks/audit_model.rb` in SketchUp (D3). Writes
   `evidence/model_audit.json` and `evidence/mesh/model.obj`.
4. `evaluator/checks/capture_views.rb` in SketchUp. Writes
   `evidence/images/`.
5. The Python checks under `evaluator/checks/`, in this order:
   `check_process.py`, `check_intake.py`, `check_completeness.py`,
   `check_terrain.py`, `check_positions.py`, `check_grounding.py`,
   `check_solids.py`, `check_structure.py`, `check_dimensions.py`,
   `check_budget.py`.
6. The visual screen (V1). Writes `evidence/visual_review.json`.
7. `evaluator/gate.py`: re-hash the model files, apply "Gate logic", write
   `verdict.json`, validate it against the verdict schema.

### When two routes disagree

L1 and L3 are measured on routes A and B. An object passes only when both
routes pass it. When they disagree the object fails, it is listed in
`evidence/solids.json` under `route_disagreement`, and the feedback names the
route that failed. Do not choose the route that passes. An image never
changes a code result.

### D1. Frames and units

- Evidence files are in metres.
- Survey frame: DXF coordinates multiplied by the drawing-unit factor.
- Model frame: SketchUp world coordinates converted from inches to metres.
- Survey coordinate = model coordinate + scene `origin_offset`, in X, Y, Z.
- "Plan distance" is distance in X and Y only.
- Drawing unit: `survey.drawing_units` when it is not null; otherwise the DXF
  header variable `$INSUNITS` when it is 1 (in), 2 (ft), 4 (mm), 5 (cm) or
  6 (m); otherwise undetermined.

### D2. Survey index

`evaluator/checks/survey_index.py` reads the survey file itself and never
reads `scene.json`. A DWG is first converted to DXF into `eval/` by the
evaluator's own converter call. A PDF cannot be indexed in this version.

For every model-space entity (an INSERT is one entity; entities inside block
definitions are not indexed) it records:

- `handle`, DXF type, layer, block name, text content, attributes.
- `geometry_bearing`: true for LINE, LWPOLYLINE, POLYLINE, CIRCLE, ARC,
  ELLIPSE, SPLINE, POINT, INSERT, 3DFACE, SOLID and HATCH; false otherwise.
- Defining vertices in the survey frame: LINE end points; polyline vertices
  (bulges kept); CIRCLE, ARC and ELLIPSE centre; SPLINE start and end;
  POINT and INSERT position; 3DFACE and SOLID corners; HATCH boundary
  vertices. The true curve of each entity is kept for distance tests.
- `derived_class`: the confirmed layer map's `block_rules`, then its `rules`,
  applied in file order; the first match wins. Names are compared upper-cased
  with spaces and underscores replaced by `-`. `exact` matches the whole
  name, `prefix` the start, `keyword` any substring. The result is a class
  named in the layer map, or `unresolved`. The evaluator does not apply
  `geometric_heuristics`.

| Class group | Classes |
|---|---|
| Terrain input | `contour_major`, `contour_minor`, `spot_level`, `breakline` |
| Feature | `building`, `wall`, `retaining_wall`, `fence`, `hedge`, `tree`, `road`, `kerb`, `paving`, `water`, `boundary`, `service` |
| Solid | `building`, `wall`, `retaining_wall` |
| Thick | `wall`, `retaining_wall`, `fence` (dimension `thickness`); `hedge`, `kerb` (dimension `width`) |
| Stitched | `building`, `wall`, `retaining_wall`, `road`, `kerb`, `paving` |
| Placed | `tree`, `fence`, `hedge`, `service`, and `boundary` (see Open questions) |

Levels. The index lists each level it recovers from a terrain-input entity as
`{handle, kind, x, y, z, encoding}`, trying these encodings in order:

- `3d-geometry`: a vertex or position with Z not equal to zero.
- `elevation-property`: an LWPOLYLINE or 2D POLYLINE with a non-zero
  elevation; every vertex takes it.
- `block-attribute`: an INSERT with exactly one attribute whose tag,
  upper-cased, is ELEV, ELEVATION, LEVEL, LVL, Z or HEIGHT and whose value is
  a decimal number; or, when no tag matches, exactly one attribute with a
  decimal value. More than one candidate gives no level.
- `text`: a TEXT or MTEXT of derived class `spot_level` whose content,
  stripped of white space, matches `^[+-]?[0-9]+\.[0-9]+$`, paired with a
  POINT, INSERT or CIRCLE of derived class `spot_level` when each is the
  other's nearest candidate in plan.

`kind` is `spot`, `contour_vertex` or `breakline_vertex`. `encodings` is the
set of encodings that produced a level.

### D3. Model audit

`evaluator/checks/audit_model.rb` writes `evidence/model_audit.json` with:

- SketchUp version, the model's length unit, the CRS record (EPSG code and
  base point) when the version exposes `Model#crs_location`, the path of the
  opened file, and `Model#modified?` at the end of the audit.
- Root: counts of loose edges, loose faces and other loose entities.
- Tags, materials and definitions, each with a use count.
- `terrain`: every top-level group or component instance whose tag is
  `class_tags.terrain`.
- `features`: every group or component instance, at any depth, that carries
  an attribute dictionary named `survey_source`.
- `unattributed`: every other group or component instance that is not an
  ancestor of a feature or of the terrain.
- For each of those: entity kind (group or component instance), name, tag,
  definition name, instance origin, attributes, the SketchUp solid test
  (`ComponentDefinition#manifold?`, or `null` when the version lacks it), and
  its geometry in the model frame: vertices, edges, and faces with outer
  loop, inner loops, front-face normal and the triangulation from
  `Face#mesh`.
- Expanded totals: faces, edges, and component instances (groups excluded),
  counting definition geometry once per instance.

`evidence/mesh/model.obj` holds one `o` object per feature (named by
`feature_id`) and one per terrain entity, in the model frame, each face wound
counter-clockwise when seen from its SketchUp front side.

### D4. Joins, `survey_source` and the build log

A model feature is joined to a scene feature by `feature_id` and to source
entities by `handles`. Neither the `survey_source` dictionary nor the build
log has a schema, so the key names below are proposals of this spec (see Open
questions).

| `survey_source` key | Type | Content |
|---|---|---|
| `feature_id` | string | The scene feature's `id` |
| `handles` | array of strings | Source DXF handles |
| `layer` | string | Source layer |
| `class` | string | A feature class of D2 |
| `rule` | string | The classification rule that matched |
| `dimensions` | JSON text | The scene feature's `dimensions` object, unchanged: names `height`, `thickness`, `width`, `crown_diameter`, `stem_diameter`, `water_level`; each with `value` in metres, `provenance` and `source` |

| `build-log.json` key | Type | Read by |
|---|---|---|
| `degraded` | boolean | G3 |
| `assumed_dimensions` | array of `<feature_id>:<dimension>` | T2 |

| Class | Dimension and its contract default |
|---|---|
| `building` | `height`: `defaults.building_height_m` |
| `wall`, `retaining_wall` | `height`: `defaults.wall_height_m`; `thickness`: `defaults.wall_thickness_m` |
| `fence` | `height`: `defaults.fence_height_m`; `thickness`: `defaults.fence_thickness_m` |
| `hedge` | `height`: `defaults.hedge_height_m`; `width`: `defaults.hedge_width_m` |
| `kerb` | `width`: `defaults.kerb_width_m` |
| `tree` | `height`: `defaults.tree_height_m`; `crown_diameter`: `defaults.tree_crown_diameter_m` |

### D5. Terrain sampling

`zT(x, y)` is the elevation of the audit's terrain mesh at a plan position in
the model frame: the value of the plane of the terrain face whose plan
projection contains the point, boundary included within
`tolerances.horizontal_m`. When several faces contain the point, the mean of
their values is used. When none does, the result is `outside`. `zT` is
defined only when P6 passes.

A "plan cluster" of a feature is the set of its model vertices within
`tolerances.horizontal_m` of each other in plan. Its "base vertex" is its
lowest vertex. A "base edge" joins two base vertices.

A segment ab is "matched in the terrain within d" when the terrain mesh has a
chain of edges from a terrain vertex within d of a to one within d of b, and
every vertex of the chain lies within d of segment ab. Distances are in 3D.
The terrain may divide the segment into several edges.

### D6. Result records and common rules

Every check writes, for each criterion it decides, a record with `id`,
`status`, `measured`, `threshold`, `affected`, and for `unknown` a
`reason_unknown` sentence and an `unknown_cause`. `measured` holds a total, a
breakdown `by_class`, a breakdown `by_object` (feature ID or source handle),
and the sample size `n` beside every statistic.

- `pass` or `fail` needs the evidence file to exist.
- `not_applicable` is used only as a criterion's "Not applicable when" says.
- When some objects could not be measured: `fail` if a measured object fails;
  otherwise `unknown`.
- A threshold is compared exactly as written. A value that misses it by any
  amount fails.

Common unknowns. Every criterion is `unknown` in these cases, with this
cause; "Unknown when" lists only what a criterion adds.

| Case | `unknown_cause` |
|---|---|
| `scene.json`, `build-log.json` or `model.skp` is missing or unusable when the Method reads it, or a `survey_source` record cannot be parsed | `builder-input` |
| The contract, the survey file, the layer map, the tree schedule or `holdout.json` is missing or unreadable when the Method reads it | `undecidable` |
| The Method uses the survey index and the drawing unit is undetermined or the input is a PDF | `undecidable` |
| A script, SketchUp, a converter or a tool the Method names cannot run, or the evidence file is absent | `evaluator-environment` |
| A criterion the Method depends on did not pass | `builder-input` when that criterion failed; otherwise that criterion's cause |

## Criteria

IDs are grouped by category: G intake, C completeness, P positional accuracy,
L logical consistency, T thematic accuracy, M budget, X process, V visual.
IDs are never renumbered.

"Contract fields" lists what a criterion's own Method reads. Fields read
through a shared definition are listed here once: `survey.drawing_units`
(D1); `survey.file` and `classification.layer_map` (D2, the survey index);
`tolerances.horizontal_m` (D5, `zT` and plan clusters).

### G1 — Intake record matches the survey

- **Requirements:** REQ-002, REQ-003, REQ-069
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** Six conditions. (1) `scene.json` validates against
  `contracts/schemas/scene.schema.json`. (2) The SHA-256 of the survey file
  equals scene `source.sha256`. (3) Scene `job_id` equals the contract's
  `job_id`. (4) Scene `source.drawing_units` names the drawing unit of D1.
  (5) The set `encodings` of D2 is not empty and contains scene
  `source.elevation_encoding`; an empty set means the model was built from a
  survey with no recoverable level. (6) When `survey.vertical_datum` is not
  null, scene `source.vertical_datum` equals it.
- **Threshold:** 100% of the conditions hold.
- **Basis:** Design proposal, no published anchor. The order of encodings
  follows the research report's intake section.
- **Contract fields:** `job_id`, `survey.file`, `survey.drawing_units`,
  `survey.vertical_datum`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** which conditions failed; for (4) both units; for
  (5) the encodings found, the one stated, and the count of terrain-input
  entities with no level, by layer; for (6) both datum strings. Likely
  causes: stale scene file, wrong unit, levels lost on export.

### G2 — Local origin and stored offset

- **Requirements:** REQ-004
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) Ds is the largest plan distance from the DXF origin to a
  defining vertex whose derived class is not `ignore`. When Ds exceeds
  `intake.max_origin_distance_m`, the largest plan distance from the model
  origin to a model vertex must not exceed it. (2) Anchor pairs: each
  defining vertex of a geometry-bearing entity claimed by a feature of class
  `building`, `tree`, `boundary`, `service`, `road`, `paving` or `water`,
  with the nearest model vertex of that feature in plan (for a tree, the
  instance origin). When there is no such feature, each spot level and
  contour vertex with the nearest terrain vertex in plan. The residual of a
  pair is survey position minus (model position plus offset), in X and Y.
  The length of the component-wise median residual must not exceed
  `tolerances.horizontal_m`.
- **Threshold:** model extent ≤ `intake.max_origin_distance_m` when the
  survey exceeds it; median residual ≤ `tolerances.horizontal_m`.
- **Basis:** The distance is a contract placeholder; no vendor figure
  exists. The residual tolerance is anchored to the val3dity snap tolerance.
- **Contract fields:** `intake.max_origin_distance_m`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** never
- **Unknown when:** there is no anchor pair (`undecidable`).
- **Feedback must state:** Ds, the model extent, the scene offset, the
  median residual vector and the number of pairs. Likely causes: geometry
  left at survey coordinates, offset applied twice or with the wrong sign,
  unit factor applied to the offset.

### G3 — Degraded input is declared

- **Requirements:** REQ-005
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) Scene `source.degraded` is true when the survey file has
  the extension `.pdf`, and absent or false otherwise. (2) When the
  extension is `.pdf`, `intake.accept_degraded_pdf` is true. (3) The build
  log's `degraded` value (absent counts as false) equals the scene's. For a
  PDF input every criterion that uses the survey index is `unknown`.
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
- **Category:** intake
- **Severity:** major
- **Decided by:** code
- **Method:** For each contour entity with a level e, r = e modulo
  `survey.contour_interval_m`. The contour is off-interval when the smaller
  of r and (interval − r) exceeds `tolerances.level_match_m`, and mixed when
  its vertex levels differ by more than `tolerances.level_match_m`. Count A:
  off-interval or mixed contours whose handle is in scene
  `terrain.inputs.contours` (used without being reported). An entry of scene
  `excluded_outliers` is confirmed when its handle is an off-interval or
  mixed contour. Count B: entries that are not confirmed. B is reported and
  does not decide this criterion; P2 keeps unconfirmed exclusions in its
  deciding set.
- **Threshold:** A = 0, with `tolerances.level_match_m` as the interval
  test.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `survey.contour_interval_m`,
  `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Not applicable when:** the survey has no contour with a level and the
  scene lists no excluded outlier.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each off-interval or mixed contour by handle and
  layer, with its level, the nearest interval multiple, and whether it was
  used or excluded; each unconfirmed exclusion with the builder's reason and
  the words "not confirmed by the interval test; a person must accept it".

### C1 — Omission: every source entity in a feature class is in the model

- **Requirements:** REQ-037, REQ-030, REQ-036
- **Category:** completeness
- **Severity:** blocker
- **Decided by:** code
- **Method:** For each feature class k, the expected set is every
  geometry-bearing entity whose derived class is k. An entity is found when
  a model feature has `survey_source` `class` k and lists the entity's
  handle. The share for k is found ÷ expected. Reported without deciding:
  `unresolved` entities that a feature claims (`heuristic_claims`, by
  class), and annotation entities in a feature class that no feature claims
  (`unclaimed_annotations`, by layer). The verdict's `per_class` takes
  `expected` and `found` from this check.
- **Threshold:** share = 100% for every feature class with an expected
  entity.
- **Basis:** Design proposal, no published anchor. Per-class reporting
  follows Biljecki et al. 2016: a total hides concentrated failures.
- **Contract fields:** `classification.layer_map`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Not applicable when:** no entity in the survey has a feature class.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** per class, expected and found; each missing
  entity by handle, layer, DXF type and survey coordinates of its first
  vertex; and the ID and class of a feature of another class that claims
  it. Likely causes: entity dropped in conditioning, built under a class
  other than the confirmed one, handle not written to `survey_source`.

### C2 — Commission: nothing in the model without a source

- **Requirements:** REQ-037
- **Category:** completeness
- **Severity:** blocker
- **Decided by:** code
- **Method:** Count A: groups and component instances in the audit lists
  `features` and `unattributed` that hold geometry, whose name is not an
  entry of `context_entities` (exact match), and that have no
  `survey_source` or none of whose handles is in the survey index. Count B:
  features all of whose geometry-bearing handles have derived class
  `ignore`. Count C: for each handle claimed by more than one feature, the
  claims beyond the first. Count D: loose edges plus loose faces at the
  model root.
- **Threshold:** A + B + C + D = 0.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `context_entities`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** A, B, C and D; each offending object by name,
  entity path, tag and bounding-box centre in survey coordinates; for C the
  handle and every feature that claims it. Likely causes: feature built
  twice, helper geometry left in, context object not declared, an ignored
  layer modelled.

### C3 — Unclassified source entities

- **Requirements:** REQ-010, REQ-012
- **Category:** completeness
- **Severity:** major
- **Decided by:** code
- **Method:** A handle is accounted for when it is in one of these: the
  handles of a model feature; scene `terrain.inputs`; a `source_handles`
  list of scene `terrain.breaklines`; scene `withheld_levels`; scene
  `excluded_outliers`; a `handles` list of scene `unclassified`. Count A:
  model-space entities whose derived class is not `ignore` and that are not
  accounted for. Count B: handles in scene `unclassified` that are also in
  another of those lists. Count D: scene `unclassified` entries whose
  `count` differs from the length of `handles`, or whose `layer` is not the
  DXF layer of every handle. U is the number of handles in scene
  `unclassified` plus A. N is the number of model-space entities. The share
  is U ÷ N.
- **Threshold:** A = 0; B = 0; D = 0; share ≤
  `classification.max_unclassified_share`.
- **Basis:** The ceiling is a contract placeholder; no published figure
  exists.
- **Contract fields:** `classification.max_unclassified_share`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Not applicable when:** never
- **Unknown when:** N is zero (`undecidable`).
- **Feedback must state:** A, B, D, U, N, the share and the ceiling; the
  unaccounted entities by handle, layer and DXF type; U by layer. Likely
  causes: layer missing from the confirmed map, entity dropped without
  being listed.

### P1 — Horizontal fidelity of features

- **Requirements:** REQ-030, REQ-031, REQ-032, REQ-033, REQ-034
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** For each feature: S is the defining vertices of the
  geometry-bearing entities it claims, in the model frame; M its model
  vertices; O the polyline or polygon through scene `geometry.points`; t =
  `tolerances.horizontal_m`; w the `thickness` or `width` in its
  `survey_source` for a thick class (D2), and zero when the entry is absent
  or T2 rule (b) or (c) rejects it. Distances are plan distances. (a)
  Coverage. `tree`, `service`: every claimed INSERT and POINT position (when
  there is none, the centre of the smallest claimed CIRCLE) is within t of
  the instance origin, or of the bounding-box centre of a group. `building`,
  `road`, `paving`, `water`, `boundary`: every vertex in S is within t of a
  vertex in M. Thick classes: every vertex in S is within t of the plan
  footprint of the feature (the union of the plan projections of its faces,
  or of its edges when it has no face). (b) Containment, all classes except
  `tree` and `service`: every vertex in M is within t + w of O, or inside O
  when the scene geometry type is `polygon` and the class is `road`,
  `paving` or `water`. (c) Scene outline: every scene point is within t of
  the true geometry of the claimed entities. A failing point is a violation,
  except for `road`, `kerb` and `paving`, where it is reported as a
  `closing_point`. (d) Curves, all classes except `tree` and `service`: for
  each claimed arc, circle or bulged polyline segment of radius r, order the
  feature's plan clusters within t + w of the curve by angle about its
  centre and take the largest angular gap g over the curve's span (a full
  circle wraps round). The sag is r × (1 − cos(g ÷ 2)). Ellipses and splines
  are not measured for (d).
- **Threshold:** 0 violations of (a), (b) or (c) at
  `tolerances.horizontal_m`; every sag ≤ `tolerances.curve_chord_m`.
- **Basis:** Geometry is copied, not estimated; the horizontal default is
  anchored to the val3dity snap tolerance. The chord tolerance is a design
  value with no published anchor.
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.curve_chord_m`
- **Script:** `evaluator/checks/check_positions.py`
- **Evidence:** `evidence/positions.json`
- **Not applicable when:** the model has no feature.
- **Unknown when:** a feature has no scene feature with its `feature_id`
  (that feature is not measured; `builder-input`).
- **Feedback must state:** each failing feature by ID, class and name; which
  of (a) to (d) failed; the largest distance or sag and the survey
  coordinates where it occurs; the common residual vector when every vertex
  is shifted alike. Likely causes: feature moved or rotated, vertex dropped
  or merged, arc segmented too coarsely or off the curve, wall offset to the
  wrong side.

### P2 — Terrain fit at the levels used in the build

- **Requirements:** REQ-021, REQ-024
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The deciding set is every level in the survey index, except
  the handles in `holdout.json` on a validation build, and except the
  exclusions G4 confirms. The residual of a level is zT at its plan position
  plus the Z of scene `origin_offset`, minus the survey level. The tolerance
  is `tolerances.terrain_fit_m` when scene `terrain.decimated` is absent or
  false and `tolerances.terrain_decimation_m` when it is true. A level whose
  zT is `outside` is a violation. Report n, the largest absolute residual
  and the root mean square, in total and by kind, labelled "fit". These
  figures show that the mesh honours the survey. They are not accuracy
  figures.
- **Threshold:** every absolute residual ≤ `tolerances.terrain_fit_m`
  (undecimated) or ≤ `tolerances.terrain_decimation_m` (decimated); 0 levels
  outside the mesh.
- **Basis:** The undecimated value is a copy tolerance anchored to the
  val3dity snap tolerance. The decimated value follows the RICS rule that a
  point interpolated from a terrain model stays within twice the height
  band; reading that as a decimation limit is a design proposal.
- **Contract fields:** `tolerances.terrain_fit_m`,
  `tolerances.terrain_decimation_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** P6 does not pass; the deciding set is empty
  (`undecidable`).
- **Feedback must state:** which tolerance applied; n; each violating level
  by handle, kind, survey coordinates, survey level, mesh level and signed
  residual; whether the residuals share one sign and size or cluster in one
  area; which violating levels the builder had excluded. Likely causes:
  vertical offset or unit error, level left out, decimation beyond
  tolerance, mesh trimmed inside the surveyed area, stitching moved terrain
  vertices.

### P3 — Terrain accuracy at withheld levels

- **Requirements:** REQ-023
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The checkpoints are the levels whose handles are in
  `holdout.json`; n is their number. Leak count: checkpoints with a terrain
  vertex within `tolerances.horizontal_m` in plan while no source vertex
  that is not withheld lies that close. The error of a checkpoint is zT at
  its plan position plus the Z of scene `origin_offset`, minus the survey
  level. RMSE is the root mean squared error; MAX the largest absolute
  error. The criterion fails when the leak count is above zero, a checkpoint
  is `outside` the mesh, MAX exceeds `tolerances.terrain_max_error_m`, or
  RMSE exceeds `tolerances.terrain_rmse_m`; otherwise it passes. When n is
  below `validation.min_checkpoints_for_claim` the same comparison decides,
  the row's `indicative` is true, and neither the verdict nor the
  evaluator's reply claims compliance with an accuracy standard. Always
  report n beside RMSE and MAX.
- **Threshold:** RMSE ≤ `tolerances.terrain_rmse_m`; MAX ≤
  `tolerances.terrain_max_error_m`; leak count = 0; 0 checkpoints outside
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
  missing as breaklines, flat triangles between contours, contour mis-joined
  across a label, withheld level used in the build.

### P4 — No flat triangles outside level areas

- **Requirements:** REQ-022
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** A terrain triangle is flat when its highest and lowest vertex
  differ by no more than `tolerances.level_match_m`. A polygon in scene
  `terrain.level_areas` is accepted only when at least one survey level lies
  inside it or within `tolerances.horizontal_m` of its boundary, and all
  such levels agree within `tolerances.level_match_m`. Count flat triangles
  whose centroid is neither inside an accepted level area nor inside the
  plan outline of a `water` feature. Report, without deciding on it, the
  number of interior terrain vertices lower than every vertex they share an
  edge with and with no survey level within `tolerances.horizontal_m` in
  plan (pits).
- **Threshold:** 0 flat triangles outside accepted level areas, with
  `tolerances.level_match_m` as the test for equal elevation.
- **Basis:** Gold and Dakowicz (ISPRS 2002): skeleton points remove all flat
  triangles from a contour TIN. The acceptance rule for a level area is a
  design proposal, no published anchor.
- **Contract fields:** `tolerances.level_match_m`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** P6 does not pass.
- **Feedback must state:** the count and plan area; the flat triangles
  grouped by level, with the survey coordinates of each group's centre; each
  level area not accepted and the levels that disagree inside it. Likely
  causes: no skeleton or ridge and valley points, spot levels inside a
  closed contour not used, level area declared without survey support.

### P5 — Objects sit on the terrain

- **Requirements:** REQ-040, REQ-030, REQ-032, REQ-034, REQ-036
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** s = `tolerances.grounding_stitched_m`; p =
  `tolerances.grounding_placed_m`. A gap is model Z minus zT at the same
  plan position: positive floats, negative is sunk. `building`, `wall`,
  `road`, `kerb`, `paving`: at the base vertex b of every plan cluster, (i)
  the absolute gap is at most s, (ii) a terrain vertex lies within s of b in
  3D, and (iii) every base edge of a `building` or `wall`, and every
  boundary edge of a `road`, `kerb` or `paving` surface (an edge with
  exactly one adjacent face in the feature), is matched in the terrain
  within s (D5). `retaining_wall`: at every plan cluster, zT lies between
  the lowest vertex minus s and the highest vertex plus s, because one face
  of a retaining wall is buried by design. `tree`: the absolute gap between
  the lowest world vertex of the instance and zT at the instance origin is
  at most p. `fence`, `hedge`: the absolute gap is at most p at the base
  vertex of every plan cluster and at every plan crossing of the scene
  outline with a terrain edge, where the feature's Z is its lowest point on
  the vertical through the crossing. `service`, `boundary`: the absolute gap
  of every vertex is at most p. A vertex whose zT is `outside` is a
  violation. `water` is measured in P8.
- **Threshold:** 0 objects with a violation; stitched gaps ≤
  `tolerances.grounding_stitched_m`; placed gaps ≤
  `tolerances.grounding_placed_m`.
- **Basis:** Shared terrain edges follow the terrain-intersection method of
  Yan et al. (ISPRS Annals 2019). Both numeric values are design proposals
  with no published anchor.
- **Contract fields:** `tolerances.grounding_stitched_m`,
  `tolerances.grounding_placed_m`
- **Script:** `evaluator/checks/check_grounding.py`
- **Evidence:** `evidence/grounding.json`
- **Not applicable when:** the model has no feature other than `water`.
- **Unknown when:** P6 does not pass; a feature's class is not a feature
  class of D2 (that feature is not measured; `builder-input`).
- **Feedback must state:** each failing object by feature ID, class and
  name; the rule that failed; the largest signed gap and the survey
  coordinates where it occurs; whether every base vertex has the same gap.
  Likely causes: object placed before the terrain was re-triangulated,
  outline not inserted as a terrain constraint, base set to one level on
  sloping ground, object outside the terrain extent.

### P6 — Terrain mesh integrity

- **Requirements:** REQ-020
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** Four conditions on the audit's `terrain` list (the entities
  tagged `class_tags.terrain`). (1) It holds exactly one entity. (2) Every
  face is a triangle with no inner loop. (3) Every front-face normal has a
  Z component above zero. (4) Single value in Z: for every terrain vertex
  and face centroid, at most one terrain face has a plan projection that
  contains the point at more than `tolerances.horizontal_m` from the face's
  plan boundary. P2, P3, P4, P5 and P7 depend on this criterion because zT
  is undefined when it fails.
- **Threshold:** 100% of the conditions hold: 0 missing or surplus terrain
  entities; 100% of faces are triangles; 100% of normals point up; 0 points
  covered twice, at `tolerances.horizontal_m`.
- **Basis:** The research report rates terrain shape as major; raising this
  part to blocker is a design proposal, no published anchor.
- **Contract fields:** `class_tags.terrain`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** which condition failed; for (1) the names and
  tags of the entities found; for (2) and (3) the face count and the survey
  coordinates of each group of offending faces; for (4) the survey
  coordinates of the overlap. Likely causes: terrain not tagged or nested in
  another group, faces left facing down, vertical faces at a retaining wall,
  overhang from mis-joined contours.

### P7 — Retaining walls appear in the terrain as paired breaklines

- **Requirements:** REQ-031
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each `retaining_wall` feature, take the `hard` entries of
  scene `terrain.breaklines` whose `source_handles` share a handle with it.
  A breakline is realised when every segment between consecutive points is
  matched in the terrain within `tolerances.grounding_stitched_m` (D5). The
  wall passes when it has at least two realised breaklines and two of them
  differ in Z by more than `tolerances.level_match_m` at a pair of nearest
  points.
- **Threshold:** 100% of retaining walls pass, with
  `tolerances.grounding_stitched_m` for the match and
  `tolerances.level_match_m` for the level difference.
- **Basis:** Design proposal, no published anchor. Paired breaklines are an
  engineering inference in the research report, not a published method.
- **Contract fields:** `tolerances.grounding_stitched_m`,
  `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Not applicable when:** the model has no `retaining_wall` feature.
- **Unknown when:** P6 does not pass.
- **Feedback must state:** each failing wall by feature ID and handles; the
  breaklines declared and realised; the first unmatched segment in survey
  coordinates. Likely causes: wall line used as one soft breakline,
  breaklines lost in decimation, handles not recorded in the scene file.

### P8 — Water surfaces are level at the surveyed water level

- **Requirements:** REQ-035
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each `water` feature read `water_level` from
  `survey_source`. It must be `measured` with a source that T2 rule (c)
  accepts; an `assumed` water level fails, because the contract has no
  default for it. Every vertex's Z plus the Z of scene `origin_offset` must
  be within `tolerances.level_match_m` of the value.
- **Threshold:** 100% of water features have every vertex within
  `tolerances.level_match_m` of a measured water level.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `tolerances.level_match_m`
- **Script:** `evaluator/checks/check_grounding.py`
- **Evidence:** `evidence/grounding.json`
- **Not applicable when:** the model has no `water` feature.
- **Unknown when:** a water feature has no `water_level` entry (that feature
  is not measured; `builder-input`).
- **Feedback must state:** each failing feature by ID; the water level and
  its source; the lowest and highest vertex level; the largest difference.
  Likely causes: surface draped on the terrain, level taken from a bank
  spot level, level assumed.

### L1 — Solids are closed and 2-manifold

- **Requirements:** REQ-053, REQ-030, REQ-031
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** For every feature of a solid class. Route A passes when the
  SketchUp solid test in the audit is true. Route B passes when, for the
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
  feature built twice, wall run through a building, overlapping outlines
  extruded separately.

### L5 — Model root and grouping

- **Requirements:** REQ-050, REQ-032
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

### T1 — Tags match the confirmed class

- **Requirements:** REQ-051, REQ-036
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** Four counts. (1) Features whose tag is not the `class_tags`
  entry of their expected class. The expected class is the derived class
  shared by the feature's geometry-bearing handles that have a feature
  class; when they disagree the feature is a mismatch; when none has a
  feature class, it is the `class` in `survey_source` and the feature is
  listed under `heuristic_class`. (2) Terrain entities whose tag is not
  `class_tags.terrain`. (3) Tags in the model that are not in `tags`, the
  built-in untagged layer excepted. (4) Purgeable items: tags with no
  entity, materials with no use, definitions with no instance.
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

- **Requirements:** REQ-030, REQ-031, REQ-033, REQ-038
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** t = `tolerances.dimension_m`. For each feature and each entry
  of its `survey_source` `dimensions`: (a) Required entries exist:
  `building` `height`; `wall`, `retaining_wall` and `fence` `height` and
  `thickness`; `hedge` `height` and `width`; `kerb` `width`; `tree` `height`
  and `crown_diameter`. (b) An `assumed` entry has `source`
  `contract:defaults.<field>` naming its default in D4, and its value equals
  that default within t. An assumed entry with no default in D4 fails. (c) A
  `measured` entry has a `source` of `handle:<handle>` or
  `schedule:<row>:<column>`. The handle names a TEXT, MTEXT or INSERT in the
  survey index whose text or attribute values contain a decimal number equal
  to the value within t, as written or after the drawing-unit factor; or a
  CIRCLE whose diameter equals the value within t. A schedule reference
  names a cell of the tree schedule holding such a number. Otherwise the
  entry fails as "measured without a verifiable source". (d) The geometry
  realises the value within t: building `height` is the highest minus the
  lowest vertex Z; wall, retaining-wall, fence and hedge `height` is the
  highest minus the lowest vertex Z in every plan cluster; tree `height` is
  the Z extent of the instance and `crown_diameter` the largest plan
  distance between two of its vertices. `thickness`, `width` and
  `stem_diameter` are not measured on geometry. (e) The set of assumed
  entries equals the set in the build log's `assumed_dimensions`. The
  verdict's `assumed_dimensions` lists every assumed entry as
  `<feature_id>:<dimension>=<value>` whatever the status.
- **Threshold:** 0 entries fail (a) to (e), at `tolerances.dimension_m`.
- **Basis:** Design proposal, no published anchor. The defaults are contract
  placeholders. The 0.8 m mean absolute error in Biljecki et al. 2017 is a
  benchmark for inferred building heights and is not a tolerance here.
- **Contract fields:** `tolerances.dimension_m`, `defaults`,
  `survey.tree_schedule`
- **Script:** `evaluator/checks/check_dimensions.py`
- **Evidence:** `evidence/dimensions.json`
- **Not applicable when:** the model has no feature.
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each failing entry by feature ID, class and
  dimension; its value, provenance and source; which of (a) to (e) failed;
  the contract default for (b); what was found at the source for (c); the
  measured extent for (d). Likely causes: default applied but marked
  measured, annotation read from the wrong text, instance scaled on one
  axis, height taken from the wrong ground level.

### T3 — Source attributes on every feature

- **Requirements:** REQ-052
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each feature, `survey_source` (keys as in D4) satisfies
  six conditions. (1) `feature_id` equals the `id` of exactly one scene
  feature. (2) `handles` is not empty and every entry is in the survey
  index. (3) `layer` is the DXF layer of the first handle. (4) `class` is a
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

### M1 — Model stays within its budgets

- **Requirements:** REQ-054
- **Category:** budget
- **Severity:** major
- **Decided by:** code
- **Method:** Compare the audit's expanded totals (D3) of faces, edges and
  component instances, and the number of materials in the model, with their
  budgets. Report the face count by class and for the terrain.
- **Threshold:** faces ≤ `budgets.max_faces`; edges ≤ `budgets.max_edges`;
  component instances ≤ `budgets.max_component_instances`; materials ≤
  `budgets.max_materials`.
- **Basis:** Contract placeholders. No vendor publishes a numeric limit.
- **Contract fields:** `budgets.max_faces`, `budgets.max_edges`,
  `budgets.max_component_instances`, `budgets.max_materials`
- **Script:** `evaluator/checks/check_budget.py`
- **Evidence:** `evidence/budget.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** each count with its budget and the excess; the
  face count by class and for the terrain; the objects with the most faces.
  Likely causes: terrain not decimated, 3D trees where the contract asks for
  2D, curves segmented finely.

### X1 — Contract is valid and unchanged

- **Requirements:** REQ-061
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) `contract.yaml` validates against
  `contracts/schemas/job-contract.schema.json`; count the schema errors. (2)
  Counted only above round 1: the SHA-256 of `contract.yaml` equals the
  contract hash in `round-1/eval/evidence/inputs.json`. The check reads the
  whole file and no single field.
- **Threshold:** 0 schema errors; 0 hash differences.
- **Basis:** Design proposal, no published anchor. Thresholds fixed before
  the build are what make the evaluator independent.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** above round 1, `round-1/eval/evidence/inputs.json` is
  missing (`evaluator-environment`).
- **Feedback must state:** the schema errors with their paths; both hashes;
  and that no other threshold in this verdict can be relied on.

### X2 — The evaluator worked on an unchanged copy with unchanged rules

- **Requirements:** REQ-063
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** Count mismatches among four comparisons. (1) The SHA-256 of
  `eval/model.skp` equals that of `build/model.skp` at copy time. (2) Both
  hashes are the same again after the last check. (3) The path recorded in
  the model audit is the copy's and the audit's `Model#modified?` is false.
  (4) Counted only above round 1: the digest of protected folders in
  `evidence/inputs.json` equals the one recorded in round 1.
- **Threshold:** 0 mismatches.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** above round 1, `round-1/eval/evidence/inputs.json` is
  missing (`evaluator-environment`).
- **Feedback must state:** which comparison failed, with both values; for
  (4) the files whose hash changed; and, when (1), (2) or (3) fails, that
  the verdict does not describe the submitted model.

### X3 — The withheld levels are the selector's

- **Requirements:** REQ-023, REQ-067
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) Scene `build_kind` equals the build kind the orchestrator
  gave. (2) Validation build: `evaluator/select_holdout.py`, run on the
  survey index with `validation.holdout_fraction` and
  `validation.holdout_seed`, returns exactly the handles in `holdout.json`.
  (3) Validation build: scene `withheld_levels` equals that set, and no
  withheld handle is in scene `terrain.inputs`. (4) Delivery build: scene
  `withheld_levels` is absent or empty. Conditions for the other build kind
  are not counted. The selector takes the spot levels of the survey index
  that are not vertices of the plan convex hull of all levels, sorts them by
  handle, shuffles them with a generator seeded by
  `validation.holdout_seed`, and returns the first
  floor(`validation.holdout_fraction` × count).
- **Threshold:** 0 counted conditions fail.
- **Basis:** Design proposal, no published anchor. Withholding checkpoints
  the surface never saw is what makes P3 an accuracy test in the sense of
  the ASPRS standard.
- **Contract fields:** `validation.holdout_fraction`,
  `validation.holdout_seed`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** never
- **Unknown when:** common unknowns only (D6).
- **Feedback must state:** which condition failed; the handles in one set
  and not the other; both build kinds for (1). Likely causes: build used
  every level, builder chose its own holdout, `holdout.json` edited after
  selection.

### X4 — The delivery build repeats the validation build

- **Requirements:** REQ-067
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** Compare with round n − 1 through the evaluator's own records
  (`round-<n-1>/eval/verdict.json` and `evidence/inputs.json`). Count the
  differences. (1) That verdict has `build_kind` `validation` and `verdict`
  `PASS`. (2) `spec_version` and the contract hash are the same. (3) Scene
  `pipeline_parameters_sha256` is the same. (4) The scene snapshots hold the
  same feature IDs, and for each: the same `class`, `source.handles` and
  `dimensions`, the same number of `geometry.points`, and each point within
  `tolerances.horizontal_m` of its counterpart in plan. (5) Scene
  `terrain.decimated` is the same.
- **Threshold:** 0 differences, at `tolerances.horizontal_m`.
- **Basis:** Design proposal, no published anchor. A validation result
  transfers only when nothing but the withheld levels changed.
- **Contract fields:** `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Not applicable when:** the build kind is `validation`.
- **Unknown when:** the records of round n − 1 are missing
  (`evaluator-environment`).
- **Feedback must state:** each difference by feature ID and field, with
  both values; for (1) to (3) both values.

### V1 — Visual screen from fixed cameras

- **Requirements:** REQ-020, REQ-040, REQ-041, REQ-053
- **Category:** visual
- **Severity:** advisory
- **Decided by:** vision
- **Method:** `evaluator/checks/capture_views.rb` writes six images of the
  copy with the cameras fixed in `evaluator/checks/cameras.json`: a plan
  view, four obliques from the north-east, south-east, south-west and
  north-west, and an eye-level view, each zoomed to the model extents.
  Answer one question per image set with `yes`, `no` or `unknown`. Plan, Q1:
  "Does a road or paved surface run across a building?" Obliques, Q2: "Is
  any object visibly detached from the ground or buried in it?" Q3: "Is any
  part of the terrain missing, spiked or folded?" Q4: "Does any surface show
  the back-face colour?" Eye level, Q5: "Is the view empty?" Do not estimate
  a distance, a level or a count from an image. Each `yes` names the code
  criteria to read again: Q1 → L4, P1; Q2 → P5; Q3 → P6, P4; Q4 → L2; Q5 →
  C1, G2. The status is `fail` when an answer is `yes`, `unknown` when none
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

1. A criterion is blocking when its Severity is `blocker`, or when it is
   `major` and `process.majors_block` is true.
2. `open_blockers` lists the blocking criteria whose status is `fail` or
   `unknown`. `unknown` lists every criterion, of any severity, whose status
   is `unknown`.
3. `open_blockers` is empty: `PASS`.
4. Every open blocker is `unknown` with `unknown_cause`
   `evaluator-environment` or `undecidable`: `ESCALATE`, whatever the round
   (REQ-068). `escalation_reason` lists the open blockers with their causes
   and says which applies: the evaluator's environment must be fixed and the
   same round evaluated again, or a person must decide.
5. Otherwise, round ≥ `process.max_rounds`: `ESCALATE`. `escalation_reason`
   names the round cap and lists the open blockers.
6. Otherwise: `REVISE`.

In every case:

- No averaging, no weighting, no overall score.
- `not_applicable` does not block. A blocker that is `unknown` blocks.
- A failed `major` is always reported with feedback. It blocks only when
  `process.majors_block` is true; otherwise a `PASS` can carry failed majors,
  which stay in `criteria` and are listed in the evaluator's reply.
- Advisories never block and never change another criterion's status.
- The evaluator does not round, excuse or reinterpret a result.

Validation and delivery builds:

- Validation: every criterion runs; X4 is `not_applicable`. `PASS` means
  "make the delivery build", not "hand over".
- Delivery: every criterion runs again on the new model. P3 is
  `not_applicable`; X3 checks that nothing is withheld; X4 checks that the
  build repeats the validation build; P2 covers every level, including those
  withheld before. `PASS` means the model is accepted.
- The round counter runs through both kinds, so a delivery round can be
  above `process.max_rounds`; rule 5 then applies to it. The orchestrator
  follows a delivery `REVISE` with a validation build, and does not count a
  round that ended under rule 4.

## Verdict format

The verdict is `jobs/<job-id>/round-<n>/eval/verdict.json` and must validate
against `contracts/schemas/verdict.schema.json`. `evaluator/gate.py` writes
every field. The evaluator agent may rewrite `feedback` strings only;
`evaluator/gate.py --validate` then rejects the file when it fails the schema
or when any other field differs from the result records.

Rules beyond the schema:

- `spec_version` is this file's. `contract_id` is the contract's `job_id`.
- `criteria` has one row for every criterion in this file, in this file's
  order. `requirement_ids` is the criterion's Requirements field.
- `measured` carries the numbers the Method names, with `n` beside every
  statistic. `threshold` carries each contract field read, its value, and a
  `basis` string.
- `evidence` names the criterion's Evidence file and the command that wrote
  it.
- `affected` lists objects as `<class>:<feature_id>` or `handle:<handle>`.
- `unknown_cause` and `reason_unknown` are set on every `unknown` row.
  `indicative` is set on P3 only.
- `per_class` has an entry per feature class in the survey or the model:
  `expected` and `found` from C1, `features` (model features of the class),
  and `valid_solids` from L1 for solid classes.
- `assumed_dimensions` comes from T2 and is present in every verdict.

Worked example, shortened to four rows; a real verdict has one row per
criterion.

```json
{
  "spec_version": "0.2.0",
  "contract_id": "job-0042",
  "model_sha256": "3b7e1f0a9c4d2e6b8a5f7c1d0e9b3a2c4d6e8f0a1b3c5d7e9f1a2b4c6d8e0f13",
  "build_kind": "validation",
  "round": 2,
  "verdict": "REVISE",
  "criteria": [
    {
      "id": "P3",
      "requirement_ids": ["REQ-023"],
      "status": "fail",
      "severity": "blocker",
      "indicative": false,
      "measured": {"n": 34, "rmse_m": 0.112, "max_abs_error_m": 0.31, "leak_count": 0, "outside_mesh": 0, "over_max": 7},
      "threshold": {
        "tolerances.terrain_rmse_m": 0.083,
        "tolerances.terrain_max_error_m": 0.125,
        "validation.min_checkpoints_for_claim": 30,
        "basis": "one third and one half of the 0.25 m contour interval"
      },
      "evidence": [{"file": "evidence/terrain.json", "command": "python3 evaluator/checks/check_terrain.py jobs/job-0042 --round 2"}],
      "affected": ["handle:2A41", "handle:2A47", "handle:2A4C", "handle:2A52", "handle:2A58", "handle:2A5D", "handle:2A63"],
      "feedback": "7 of 34 withheld levels miss by more than 0.125 m (largest +0.31 m at E 412.60 N 233.15). All 7 lie along the bank on the north-east side, within 2 m of source layer TOP-BANK, and every error is positive (mesh too high). Likely cause: bank top and toe are not in the triangulation as breaklines."
    },
    {
      "id": "T4",
      "requirement_ids": ["REQ-055"],
      "status": "unknown",
      "severity": "major",
      "measured": {"model_unit": "m", "contract_unit": "m", "contract_epsg": 27700, "scene_epsg": 27700},
      "evidence": [{"file": "evidence/structure.json", "command": "python3 evaluator/checks/check_structure.py jobs/job-0042 --round 2"}],
      "unknown_cause": "evaluator-environment",
      "reason_unknown": "The running SketchUp version exposes no CRS record, so the EPSG code stored in the model could not be read."
    },
    {
      "id": "M1",
      "requirement_ids": ["REQ-054"],
      "status": "pass",
      "severity": "major",
      "measured": {"faces": 48210, "edges": 73544, "component_instances": 42, "materials": 9},
      "threshold": {
        "budgets.max_faces": 500000,
        "budgets.max_edges": 800000,
        "budgets.max_component_instances": 5000,
        "budgets.max_materials": 50,
        "basis": "contract placeholders"
      },
      "evidence": [{"file": "evidence/budget.json", "command": "python3 evaluator/checks/check_budget.py jobs/job-0042 --round 2"}]
    },
    {
      "id": "X4",
      "requirement_ids": ["REQ-067"],
      "status": "not_applicable",
      "severity": "blocker",
      "evidence": []
    }
  ],
  "per_class": {
    "building": {"expected": 3, "found": 3, "features": 3, "valid_solids": 3},
    "tree": {"expected": 42, "found": 42, "features": 42}
  },
  "open_blockers": ["P3"],
  "unknown": ["T4"],
  "assumed_dimensions": ["f-0003:height=6.0", "f-0011:thickness=0.215"]
}
```

What makes feedback usable. The builder must be able to act on it without
investigating. Feedback for a failing criterion:

1. Names the objects: feature ID, class and name, or source handle and layer.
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
| REQ-011 | Happens before the build, between the builder and the user | Orchestrator, which owns the confirmation step |
| REQ-060 | Counts user actions in a session | A person, on a first job and a repeat job |
| REQ-062 | A property of the extension's configuration and of how the builder ran | Extension tests and the orchestrator |
| REQ-064 | A property of the loop | Orchestrator; gate rule 5 is the evaluator's half |
| REQ-065 | A property of the evaluator's own output | `evaluator/gate.py --validate` and the gate fixtures |
| REQ-066 | A property of the evaluator | `evaluator/run_fixtures.py`, before any change to this file or a script is accepted |
| REQ-068 | A property of the gate and the loop | Gate rule 4, the gate fixtures, and the orchestrator for the round count |

## Calibration and regression fixtures

The evaluator is software and is tested like software. No fixture exists yet;
this section defines the set to build.

Each fixture is a job directory under `evaluator/fixtures/<name>/` with the
layout of `jobs/<job-id>/`, plus `recorded/` (the `model_audit.json` and
`mesh/model.obj` the audit wrote for its `model.skp` on the pinned SketchUp
version) and `expected.json` (the expected verdict and the expected status of
every criterion). `evaluator/run_fixtures.py` has two tiers: tier 1 runs
every Python check on `recorded/` and needs no SketchUp; tier 2 runs the
audit on `model.skp` and compares its output with `recorded/`. Surveys are
synthetic: terrain sampled from open elevation data, contours and spot levels
derived from it, features added, written as DXF.

A change to this file or to a script under `evaluator/` is accepted only
when, on both tiers, every fixture gives every criterion the status in its
`expected.json`: for the reference, `pass` or `not_applicable` throughout and
the verdict `PASS`; for a seeded defect, the Target criterion `fail`, the
criteria under "Also changes" as recorded, and every other criterion as in
the reference; for the other tables, what the row says. A fixture plants one
defect.

### Reference

| Fixture | Content | Expected |
|---|---|---|
| `ref-site` | Sloping site with a bank, 3 buildings (one with a curved wall), walls, a retaining wall, fence, hedge, trees, road with kerbs, paving, pond, boundary, service covers; enough spot levels that the holdout reaches `validation.min_checkpoints_for_claim`; `round-1` validation and `round-2` delivery | `PASS` in both rounds |

### Seeded defects

| Fixture | Planted defect | Target | Also changes |
|---|---|---|---|
| `g1-no-levels` | Every contour and spot level at Z 0 with no text or attribute; model built anyway | G1 | P2, P3 unknown; P4 |
| `g1-wrong-units` | Scene states `mm`, contract states `m` | G1 | none |
| `g2-grid-coords` | Model left at survey coordinates beyond the origin limit, offset zero | G2 | none |
| `g2-offset-shift` | `origin_offset` 0.5 m east of the true offset | G2 | P1, P2, P3 |
| `g3-degraded-flag` | DXF input, scene `source.degraded` true | G3 | none |
| `g4-silent-outlier` | One contour keyed off the interval and used in the terrain | G4 | P3 |
| `c1-missing-wall` | One wall absent from scene and model | C1 | C3 |
| `c1-wrong-class` | One building built as `paving` | C1 | T1 |
| `c2-extra-object` | One building with no source handle | C2 | none |
| `c2-duplicate-trees` | Three trees instanced twice | C2 | none |
| `c3-dropped-entity` | One entity on an unmapped layer missing from scene `unclassified` | C3 | none |
| `p1-shifted-building` | One building moved 0.05 m in plan on a level pad | P1 | P5 |
| `p1-dropped-vertex` | One vertex removed from a boundary polyline | P1 | none |
| `p1-coarse-arc` | Curved wall built from the arc's two end points only | P1 | none |
| `p2-terrain-raised` | Whole terrain raised 0.05 m | P2 | P3, P5 |
| `p2-level-ignored` | One spot level left out of the mesh and listed as an outlier, 0.2 m off | P2 | none |
| `p3-smoothed-bank` | Bank breaklines omitted; used levels fit, withheld levels on the bank miss | P3 | none |
| `p3-leak` | Validation build that used the withheld levels | P3 | none |
| `p5-floating-building` | One building moved up 0.2 m, its height unchanged | P5 | none |
| `p5-sunk-tree` | One tree 0.05 m below the terrain | P5 | none |
| `p5-unstitched-road` | Road surface draped without shared terrain edges | P5 | none |
| `p6-folded` | Terrain with an overhang | P6 | P2, P3, P4, P5, P7 unknown |
| `p6-faces-down` | Terrain faces reversed | P6 | P2, P3, P4, P5, P7 unknown |
| `p6-two-terrains` | Terrain split into two tagged groups | P6 | P2, P3, P4, P5, P7 unknown |
| `l1-open-solid` | One building without its base face | L1 | L2, L4 unknown |
| `l1-route-disagreement` | Recorded audit says solid, mesh has an open edge | L1 | L2, L4 unknown |
| `l2-inside-out` | One building with every face reversed | L2 | none |
| `l2-one-face` | One wall with one face reversed | L2 | none |
| `l3-non-planar` | One roof face with a vertex 0.05 m out of plane (tier 1 only if SketchUp cannot store it) | L3 | none |
| `l4-wall-through-building` | One wall passing through a building | L4 | none |
| `l4-duplicate-solid` | One building solid duplicated in place with the same handles | L4 | C2 |
| `x1-contract-changed` | Round 2 contract with a different tolerance | X1 | none |
| `x1-contract-invalid` | Contract with an unknown key | X1 | none |
| `x2-copy-differs` | `eval/model.skp` differs from `build/model.skp` | X2 | none |
| `x2-rules-changed` | A check script differs from round 1 | X2 | none |
| `x3-own-holdout` | Scene withholds levels other than those in `holdout.json` | X3 | P3 unknown |
| `x3-holdout-edited` | `holdout.json` differs from the selector's output | X3 | P3 unknown |
| `x4-delivery-changed` | Delivery scene with one building height changed | X4 | T2 |
| `x4-parameters-changed` | Delivery scene with another `pipeline_parameters_sha256` | X4 | none |
| `p4-terraces` | Terrain from contours only, flat triangles left in | P4 | none |
| `p7-single-breakline` | Retaining wall with one breakline | P7 | none |
| `p8-draped-water` | Pond surface draped on the terrain | P8 | none |
| `l5-loose-geometry` | Edges and faces at the model root | L5 | C2 |
| `l6-unique-trees` | Each tree a separate group | L6 | none |
| `t1-wrong-tag` | Fences tagged `Walls`; one unused tag and material | T1 | none |
| `t2-default-as-measured` | Default building height marked `measured` | T2 | none |
| `t2-log-omits-assumed` | One assumed height missing from the build log | T2 | none |
| `t3-no-attributes` | One feature without `survey_source` | T3 | C1, C2, C3, L5 |
| `t4-inches` | Model length unit set to inches | T4 | none |
| `m1-over-budget` | Contract face budget below the model's count | M1 | none |

### Negative fixtures

These must not trigger. They guard against failing a correct model.

| Fixture | Content | Expected |
|---|---|---|
| `neg-touching-solids` | Wall ending on a building face, sharing it | L4 `pass` |
| `neg-level-terrace` | Flat triangles inside a level area the survey levels support | P4 `pass` |
| `neg-context-object` | One object with no source, named in `context_entities` | C2 `pass` |
| `neg-holdout-at-corner` | A withheld spot level at a building corner, so a terrain vertex lies on it | P3 `pass`, leak count 0 |
| `neg-decimated` | Decimated terrain within `tolerances.terrain_decimation_m`, declared in the scene | P2 `pass` |
| `neg-confirmed-outlier` | One off-interval contour excluded and listed in `excluded_outliers` | G4 and P2 `pass` |
| `neg-small-survey` | Fewer checkpoints than `validation.min_checkpoints_for_claim`, all within tolerance | P3 `pass` with `indicative` true; verdict `PASS` |
| `neg-no-solids` | Terrain and trees only | L1, L2, L4, P7, P8 `not_applicable`; verdict `PASS` |

### Gate fixtures

These test "Gate logic" through `evaluator/gate.py` on stored result records.

| Fixture | Result records | Expected verdict |
|---|---|---|
| `gate-environment` | Round 1; no model audit, so every model criterion is `unknown` with cause `evaluator-environment` | `ESCALATE` |
| `gate-undecidable` | Round 1; drawing unit undetermined, so every survey comparison is `unknown` with cause `undecidable` | `ESCALATE` |
| `gate-mixed` | Round 1; one blocker fails, another is `unknown` with cause `evaluator-environment` | `REVISE` |
| `gate-builder-unknown` | Round 1; one blocker `unknown` with cause `builder-input`, none failing | `REVISE` |
| `gate-cap` | Round equal to `process.max_rounds`; one blocker fails | `ESCALATE` |
| `gate-majors` | One major fails; run with `process.majors_block` false and true | `PASS`, then `REVISE` |

After each real job, compare the verdict file with the output of
`evaluator/gate.py`. Any difference other than `feedback` text is a
calibration failure and becomes a new fixture.

## Open questions

Each item needs a person to decide. Until then the spec behaves as stated.

Marked `[NEEDS CLARIFICATION]` in `specs/requirements.md`:

1. SketchUp version to pin. L1 route A needs the solid test added in 2026.2;
   T4 needs the CRS record added in 2027.0. On an older version L1 is
   `unknown` and every job with a solid escalates.
2. Triangulation engine. P7 and the fixtures `p3-smoothed-bank` and
   `p7-single-breakline` are where the choice will show.
3. Polygon budgets (M1, L6) and default dimensions (T2) are placeholders.
4. Whether the native OBJ or DAE export keeps group names. This spec writes
   the mesh from the audit instead. Decide whether a native export is wanted
   as a further route.
5. Missing schemas. D4 proposes key names for `survey_source` and for the two
   build-log facts the evaluator reads; D2 assumes the layer map has the
   structure of `profiles/layer-map.default.yaml`; X3 assumes `holdout.json`
   is a list of handles.
6. Where the user's answer is recorded when the unclassified ceiling is
   exceeded. Until it is, C3 fails a share above the ceiling.
7. DWG conversion route. Without a converter on the evaluator's side every
   survey comparison is `unknown` for a DWG input.

Thresholds without a published anchor:

8. `tolerances.terrain_max_error_m` is a hard maximum; the research report
   proposed "90% within half the interval".
9. `tolerances.grounding_placed_m`, `tolerances.level_match_m`,
   `tolerances.dimension_m`, `tolerances.solid_overlap_m`,
   `tolerances.curve_chord_m`, `intake.max_origin_distance_m`,
   `classification.max_unclassified_share` and every budget are design
   values.

Rules this spec chose because no upstream file fixes them:

10. `boundary` is graded with the placed tolerance in P5. REQ-040 names the
    placed classes and leaves it out; REQ-036 says "on the terrain" with no
    tolerance.
11. A retaining wall is grounded when the terrain meets it between its base
    and its top (P5). REQ-040 lists it as stitched, but one face is buried
    by design.
12. `validation.holdout_fraction` of zero makes P3 `not_applicable`, which
    removes the only independent accuracy test from the job.
13. P2 honours an excluded outlier only when the interval test confirms it
    (G4). A spot level the builder excludes stays in the deciding set, and
    there is no contract field through which a person can accept the
    exclusion.
14. G4 fails a supplementary contour (for example at half the interval) that
    is used in the terrain.
15. Building height is the lowest base vertex to the highest vertex (T2).
16. A level area is accepted only when survey levels inside it agree (P4).
    The requirements do not say how a survey "declares" an area level.
17. C1 counts geometry-bearing entities. Unclaimed text on a feature layer is
    reported, not failed, although REQ-037 says "every classified source
    entity".
18. `context_entities` entries are matched against object names, and the
    unclassified share (C3) divides by all model-space entities.
19. A scene file that declares `terrain.decimated` true moves P2 to the
    decimation tolerance. The evaluator cannot check decimation was needed.
20. T4 reads the base point and EPSG code from `Model#crs_location`. REQ-055
    does not say where the model records them.
21. Not tested, because no requirement covers them: pits (reported in P4),
    `defaults.tree_representation`, the orientation of surfaces that are not
    solids, coincident road and terrain faces, and how closely ellipses and
    splines are segmented.
22. Road, kerb and paving outlines are often closed by points with no source.
    P1 reports them and does not fail them.
23. Nothing measures interpolation error on a delivery build. The P3 result
    is carried over on the strength of X4, which does not compare the
    terrain mesh.
24. Entities that only a geometric heuristic can classify are outside C1. A
    building dropped from such a layer shows only in C3, a major.
25. The contract and the scene file carry one drawing unit. A drawing in
    millimetres with levels in metres cannot be described.

Checks that rest on an untested assumption:

26. Level extraction (D2). The attribute rule and the mutual-nearest text
    rule have not been run on real drawings. Where the builder's extraction
    differs, P2 fails without the model being wrong. Floor levels drawn
    inside a building on a spot-level layer are treated as terrain levels.
27. The audit's geometry dump is assumed exact to well below
    `tolerances.horizontal_m` after conversion from inches.
28. L4 depends on a boolean engine that has not been chosen or tested on
    touching solids.
29. `l3-non-planar` may not be storable in a `.skp` file; L3 may then be
    testable on tier 1 only.
30. Whether desktop SketchUp runs the audit unattended on the target machine.

## Changelog

- **0.2.0** (2026-12-19): Revised for requirements 0.2.0, contract 0.2.0 and
  the new scene and verdict schemas. No ID was renumbered or retired.
  31 criteria: 18 blocker, 12 major, 1 advisory.
  - Every criterion has "Not applicable when"; unknowns carry
    `unknown_cause`; common unknowns are defined once in D6.
  - Gate: unknowns that no rebuild can clear give `ESCALATE` at once
    (REQ-068); the orchestrator now gives the build kind.
  - P3: below the minimum checkpoint count the comparison decides and the
    row is `indicative`, where 0.1.0 reported `unknown`.
  - G4: raised from advisory to major and now fails an off-interval contour
    used in the terrain; P2 honours only the exclusions G4 confirms.
  - C3: accounts for every source entity through the handle lists the scene
    file now carries.
  - New conditions: G1 (drawing unit from the contract, vertical datum,
    REQ-069), G3 and T2 (build log), P1 (curve sag), T4 (base point), X3
    (withheld handles absent from the terrain inputs), X4 (parameter digest,
    passed validation round).
  - Dedicated contract fields replace the stand-ins of 0.1.0:
    `tolerances.level_match_m` (G4, P4, P7, P8), `tolerances.dimension_m`
    (T2), `tolerances.solid_overlap_m` (L4), `class_tags` (T1, P6; the
    class-to-tag table is removed), and defaults for fence thickness, hedge
    width and kerb width (T2, P1).
  - P5: `retaining_wall` is stitched and `boundary` placed, after REQ-040.
  - X4 compares with the evaluator's own snapshot of the earlier scene file
    instead of reading the earlier `build/` folder.
  - Worked example cut to four rows; open questions cut from 39 to 30.
- **0.1.0** (2026-12-19): First version, derived from requirements 0.1.0.
  31 criteria: 18 blocker, 11 major, 2 advisory. IDs G1, C1 to C3, P1 to P5,
  L1, T1, T2, M1 and V1 keep the meaning they have in the research report's
  table. The report's L2 is split into L2, L3 and L4; its L3 is L5 and L6;
  its P4 is split into P4 (major) and P6 (blocker).
