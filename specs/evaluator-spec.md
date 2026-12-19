---
spec_version: 0.1.0
requirements_version: 0.1.0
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

One saved model, `jobs/<job-id>/round-<n>/build/model.skp`, produced by the
builder in one round, measured against three external references:

1. the survey file named by `survey.file` in the contract, read by the
   evaluator's own parser;
2. the job contract, which fixes every threshold before the build;
3. the confirmed layer map named by `classification.layer_map`.

The scene file `round-<n>/build/scene.json` is the builder's statement of
intent. It is used to join model objects to source entities and to read
declarations (origin offset, withheld levels, level areas, breaklines). A
declaration in the scene file is a claim. No criterion passes on a scene-file
value alone when the same quantity can be measured on the model.

### What is not graded

- How the builder worked: its transcript, its reasoning, its code.
- Whether the survey is correct. The survey is ground truth.
- Appearance beyond the advisory screen in V1.
- Anything `specs/requirements.md` lists as out of scope.
- Requirements that cannot be observed on the saved model. They are listed in
  "Requirements not evaluated on the model".

### Requirements tested in part

A criterion below cites each of these requirements, but one clause of the
requirement is not covered by any criterion in this version. A `pass` on the
citing criterion says nothing about the clause in the right-hand column.

| Requirement | Clause not covered | Why | Who checks it instead |
|---|---|---|---|
| REQ-002 | Vertical datum recorded | The scene schema has no datum field and the model has no defined place for it | Nobody yet; see Open questions |
| REQ-005 | Degraded flag in the build log | The build log is not an evaluator input | Orchestrator |
| REQ-010 | Rule and confidence for entities that are not in a feature | The scene file records them only for features | Pipeline tests |
| REQ-012 | Stop and ask when the ceiling is exceeded | No record of the user's answer exists in the job directory | Orchestrator |
| REQ-024 | Decimation was needed to meet a budget; comparison with the undecimated mesh | The undecimated mesh is not saved; P2 compares the decimated mesh with the source levels instead | Pipeline tests |
| REQ-025 | Contours re-joined at labels; outliers reported | Pipeline behaviour; G4 only counts off-interval contours | Pipeline tests |
| REQ-031 | Wall thickness realised in geometry | No measurement rule that holds for both centre-line and face-line placement | Nobody yet; see Open questions |
| REQ-033 | Scaling from stem diameter | Not measurable on a 2D face-camera tree | Nobody yet |
| REQ-038 | Assumed dimensions listed in the build log | The build log is not an evaluator input; the evaluator writes its own list into the verdict | Orchestrator |
| REQ-051 | Tag on raw edges and faces inside a group | T1 reads the tag on the group or instance only; see Open questions | Nobody yet |
| REQ-055 | Survey base point recorded | The contract has no base-point field, so the clause never applies | Nobody yet |
| REQ-061 | Contract existed and validated before the first build | The evaluator first sees the contract after the build | Orchestrator |
| REQ-063 | Evaluator received nothing else; builder left protected paths alone before round 1 | The evaluator cannot observe its own launch or the state before its first run | Orchestrator |
| REQ-067 | Pipeline parameters unchanged | No file the evaluator may read records them; X4 compares the scene files instead | Nobody yet; see Open questions |

## Inputs and independence

### Files the evaluator may read

All paths are relative to `jobs/<job-id>/` unless they start at the repository
root.

| File | Used for |
|---|---|
| `contract.yaml` | Every threshold |
| the file named by `classification.layer_map` | Deriving the expected class of each source entity |
| the file named by `survey.file`, and `survey.tree_schedule` when set | Ground truth |
| `holdout.json` | The levels withheld from a validation build. Written by `evaluator/select_holdout.py`, not by the builder |
| `round-<n>/build/scene.json` | Joins and declarations |
| `round-<n>/build/model.skp` | The artefact under test; read once, to copy it |
| `round-<k>/eval/` for k < n | The evaluator's own earlier records (X1, X2, X4 and the build kind) |
| `round-<n-1>/build/scene.json` | X4 only |
| `specs/evaluator-spec.md`, `contracts/schemas/`, `evaluator/` (repository root) | Rules, schemas, scripts |

### Files the evaluator must not read

- The builder's transcript, its reply to the orchestrator, and any message
  that describes the build.
- `round-<n>/build/build-log.json`. REQ-063 does not list it as an evaluator
  input, it has no schema, and it is a self-report. See Open questions.
- `pipeline/` and `sketchup/`. The evaluator grades the artefact, not the code
  that made it.
- Any file in `round-<n>/build/` other than `scene.json` and `model.skp`.

If a script needs a file that is not in the first table, the criterion is
`unknown`. Do not substitute another file.

### Hashed working copy

1. Copy `round-<n>/build/model.skp` to `round-<n>/eval/model.skp`.
2. Compute the SHA-256 of both files. Record both in `evidence/inputs.json`.
   The value for the copy is `model_sha256` in the verdict.
3. Open only the copy. No script calls save on it. The in-application audit
   runs inside one operation that is aborted, and records `Model#modified?`.
4. After the last check, compute both SHA-256 values again. X2 compares them.

### How the orchestrator checks the builder's boundary

The `survey-to-3d` skill records `git status --porcelain -- evaluator specs
contracts` before each builder run, compares it after the run, and voids the
round if it changed. The evaluator does not repeat that check. It adds one of
its own: `evaluator/checks/prepare_inputs.py` records a digest of every file
under `evaluator/` (except `evaluator/fixtures/`), `specs/` and `contracts/`
in `evidence/inputs.json`, and X2 fails when the digest differs from the one
recorded in round 1 of the same job. Neither check covers a change made before
round 1 and committed; see Open questions.

### Build kind and round

The round number `n` is given by the orchestrator. The build kind is derived
by the evaluator, not taken from the builder: it is `delivery` when
`round-<n-1>/eval/verdict.json` exists with `build_kind` `validation` and
`verdict` `PASS`; otherwise it is `validation`. X3 compares the scene file's
`build_kind` with this value.

## Evidence pipeline

All output goes to `jobs/<job-id>/round-<n>/eval/`. Evidence paths in this
file are relative to that folder. Every script records the command line that
ran it in its output file.

### Inspection routes

| Route | What it is | Used by |
|---|---|---|
| A. In-application audit | `evaluator/checks/audit_model.rb`, run inside desktop SketchUp on the copy. Read-only. Reports what SketchUp itself says (solid test, tags, definitions, attributes, units) and dumps geometry | Every criterion that measures the model |
| B. Exported mesh, checked outside the application | `evidence/mesh/model.obj`, written by the audit script from the geometry dump, checked with trimesh and val3dity | L1, L2, L3, L4 |
| C. Fixed-camera images | `evaluator/checks/capture_views.rb`, after the audit | V1 only |

Route B uses a mesh written by the evaluator's script and not SketchUp's own
OBJ exporter, because it is not known whether the native exporter keeps group
names (see Open questions).

### Order of checks

Run every step even when an earlier one fails, so that one round returns all
findings. A step whose input is missing writes `unknown` results.

1. `evaluator/checks/prepare_inputs.py`: copy and hash the model, hash the
   inputs and protected files, validate `contract.yaml` and `scene.json`
   against their schemas, derive the build kind. Writes
   `evidence/inputs.json`.
2. `evaluator/checks/survey_index.py`: parse the survey (D2). Writes
   `evidence/survey_index.json`.
3. `evaluator/checks/audit_model.rb` in SketchUp (D3). Writes
   `evidence/model_audit.json` and `evidence/mesh/model.obj`.
4. `evaluator/checks/capture_views.rb` in SketchUp. Writes
   `evidence/images/`.
5. The Python checks, in this order: `check_process.py`, `check_intake.py`,
   `check_completeness.py`, `check_terrain.py`, `check_positions.py`,
   `check_grounding.py`, `check_solids.py`, `check_structure.py`,
   `check_dimensions.py`, `check_budget.py` (all under `evaluator/checks/`).
6. The visual screen (V1). Writes `evidence/visual_review.json`.
7. `evaluator/gate.py`: re-hash the model files, apply "Gate logic", write
   `verdict.json`, validate it against the verdict schema.

### When two routes disagree

L1 and L3 are measured on route A and on route B. The criterion passes for an
object only when both routes pass it. When the routes disagree, the status for
that object is `fail`, the object is listed in `evidence/solids.json` under
`route_disagreement`, and the feedback names the route that failed. Do not
choose the route that passes. A code result is never changed by an image.

### D1. Frames and units

- Evidence files are in metres.
- Survey frame: DXF coordinates multiplied by the drawing-unit factor.
- Model frame: SketchUp world coordinates converted from inches to metres.
- Survey coordinate = model coordinate + scene `origin_offset`, in X, Y and Z.
- "Plan distance" is distance in X and Y only.
- Drawing-unit factor: (a) from the DXF header variable `$INSUNITS` when it is
  1 (inch), 2 (foot), 4 (millimetre), 5 (centimetre) or 6 (metre); (b)
  otherwise the single factor among those five units for which the smallest
  positive difference between two distinct contour elevations in the file
  equals `survey.contour_interval_m` within `tolerances.terrain_fit_m`; (c)
  otherwise undetermined. When (a) and (b) both give a factor and they differ,
  the factor is undetermined. When the factor is undetermined, every criterion
  that uses the survey frame is `unknown`.

### D2. Survey index

`evaluator/checks/survey_index.py` reads the survey file itself and never
reads `scene.json`. A DWG is first converted to DXF into `eval/` by the
evaluator's own converter call. A PDF cannot be indexed in this version.

For every model-space entity (entities inside block definitions are not
indexed; an INSERT is one entity) it records:

- `handle`, DXF type, layer, block name, text content, attributes.
- `geometry_bearing`: true for LINE, LWPOLYLINE, POLYLINE, CIRCLE, ARC,
  ELLIPSE, SPLINE, POINT, INSERT, 3DFACE, SOLID and HATCH; false for
  everything else (TEXT, MTEXT, DIMENSION, LEADER and so on).
- Defining vertices in the survey frame: LINE end points; polyline vertices
  (bulges kept, so the true arc is known); CIRCLE, ARC and ELLIPSE centre;
  SPLINE start and end point; POINT and INSERT position; 3DFACE and SOLID
  corners; HATCH boundary vertices. The true curve of each entity is kept for
  distance tests.
- `derived_class`: the confirmed layer map's `block_rules` and then `rules`
  are applied in file order and the first match wins. Layer and block names
  are compared upper-cased with spaces and underscores replaced by `-`.
  `exact` matches the whole name, `prefix` the start, `keyword` any
  substring. The result is a class named in the layer map, or `unresolved`
  when nothing matches. The evaluator does not apply `geometric_heuristics`.

Class groups used below:

| Group | Classes |
|---|---|
| Terrain input | `contour_major`, `contour_minor`, `spot_level`, `breakline` |
| Feature | `building`, `wall`, `retaining_wall`, `fence`, `hedge`, `tree`, `road`, `kerb`, `paving`, `water`, `boundary`, `service` |
| Solid | `building`, `wall`, `retaining_wall` |
| Stitched | `building`, `wall`, `road`, `kerb`, `paving` |
| Placed | `tree`, `fence`, `hedge`, `boundary`, `service` |

Levels. The index lists every level it can recover from terrain-input
entities as `{handle, kind, x, y, z, encoding}`:

- `3d-geometry`: a vertex or position with Z not equal to 0.
- `elevation-property`: an LWPOLYLINE or 2D POLYLINE with elevation not equal
  to 0; every vertex takes that elevation.
- `block-attribute`: an INSERT with exactly one attribute whose tag,
  upper-cased, is ELEV, ELEVATION, LEVEL, LVL, Z or HEIGHT and whose value is
  a decimal number; or, when no tag matches, exactly one attribute whose
  value is a decimal number. Two or more candidates give no level.
- `text`: a TEXT or MTEXT whose derived class is `spot_level` and whose
  content, stripped of white space, matches `^[+-]?[0-9]+\.[0-9]+$`, paired
  with a POINT, INSERT or CIRCLE of derived class `spot_level` when each is
  the other's nearest candidate in plan.

The encodings are tried in that order for each entity. `kind` is `spot`,
`contour_vertex` or `breakline_vertex`. Terrain-input entities with no
recoverable level are listed under `no_level`. `encodings` is the set of
encodings that produced one level or more.

### D3. Model audit

`evaluator/checks/audit_model.rb` writes `evidence/model_audit.json` with:

- SketchUp version, the model's length unit, the CRS record when the running
  version exposes `Model#crs_location`, the path of the opened file, and
  `Model#modified?` at the end of the audit.
- Root: counts of loose edges, loose faces and other loose entities.
- Tags, materials and definitions, each with a use count.
- `terrain`: every top-level group or component instance whose tag is the
  terrain tag of D6.
- `features`: every group or component instance, at any depth, that carries an
  attribute dictionary named `survey_source`.
- `unattributed`: every other group or component instance that is not an
  ancestor of a feature or of the terrain.
- For each of those: entity kind (group or component instance), name, tag,
  definition name, instance origin, attributes, the SketchUp solid test
  result (`ComponentDefinition#manifold?`, or `null` when the version lacks
  it), and its geometry in the model frame: vertices, edges, and faces as an
  outer loop, inner loops, front-face normal and the triangulation from
  `Face#mesh`.
- Expanded totals: faces, edges, component instances (groups excluded),
  counting definition geometry once per instance.

`evidence/mesh/model.obj` holds one `o` object per feature (named by
`feature_id`) and one per terrain entity, in the model frame, with each face
wound counter-clockwise when seen from its SketchUp front side.

### D4. Joins and `survey_source`

A model feature is joined to a scene feature by `feature_id` and to source
entities by `handles`. The audit reads these keys from the `survey_source`
dictionary. REQ-052 names the contents but not the keys, so the key names are
a proposal of this spec (see Open questions):

| Key | Type | Content |
|---|---|---|
| `feature_id` | string | The scene feature's `id` |
| `handles` | array of strings | Source DXF handles |
| `layer` | string | Source layer |
| `class` | string | One of the feature classes of D2 |
| `rule` | string | The classification rule that matched |
| `dimensions` | JSON text | Object keyed by dimension name; each value has `value` in metres, `provenance` (`measured` or `assumed`) and, when measured, `source` |

Dimension names the evaluator recognises: `height`, `thickness`,
`crown_diameter`, `stem_diameter`, `water_level`.

### D5. Terrain sampling

`zT(x, y)` is the elevation of the terrain mesh from the audit at a plan
position in the model frame: the value of the plane of the terrain face whose
plan projection contains the point, the boundary included within
`tolerances.horizontal_m`. When several faces contain the point, the mean of
their values is used. When no face contains it, the result is `outside`.
`zT` is defined only when P6 passes. When P6 does not pass, every criterion
that calls `zT` is `unknown`.

A "plan cluster" of a feature is the set of its model vertices that lie
within `tolerances.horizontal_m` of each other in plan. The "base vertex" of
a cluster is its lowest vertex. A "base edge" of a feature is an edge that
joins two base vertices.

A segment ab is "matched in the terrain within d" when the terrain mesh has a
chain of edges from a terrain vertex within d of a to a terrain vertex within
d of b, and every vertex of the chain lies within d of segment ab. Distances
are in 3D. The terrain may divide the segment into several edges.

### D6. Class-to-tag table

The requirements fix a tag list but not which class takes which tag. This
table is a proposal of this spec (see Open questions). T1 is `unknown` when a
tag in the right-hand column is missing from the contract's `tags`.

| Class | Tag |
|---|---|
| terrain mesh | `Terrain` |
| `building` | `Buildings` |
| `wall`, `retaining_wall` | `Walls` |
| `fence` | `Fences` |
| `hedge` | `Hedges` |
| `tree` | `Trees` |
| `road`, `kerb` | `Roads` |
| `paving` | `Paving` |
| `water` | `Water` |
| `boundary` | `Boundaries` |
| `service` | `Services` |

### D7. Result records

Every check writes, for each criterion it decides, a record with `id`,
`status`, `measured`, `threshold`, `affected`, and `reason_unknown` when the
status is `unknown`. `measured` always holds a total, a breakdown `by_class`
and a breakdown `by_object` (feature ID or source handle), and the sample
size `n` beside every statistic.

Status rules that apply to every criterion:

- `pass` or `fail` needs the evidence file to exist. No evidence file means
  `unknown`.
- `not_applicable` is used only where a Method says so.
- When some objects could not be measured: `fail` if any measured object
  fails; otherwise `unknown`.
- `reason_unknown` starts with one of three prefixes: `builder-input:` (a
  file or record the builder should have produced is missing or unusable),
  `evaluator-environment:` (a script or tool could not run), `undecidable:`
  (the inputs do not allow a decision, for example a sample that is too
  small).
- Counts of 0 and shares of 100% in a Threshold come from the words "no",
  "every" and "all" in the cited requirement. Every other number is a
  contract field.

## Criteria

IDs are grouped by category: G intake, C completeness, P positional accuracy,
L logical consistency, T thematic accuracy, M budget, X process, V visual.
IDs are never renumbered.

A criterion's "Contract fields" lists the fields its own Method reads. Fields
read only through a shared definition are not repeated in every criterion:
`survey.contour_interval_m` and `tolerances.terrain_fit_m` through D1 (any
criterion that uses the survey frame), and `tolerances.horizontal_m` through
D5 (any criterion that calls `zT` or uses plan clusters).

**Intake**

### G1 — Intake record matches the survey

- **Requirements:** REQ-002, REQ-003
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** Five conditions. (1) `scene.json` validates against
  `contracts/schemas/scene.schema.json`. (2) The SHA-256 of the file named by
  `survey.file` equals scene `source.sha256`. (3) Scene `job_id` equals the
  contract's `job_id`. (4) Scene `source.drawing_units`, normalised to one of
  in, ft, mm, cm, m, names the unit of the drawing-unit factor of D1. (5) The
  set `encodings` of D2 is not empty and contains scene
  `source.elevation_encoding`. An empty set means the model was built from a
  survey with no recoverable level, which fails this criterion.
- **Threshold:** 5 of 5 conditions hold.
- **Basis:** Design proposal, no published anchor. The order in which
  encodings are tried follows the research report's intake section. The RICS
  standard asks for units and datum to be declared but sets no test.
- **Contract fields:** `survey.file`, `survey.contour_interval_m`,
  `tolerances.terrain_fit_m`, `classification.layer_map`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Unknown when:** the drawing-unit factor is undetermined (D1); the survey
  file is missing, is a PDF, or cannot be parsed or converted by the
  evaluator; `scene.json` is missing; the layer map cannot be read.
- **Feedback must state:** which of the five conditions failed; for (4) the
  unit the evaluator derived and the unit the scene states; for (5) the
  encodings the evaluator found, the one the scene states, and the count of
  terrain-input entities with no level by layer. Likely causes to choose
  from: stale scene file, wrong unit assumption, levels lost on export.

### G2 — Local origin and stored offset

- **Requirements:** REQ-004
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** Two conditions. (1) Let Ds be the largest plan distance from
  the DXF origin to any defining vertex in the survey index whose derived
  class is not `ignore`. If Ds is greater than
  `intake.max_origin_distance_m`, the largest plan distance from the model
  origin to any model vertex in the audit must be no greater than
  `intake.max_origin_distance_m`. If Ds is not greater, condition (1) holds.
  (2) Anchor pairs: for every defining vertex of a geometry-bearing source
  entity claimed by a feature of class `building`, `tree`, `boundary`,
  `service`, `road`, `paving` or `water`, the nearest model vertex of that
  feature in plan (for a tree, the instance origin) after adding scene
  `origin_offset`. When no such feature exists, the pairs are each spot
  level and contour vertex with the nearest terrain vertex in plan. The
  residual of a pair is survey position minus (model position plus offset),
  in X and Y. The length of the component-wise median residual must be no
  greater than `tolerances.horizontal_m`.
- **Threshold:** model extent ≤ `intake.max_origin_distance_m` when the
  survey exceeds it; median offset residual ≤ `tolerances.horizontal_m`.
- **Basis:** The distance is a contract placeholder; no vendor figure
  exists. The residual tolerance is anchored to the val3dity snap tolerance
  of 0.001 through the contract default.
- **Contract fields:** `intake.max_origin_distance_m`,
  `tolerances.horizontal_m`, `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Unknown when:** there is no anchor pair; the drawing-unit factor is
  undetermined; the survey index or the model audit is missing.
- **Feedback must state:** Ds, the model extent, the offset in the scene
  file, the median residual vector in metres and the number of pairs. Likely
  causes to choose from: geometry left at survey coordinates, offset applied
  twice, offset stored with the wrong sign, unit factor applied to the
  offset.

### G3 — Degraded input is declared

- **Requirements:** REQ-005
- **Category:** intake
- **Severity:** blocker
- **Decided by:** code
- **Method:** Two conditions. (1) Scene `source.degraded` is true when the
  file named by `survey.file` has the extension `.pdf`, and is absent or
  false otherwise. (2) When the extension is `.pdf`,
  `intake.accept_degraded_pdf` is true. For a PDF input this version has no
  survey reader, so every criterion that needs D2 is `unknown` with the
  prefix `undecidable:`.
- **Threshold:** 2 of 2 conditions hold.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `survey.file`, `intake.accept_degraded_pdf`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Unknown when:** `scene.json` or the contract is missing or does not
  parse.
- **Feedback must state:** the file extension, the value of
  `source.degraded`, the value of `intake.accept_degraded_pdf`, and which
  condition failed.

### G4 — Contour elevations follow the declared interval

- **Requirements:** REQ-025
- **Category:** intake
- **Severity:** advisory
- **Decided by:** code
- **Method:** For each entity of derived class `contour_major` or
  `contour_minor` with a level e in metres, compute r = e modulo
  `survey.contour_interval_m`. The contour is off-interval when the smaller
  of r and (interval − r) is greater than `tolerances.terrain_fit_m`. Count
  off-interval contours and contours whose vertices do not share one level.
  P2 reads this list and excludes those contours from its deciding set.
- **Threshold:** 0 off-interval contours and 0 contours with mixed levels.
- **Basis:** Design proposal, no published anchor. The count is a report for
  a person, because the evaluator cannot see whether the builder reported
  the same contours.
- **Contract fields:** `survey.contour_interval_m`,
  `tolerances.terrain_fit_m`, `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_intake.py`
- **Evidence:** `evidence/intake.json`
- **Unknown when:** the survey index is missing; the drawing-unit factor is
  undetermined; the survey has no contour with a level.
- **Feedback must state:** each off-interval contour by handle and layer with
  its level and the nearest interval multiple, and whether the terrain mesh
  passes through it (the P2 residual at its vertices).

**Completeness**

### C1 — Omission: every source entity in a feature class is in the model

- **Requirements:** REQ-037, REQ-030, REQ-036
- **Category:** completeness
- **Severity:** blocker
- **Decided by:** code
- **Method:** For each feature class k, the expected set Ek is every
  geometry-bearing entity in the survey index whose derived class is k. An
  entity is found when a model feature exists whose `survey_source` `class`
  is k and whose `handles` contain the entity's handle. The share for class
  k is found divided by expected. Entities with derived class `unresolved`
  that a feature claims are counted under `heuristic_claims` by class and do
  not decide the result. Annotation entities (not geometry-bearing) in a
  feature class that no feature claims are counted under
  `unclaimed_annotations` by layer and do not decide the result. The verdict
  field `per_class` takes `expected` and `found` from this check. The status
  is `not_applicable` when every Ek is empty.
- **Threshold:** share = 100% for every feature class whose expected set is
  not empty.
- **Basis:** Design proposal, no published anchor. The per-class form follows
  the finding of Biljecki et al. 2016 that a total hides failures
  concentrated in a few objects.
- **Contract fields:** `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Unknown when:** the survey index or the model audit is missing; the
  layer map cannot be read.
- **Feedback must state:** per class, expected and found; every missing
  entity by handle, layer, DXF type and survey coordinates of its first
  vertex; and, when a feature of another class claims the handle, that
  feature's ID and class. Likely causes to choose from: entity dropped in
  conditioning, entity built under a different class from the confirmed
  layer map, handle not written to `survey_source`.

### C2 — Commission: nothing in the model without a source

- **Requirements:** REQ-037
- **Category:** completeness
- **Severity:** blocker
- **Decided by:** code
- **Method:** Count A: groups and component instances in the audit lists
  `features` and `unattributed` that hold geometry, whose name is not an
  entry of `context_entities` (exact string match), and that have no
  `survey_source` or none of whose handles exists in the survey index. Count
  B: features all of whose geometry-bearing handles have derived class
  `ignore`. Count C: for each handle claimed by more than one feature, the
  number of claims beyond the first. Count D: loose edges plus loose faces at
  the model root. The measured value is A + B + C + D.
- **Threshold:** A + B + C + D = 0.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `context_entities`, `survey.file`,
  `classification.layer_map`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Unknown when:** the survey index or the model audit is missing.
- **Feedback must state:** A, B, C and D separately; each offending object
  by name, entity path, tag and bounding-box centre in survey coordinates;
  for C the handle and every feature that claims it; for D the bounding box
  of the loose geometry in survey coordinates. Likely causes to choose
  from: feature built twice, helper geometry left in the model, context
  object not declared in the contract, an ignored layer modelled.

### C3 — Unclassified source entities

- **Requirements:** REQ-010, REQ-012
- **Category:** completeness
- **Severity:** major
- **Decided by:** code
- **Method:** U is the number of model-space entities whose derived class is
  `unresolved` and whose handle is neither claimed by a model feature nor
  listed in a `source_handles` array of scene `terrain.breaklines`. N is the
  number of all model-space entities. The share is U divided by N. Report U
  by layer beside the per-layer counts in scene `unclassified`, and the
  difference per layer. The difference is reported and does not decide the
  result, because terrain inputs classified by a geometric heuristic carry
  no handle in the scene file.
- **Threshold:** share ≤ `classification.max_unclassified_share`.
- **Basis:** Contract placeholder; no published figure exists.
- **Contract fields:** `classification.max_unclassified_share`,
  `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_completeness.py`
- **Evidence:** `evidence/completeness.json`
- **Unknown when:** the survey index is missing; the layer map cannot be
  read; N = 0.
- **Feedback must state:** U, N, the share and the ceiling; U by layer with
  the DXF types on each layer; the layers where the scene's count differs
  from the evaluator's. Likely causes to choose from: layer missing from the
  confirmed map, entities classified by a heuristic the evaluator cannot
  re-derive.

**Positional accuracy**

### P1 — Horizontal fidelity of features

- **Requirements:** REQ-030, REQ-031, REQ-032, REQ-033, REQ-034
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** For each feature f let S be the defining vertices of the
  geometry-bearing source entities it claims, moved to the model frame; M
  its model vertices; O the polyline or polygon through scene
  `geometry.points`; t = `tolerances.horizontal_m`; and w the `thickness`
  value in its `survey_source` dimensions. w is 0 when the entry is absent,
  and 0 for `wall` and `retaining_wall` when T2 rule (b) or (c) rejects the
  entry. All distances are plan distances. (a) Coverage. Class `tree` or
  `service`: every claimed INSERT and POINT position (when the feature
  claims none, the centre of the smallest claimed CIRCLE) is within t of the
  instance origin, or of the plan centre of the bounding box for a group.
  Classes `building`, `road`, `paving`,
  `water`, `boundary`: every vertex in S is within t of a vertex in M.
  Classes `wall`, `retaining_wall`, `fence`, `hedge`, `kerb`: every vertex
  in S is within t of the plan footprint of f (the union of the plan
  projections of its faces, or of its edges when it has no face). (b)
  Containment, all classes except `tree` and `service`: every vertex in M is
  within t + w of O, or lies inside O when the scene geometry type is
  `polygon` and the class is `road`, `paving` or `water`. (c) Scene outline:
  every point of scene `geometry.points` is within t of the true geometry
  (segments, arcs, circles) of the claimed source entities. A point that
  fails (c) counts as a violation for every class except `road`, `kerb` and
  `paving`, where it is reported under `closing_points` and does not decide
  the result. The measured values are the number of features with a
  violation and the largest distance, in total, per class and per feature.
- **Threshold:** 0 violations of (a), (b) or (c); every distance ≤
  `tolerances.horizontal_m`.
- **Basis:** Geometry is copied from the survey, not estimated. The contract
  default is anchored to the val3dity snap tolerance of 0.001 and the 1 mm
  snapping used in city-model audits.
- **Contract fields:** `tolerances.horizontal_m`, `survey.file`,
  `classification.layer_map`
- **Script:** `evaluator/checks/check_positions.py`
- **Evidence:** `evidence/positions.json`
- **Unknown when:** the drawing-unit factor is undetermined; the survey
  index, the model audit or `scene.json` is missing; a feature has no scene
  feature with its `feature_id` (that feature is not measured).
- **Feedback must state:** each failing feature by ID, class and name; which
  of (a), (b), (c) failed; the largest distance in metres and the survey
  coordinates where it occurs; and the residual vector when all vertices of
  the feature are shifted alike. Likely causes to choose from: feature moved
  or rotated, vertex dropped or merged in conditioning, arc tessellated off
  the curve, offset applied per feature, wall offset to the wrong side.

### P2 — Terrain fit at the levels used in the build

- **Requirements:** REQ-021, REQ-024
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The deciding set is every level in the survey index (D2),
  except the handles in `holdout.json` when the build kind is `validation`,
  and except the vertices of contours that G4 lists as off-interval or
  mixed. For each level the residual is zT at its plan position plus the Z
  of scene `origin_offset`, minus the survey level. The deciding tolerance
  is `tolerances.terrain_fit_m` when scene `terrain.decimated` is absent or
  false, and `tolerances.terrain_decimation_m` when it is true. A level
  whose zT is `outside` is a violation. Report n, the largest absolute
  residual and the root mean square of the residuals, each in total and by
  kind (spot, contour vertex, breakline vertex), and label them "fit". These
  figures show that the mesh honours the survey. They are not accuracy
  figures and are never reported as such. Report the residuals at the
  excluded contours separately.
- **Threshold:** every absolute residual ≤ `tolerances.terrain_fit_m`
  (undecimated) or ≤ `tolerances.terrain_decimation_m` (decimated); 0 levels
  outside the mesh.
- **Basis:** The undecimated value is a copy tolerance anchored to the
  val3dity snap tolerance. The decimated value follows the RICS rule that a
  point interpolated from a terrain model stays within twice the height
  band; reading that rule as a decimation limit is a design proposal.
- **Contract fields:** `tolerances.terrain_fit_m`,
  `tolerances.terrain_decimation_m`, `validation.holdout_fraction`,
  `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Unknown when:** P6 does not pass; the deciding set is empty; the
  drawing-unit factor is undetermined; `holdout.json` is missing on a
  validation build whose `validation.holdout_fraction` is above 0; the
  survey index or the model audit is missing.
- **Feedback must state:** which tolerance applied and why; n; every
  violating level by handle, kind, survey coordinates, survey level, mesh
  level and signed residual; whether the residuals share one sign and size
  (a vertical shift) or cluster in one area. Likely causes to choose from:
  vertical offset or unit error, level dropped as an outlier, decimation
  beyond tolerance, mesh trimmed inside the surveyed area, stitching moved
  terrain vertices.

### P3 — Terrain accuracy at withheld levels

- **Requirements:** REQ-023
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** The status is `not_applicable` when the build kind is
  `delivery` or when `validation.holdout_fraction` is 0. Otherwise the
  checkpoints are the levels whose handles are in `holdout.json`. Leak test:
  count checkpoints that have a terrain vertex within
  `tolerances.horizontal_m` in plan while no other source vertex that is not
  withheld lies within `tolerances.horizontal_m` of the checkpoint in plan.
  For each checkpoint the error is zT at its plan position plus the Z of
  scene `origin_offset`, minus the survey level. n is the number of
  checkpoints. RMSE is the square root of the mean squared error and MAX is
  the largest absolute error. Decide in this order: (1) leak count above 0:
  `fail`. (2) any checkpoint `outside` the mesh: `fail`. (3) MAX greater
  than `tolerances.terrain_max_error_m`: `fail`. (4) n less than
  `validation.min_checkpoints_for_claim`: `unknown` with the prefix
  `undecidable:`; report RMSE and MAX as indicative and make no statement
  that the terrain complies. (5) RMSE greater than
  `tolerances.terrain_rmse_m`: `fail`. (6) otherwise `pass`. Always report n
  beside RMSE and MAX, and the errors per checkpoint.
- **Threshold:** RMSE ≤ `tolerances.terrain_rmse_m` and MAX ≤
  `tolerances.terrain_max_error_m` with n ≥
  `validation.min_checkpoints_for_claim`; leak count = 0.
- **Basis:** RMSE of one third of the contour interval: Historic England
  2009 and ASPRS 1990 Class 1. Minimum of 30 independent checkpoints: ASPRS
  Positional Accuracy Standards, Edition 2. The hard maximum of half the
  interval is a design proposal with no published anchor; the research
  report proposed 90% within half the interval instead.
- **Contract fields:** `tolerances.terrain_rmse_m`,
  `tolerances.terrain_max_error_m`, `validation.min_checkpoints_for_claim`,
  `validation.holdout_fraction`, `tolerances.horizontal_m`, `survey.file`,
  `classification.layer_map`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Unknown when:** n is below `validation.min_checkpoints_for_claim` and
  steps (1) to (3) did not fail; P6 does not pass; X3 does not pass (the
  checkpoints are not trustworthy); `holdout.json`, the survey index or the
  model audit is missing; the drawing-unit factor is undetermined.
- **Feedback must state:** n, RMSE, MAX and both thresholds; each checkpoint
  whose absolute error exceeds `tolerances.terrain_max_error_m` by handle,
  survey coordinates and signed error; whether the large errors lie along a
  line or in one area; for a leak, the handles. Likely causes to choose
  from: bank top and toe missing as breaklines, flat triangles between
  contours, contour mis-joined across a label, withheld level used in the
  build.

### P4 — No flat triangles outside level areas

- **Requirements:** REQ-022
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** A terrain triangle is flat when the difference between its
  highest and lowest vertex is no greater than `tolerances.terrain_fit_m`.
  A polygon in scene `terrain.level_areas` is accepted only when one level
  or more from the survey index lies inside it or within
  `tolerances.horizontal_m` of its boundary, and all such levels agree
  within `tolerances.terrain_fit_m`. Count flat triangles whose centroid is
  not inside an accepted level area and not inside the plan outline of a
  `water` feature. Report the count, the plan area of those triangles and
  the list of declared level areas that were not accepted. Also report,
  without deciding on it, the number of interior terrain vertices that are
  lower than every vertex they share an edge with and have no level within
  `tolerances.horizontal_m` in plan (pits).
- **Threshold:** 0 flat triangles outside accepted level areas.
- **Basis:** Gold and Dakowicz (ISPRS 2002) show that skeleton points remove
  all flat triangles from a contour TIN. The rule for accepting a declared
  level area is a design proposal, no published anchor.
- **Contract fields:** `tolerances.terrain_fit_m`,
  `tolerances.horizontal_m`, `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Unknown when:** P6 does not pass; the model audit or `scene.json` is
  missing; the survey index is missing while the scene declares one level
  area or more.
- **Feedback must state:** the count and plan area; the flat triangles
  grouped by the contour level they sit on, with the survey coordinates of
  each group's centre; each level area that was not accepted and the levels
  that disagree inside it. Likely causes to choose from: no skeleton or
  ridge and valley points inserted, spot levels inside a closed contour not
  used, level area declared without survey support.

### P5 — Objects sit on the terrain

- **Requirements:** REQ-040, REQ-030, REQ-032, REQ-034, REQ-036
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** s = `tolerances.grounding_stitched_m`, p =
  `tolerances.grounding_placed_m`. Gaps are model Z minus zT at the same
  plan position; positive is floating, negative is sunk. Stitched classes
  (`building`, `wall`, `road`, `kerb`, `paving`): for the base vertex b of
  every plan cluster (D5), (i) the absolute gap is no greater than s and
  (ii) a terrain vertex lies within s of b in 3D; and (iii) every base edge
  of a `building` or `wall`, and every boundary edge of a `road`, `kerb` or
  `paving` surface (an edge with exactly one adjacent face in the feature),
  is matched in the terrain within s (D5). Class `retaining_wall`: at every
  plan cluster, zT lies between the lowest vertex of the cluster minus s and
  the highest vertex plus s.
  Class `tree`: the absolute gap between the lowest world vertex of the
  instance and zT at the instance origin is no greater than p. Classes
  `fence` and `hedge`: the absolute gap at the base vertex of every plan
  cluster is no greater than p, and so is the gap at every plan crossing of
  the scene outline with a terrain edge, where the feature's Z is its
  lowest point on the vertical line through the crossing. Classes
  `boundary` and `service`: the absolute gap of every vertex is no greater
  than p. A vertex whose zT is `outside` is a violation. `water` is measured
  in P8. The status is `not_applicable` when the model has no feature.
- **Threshold:** 0 objects with a violation; stitched gaps ≤
  `tolerances.grounding_stitched_m`; placed gaps ≤
  `tolerances.grounding_placed_m`.
- **Basis:** Shared terrain edges follow the terrain-intersection method of
  Yan et al. (ISPRS Annals 2019). Both numeric values, and the assignment of
  classes to stitched or placed, are design proposals with no published
  anchor.
- **Contract fields:** `tolerances.grounding_stitched_m`,
  `tolerances.grounding_placed_m`, `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_grounding.py`
- **Evidence:** `evidence/grounding.json`
- **Unknown when:** P6 does not pass; the model audit is missing; a
  feature's class is not one of the feature classes of D2 (that feature is
  not measured).
- **Feedback must state:** each failing object by feature ID, class and
  name; the rule that failed ((i), (ii), (iii) or the class rule); the
  largest signed gap in metres and the survey coordinates where it occurs;
  whether every base vertex of the object has the same gap. Likely causes to
  choose from: object placed before the terrain was re-triangulated, feature
  outline not inserted as a terrain constraint, base set to one level on
  sloping ground, object outside the terrain extent.

### P6 — Terrain mesh integrity

- **Requirements:** REQ-020
- **Category:** positional accuracy
- **Severity:** blocker
- **Decided by:** code
- **Method:** Four conditions on the audit's `terrain` list. (1) It holds
  exactly 1 entity. (2) Every face of that entity is a triangle with no
  inner loop. (3) Every face has a front-face normal with a Z component
  greater than 0. (4) Single value in Z: for every terrain vertex and every
  face centroid, count the terrain faces whose plan projection contains the
  point at more than `tolerances.horizontal_m` from that face's plan
  boundary; the count is no greater than 1 for every point. This criterion
  is a blocker because zT, and with it P2, P3, P4, P5 and P7, is undefined
  when it fails.
- **Threshold:** 1 terrain entity; 100% of faces are triangles; 100% of
  face normals point up; 0 points covered by more than 1 face.
- **Basis:** The research report rates terrain shape as major. Raising this
  part to blocker is a design proposal, no published anchor. SketchUp's
  terrain tools need a surface that does not fold over itself.
- **Contract fields:** `tolerances.horizontal_m`, `tags`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Unknown when:** the model audit is missing; the contract's `tags` does
  not contain the terrain tag of D6.
- **Feedback must state:** which condition failed; for (1) the names and
  tags of the entities found; for (2) and (3) the face count and the survey
  coordinates of the centre of each group of offending faces; for (4) the
  survey coordinates of the overlap. Likely causes to choose from: terrain
  not tagged or nested in another group, faces created on the ground plane
  and left facing down, vertical faces at a retaining wall, overhang from
  mis-joined contours.

### P7 — Retaining walls appear in the terrain as paired breaklines

- **Requirements:** REQ-031
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** The status is `not_applicable` when the model has no
  `retaining_wall` feature. For each such feature, take the entries of scene
  `terrain.breaklines` with `kind` `hard` whose `source_handles` share a
  handle with the feature. A breakline is realised when every segment
  between consecutive points is matched in the terrain within
  `tolerances.grounding_stitched_m` (D5). The wall passes
  when it has 2 realised breaklines or more and two of them differ in Z by
  more than `tolerances.terrain_fit_m` at one pair of nearest points or
  more.
- **Threshold:** 100% of retaining walls have ≥ 2 realised hard breaklines
  at different levels.
- **Basis:** Design proposal, no published anchor. Paired breaklines are an
  engineering inference in the research report, not a published method.
- **Contract fields:** `tolerances.grounding_stitched_m`,
  `tolerances.terrain_fit_m`
- **Script:** `evaluator/checks/check_terrain.py`
- **Evidence:** `evidence/terrain.json`
- **Unknown when:** P6 does not pass; the model audit or `scene.json` is
  missing.
- **Feedback must state:** each failing wall by feature ID and handles; the
  number of hard breaklines declared for it and the number realised; for an
  unrealised breakline, the first point pair with no edge chain, in survey
  coordinates. Likely causes to choose from: wall line used as one soft
  breakline, breaklines dropped by decimation, breakline handles not
  recorded in the scene file.

### P8 — Water surfaces are level at the surveyed water level

- **Requirements:** REQ-035
- **Category:** positional accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** The status is `not_applicable` when the model has no `water`
  feature. For each `water` feature read the `water_level` dimension from
  `survey_source`. It must have provenance `measured` and a source that T2
  rule (c) accepts; a `water_level` with provenance `assumed` is a failure
  because the contract carries no default for it. For every vertex of the
  feature, the absolute difference between its Z plus the Z of scene
  `origin_offset` and the `water_level` value is no greater than
  `tolerances.terrain_fit_m`.
- **Threshold:** 100% of water features have every vertex within
  `tolerances.terrain_fit_m` of a measured water level.
- **Basis:** Design proposal, no published anchor. The contract has no water
  tolerance; this reuses the tolerance for fit to a surveyed level.
- **Contract fields:** `tolerances.terrain_fit_m`, `survey.file`,
  `classification.layer_map`
- **Script:** `evaluator/checks/check_grounding.py`
- **Evidence:** `evidence/grounding.json`
- **Unknown when:** a water feature has no `water_level` dimension, or its
  source cannot be resolved in the survey index (that feature is not
  measured); the model audit is missing.
- **Feedback must state:** each failing feature by ID; the water level and
  its source; the lowest and highest vertex level of the surface; the
  largest difference. Likely causes to choose from: surface draped on the
  terrain, level taken from a bank spot level, level assumed.

**Logical consistency**

### L1 — Solids are closed and 2-manifold

- **Requirements:** REQ-053, REQ-030, REQ-031
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** The status is `not_applicable` when the model has no feature
  of a solid class. For every feature of a solid class: route A passes when
  the SketchUp solid test in the audit is true. Route B passes when, for
  the feature's object in `evidence/mesh/model.obj`, trimesh reports
  `is_watertight` true and a body count of 1, and the val3dity report for
  the object contains none of the codes 101, 102, 104, 302, 303, 305, 306,
  401. val3dity runs with its snap tolerance set to
  `tolerances.horizontal_m`, its distance-to-plane tolerance set to
  `tolerances.planarity_m` and its normal tolerance set to
  `tolerances.normals_deg`. The feature passes when both routes pass.
  Disagreement between the routes is a failure (see "When two routes
  disagree"). The verdict field `per_class` takes `valid_solids` from this
  check.
- **Threshold:** 100% of solid-class features pass on both routes.
- **Basis:** val3dity (Ledoux 2018), which validates ISO 19107 solids; the
  tolerances are its defaults, carried in the contract. Biljecki et al. 2016
  found invalid solids usually look correct on inspection.
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.planarity_m`,
  `tolerances.normals_deg`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Unknown when:** the running SketchUp version has no solid test (route A
  missing); trimesh or val3dity is not installed or fails to run (route B
  missing); the model audit or the mesh file is missing.
- **Feedback must state:** each failing feature by ID, class and name; the
  result of each route; the val3dity codes; the number of open edges and
  the survey coordinates of the first one. Likely causes to choose from:
  base or top face missing, vertices not merged at corners, stray internal
  face, two shells in one group.

### L2 — Solid faces point outward

- **Requirements:** REQ-053
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** The status is `not_applicable` when the model has no feature
  of a solid class. For every solid-class feature that passes L1, on its
  object in `evidence/mesh/model.obj` (wound from the SketchUp front side):
  trimesh reports `is_winding_consistent` true and a signed volume greater
  than 0, and the val3dity report contains neither code 307 nor code 405.
  The number of reversed faces is the number of faces whose winding trimesh
  changes when asked to make the object outward-facing. A feature that fails
  L1 is not measured.
- **Threshold:** 100% of measured solids pass; 0 reversed faces.
- **Basis:** val3dity codes 307 and 405 (Ledoux 2018).
- **Contract fields:** `tolerances.horizontal_m`, `tolerances.planarity_m`,
  `tolerances.normals_deg`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Unknown when:** a solid-class feature fails L1 and no measured feature
  fails L2; trimesh or val3dity is not installed or fails to run; the mesh
  file is missing.
- **Feedback must state:** each failing feature by ID; the number of
  reversed faces out of the total; whether the whole solid is inside out
  (negative volume) or single faces are reversed, with the survey
  coordinates of one reversed face. Likely causes to choose from: face drawn
  on the ground plane, extrusion direction negative, faces not oriented
  after the build.

### L3 — Faces are planar

- **Requirements:** REQ-053
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** For every face in the audit (features, terrain and
  unattributed objects): route A computes, from the audit geometry, d = the
  largest distance from a loop vertex to the least-squares plane through
  the face's vertices, and a = the largest angle between that plane's
  normal and the normal of any triangle of the face's triangulation. The
  face passes route A when d is no greater than `tolerances.planarity_m` and
  a is no greater than `tolerances.normals_deg`. Route B passes when the
  val3dity report for the object contains neither code 203 nor code 204,
  with the tolerances set as in L1. A face passes when both routes pass.
- **Threshold:** 100% of faces: d ≤ `tolerances.planarity_m` and a ≤
  `tolerances.normals_deg`.
- **Basis:** val3dity defaults (0.01 distance to plane, 20 degrees), carried
  in the contract. Non-planar polygons were the most common error in the
  audit by Biljecki et al. 2016.
- **Contract fields:** `tolerances.planarity_m`, `tolerances.normals_deg`,
  `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Unknown when:** val3dity is not installed or fails to run; the model
  audit or the mesh file is missing.
- **Feedback must state:** each object with a failing face, by feature ID;
  the number of failing faces; the largest d in metres and a in degrees;
  the survey coordinates of the worst face. Likely causes to choose from:
  roof or base polygon drawn through terrain-projected vertices, vertices
  moved after the face was made.

### L4 — No intersecting or duplicated solids

- **Requirements:** REQ-041
- **Category:** logical consistency
- **Severity:** blocker
- **Decided by:** code
- **Method:** The status is `not_applicable` when the model has fewer than 2
  features of a solid class. For every unordered pair of solid-class
  features that both pass L1 and whose axis-aligned bounding boxes overlap,
  compute the boolean intersection I of their objects from
  `evidence/mesh/model.obj`. The thickness of the overlap is 2 × volume(I) ÷
  surface area(I), and 0 when I is empty. The pair intersects when the
  thickness is greater than `tolerances.horizontal_m`. An intersecting pair
  is labelled `duplicate` when every vertex of each solid lies within
  `tolerances.horizontal_m` of a vertex of the other. Solids that touch on
  a shared face do not intersect under this rule. Pairs with a solid that
  fails L1 are not measured.
- **Threshold:** 0 intersecting pairs.
- **Basis:** Design proposal, no published anchor. val3dity codes 501 and
  502 cover the same defect but apply only to solids declared as parts of
  one composite, which an OBJ file cannot express.
- **Contract fields:** `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_solids.py`
- **Evidence:** `evidence/solids.json`
- **Unknown when:** a solid-class feature fails L1 and no measured pair
  intersects; the boolean operation fails on a pair; trimesh or its boolean
  engine is not installed; the mesh file is missing.
- **Feedback must state:** each intersecting pair by feature IDs and
  classes; the overlap volume and thickness; the label `duplicate` where it
  applies; the survey coordinates of the overlap's centre. Likely causes to
  choose from: feature built twice, wall run through a building instead of
  stopping at its face, overlapping source outlines extruded separately.

### L5 — Model root and grouping

- **Requirements:** REQ-050, REQ-032
- **Category:** logical consistency
- **Severity:** major
- **Decided by:** code
- **Method:** Four counts from the audit. (1) Loose edges plus loose faces
  at the model root. (2) Scene feature IDs that match no model feature, or
  more than 1. (3) Features and terrain entities with an empty name. (4)
  Features nested inside another feature.
- **Threshold:** each of the 4 counts = 0.
- **Basis:** Design proposal, no published anchor. Trimble's performance
  guidance recommends groups and components over loose geometry.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Unknown when:** the model audit or `scene.json` is missing.
- **Feedback must state:** the four counts; for (1) the number of loose
  edges and faces and their bounding box in survey coordinates; for (2) the
  feature IDs and how many model entities each matched; for (3) and (4) the
  entity paths.

### L6 — Trees are instances of shared definitions

- **Requirements:** REQ-033, REQ-054
- **Category:** logical consistency
- **Severity:** major
- **Decided by:** code
- **Method:** The status is `not_applicable` when the model has no `tree`
  feature. (1) Count `tree` features whose entity kind in the audit is not
  component instance. (2) Count the distinct definitions used by `tree`
  features.
- **Threshold:** count (1) = 0; count (2) ≤ `budgets.max_tree_definitions`.
- **Basis:** Trimble's performance guidance (components over unique
  geometry). The definition budget is a contract placeholder with no
  published anchor.
- **Contract fields:** `budgets.max_tree_definitions`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Unknown when:** the model audit is missing.
- **Feedback must state:** the number of tree features, the number that are
  groups, the number of distinct definitions and the budget; the definition
  names with their instance counts.

**Thematic accuracy**

### T1 — Tags match the confirmed class

- **Requirements:** REQ-051, REQ-036
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** Four counts. (1) Features whose tag differs from the D6 tag of
  their expected class. The expected class is the derived class shared by
  all the feature's geometry-bearing handles whose derived class is a
  feature class; when those handles disagree the feature counts as a
  mismatch; when none has a feature class, the expected class is the
  `class` in `survey_source` and the feature is also listed under
  `heuristic_class`. (2) Terrain entities whose tag is not the terrain tag
  of D6. (3) Tags in the model that are not in the contract's `tags`, the
  built-in untagged layer excepted. (4) Purgeable items: tags with no
  entity, materials with no use, definitions with no instance.
- **Threshold:** each of the 4 counts = 0.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `tags`, `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Unknown when:** a tag in D6 is missing from the contract's `tags`; the
  model audit or the survey index is missing.
- **Feedback must state:** the four counts; each mismatched feature by ID
  with its tag, its expected class and the expected tag; the names of extra
  tags; the names of purgeable items by kind.

### T2 — Dimensions and their provenance

- **Requirements:** REQ-030, REQ-031, REQ-033, REQ-038
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** t = `tolerances.horizontal_m`, used here as the copy tolerance
  for any dimension. For each feature and each entry of its `survey_source`
  `dimensions`: (a) Required entries exist: `building` needs `height`;
  `wall` and `retaining_wall` need `height` and `thickness`; `fence` and
  `hedge` need `height`; `tree` needs `height` and `crown_diameter`. (b) An
  entry with provenance `assumed` equals its contract default within t:
  building height `defaults.building_height_m`; wall and retaining-wall
  height `defaults.wall_height_m` and thickness `defaults.wall_thickness_m`;
  fence height `defaults.fence_height_m`; hedge height
  `defaults.hedge_height_m`; tree height `defaults.tree_height_m` and crown
  diameter `defaults.tree_crown_diameter_m`. An assumed entry with no
  contract default fails. (c) An entry with provenance `measured` has a
  `source` of the form `handle:<DXF handle>` or `schedule:<row>:<column>`.
  A handle must name a TEXT, MTEXT or INSERT in the survey index whose text
  or attribute values contain a decimal number that equals the value within
  t, either as written or after the drawing-unit factor; or a CIRCLE whose
  diameter equals the value within t. A schedule reference must name a cell
  of the file `survey.tree_schedule` holding such a number. A measured
  entry whose source fails this test is reported as "measured without a
  verifiable source" and fails. (d) The geometry realises the value within
  t: building `height` is the highest minus the lowest vertex Z of the
  feature; wall, retaining-wall, fence and hedge `height` is the highest
  minus the lowest vertex Z in every plan cluster; tree `height` is the Z
  extent of the instance and `crown_diameter` is the largest plan distance
  between two of its vertices. `thickness` and `stem_diameter` are not
  measured on geometry. (e) The verdict field `assumed_dimensions` lists
  every assumed entry as `<feature_id>:<dimension>=<value>`; it is filled
  whatever the status.
- **Threshold:** 0 dimension entries fail (a), (b), (c) or (d).
- **Basis:** Design proposal, no published anchor. The defaults are contract
  placeholders. The 0.8 m mean absolute error in Biljecki et al. 2017 is a
  benchmark for inferred building heights only and is not a tolerance here.
- **Contract fields:** `tolerances.horizontal_m`,
  `defaults.building_height_m`, `defaults.wall_height_m`,
  `defaults.wall_thickness_m`, `defaults.fence_height_m`,
  `defaults.hedge_height_m`, `defaults.tree_height_m`,
  `defaults.tree_crown_diameter_m`, `survey.tree_schedule`, `survey.file`
- **Script:** `evaluator/checks/check_dimensions.py`
- **Evidence:** `evidence/dimensions.json`
- **Unknown when:** `survey.tree_schedule` is set and the file is missing
  or unreadable while an entry cites it; the model audit or the survey
  index is missing; the drawing-unit factor is undetermined.
- **Feedback must state:** each failing entry by feature ID, class and
  dimension name; its value and provenance; which of (a) to (d) failed; for
  (b) the contract field and its value; for (c) the source cited and what
  the evaluator found there; for (d) the measured extent. Likely causes to
  choose from: default applied but marked measured, annotation read from
  the wrong text, instance scaled on one axis only, height taken from the
  wrong ground level.

### T3 — Source attributes on every feature

- **Requirements:** REQ-052
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** For each feature, the `survey_source` dictionary must satisfy
  six conditions (keys as in D4). (1) `feature_id` equals the `id` of
  exactly 1 scene feature. (2) `handles` has 1 entry or more and every entry
  exists in the survey index. (3) `layer` equals the DXF layer of the first
  handle. (4) `class` is a feature class and equals the scene feature's
  `class`. (5) `rule` is not empty and equals the scene feature's
  `source.rule`. (6) `dimensions` parses and every entry has a numeric
  `value` and a `provenance` of `measured` or `assumed`. Count the features
  that fail any condition.
- **Threshold:** 100% of features satisfy all 6 conditions.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Unknown when:** the model audit, the survey index or `scene.json` is
  missing.
- **Feedback must state:** each failing feature by entity path and name; the
  conditions it fails; the value found and the value expected for each.

### T4 — Model units and coordinate reference

- **Requirements:** REQ-055
- **Category:** thematic accuracy
- **Severity:** major
- **Decided by:** code
- **Method:** (1) The model's length unit in the audit equals the contract's
  `units`. (2) Only when `survey.crs_epsg` is not null: scene `crs_epsg`
  equals it, and the CRS record in the audit carries the same EPSG code.
  When `survey.crs_epsg` is null, condition (2) is not counted.
- **Threshold:** 100% of the counted conditions hold (1 or 2 conditions).
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** `units`, `survey.crs_epsg`
- **Script:** `evaluator/checks/check_structure.py`
- **Evidence:** `evidence/structure.json`
- **Unknown when:** `survey.crs_epsg` is not null and the running SketchUp
  version does not expose a CRS record; the model audit is missing.
- **Feedback must state:** the model's unit and the contract's; the EPSG
  code in the contract, in the scene file and in the model.

**Budget**

### M1 — Model stays within its budgets

- **Requirements:** REQ-054
- **Category:** budget
- **Severity:** major
- **Decided by:** code
- **Method:** From the audit's expanded totals (D3): faces, edges, component
  instances (groups excluded), and the number of materials in the model.
  Compare each with its budget. Report the face count by class and for the
  terrain.
- **Threshold:** faces ≤ `budgets.max_faces`; edges ≤ `budgets.max_edges`;
  component instances ≤ `budgets.max_component_instances`; materials ≤
  `budgets.max_materials`.
- **Basis:** Contract placeholders. No vendor publishes a numeric limit, so
  the values must be set per project for the target renderer.
- **Contract fields:** `budgets.max_faces`, `budgets.max_edges`,
  `budgets.max_component_instances`, `budgets.max_materials`
- **Script:** `evaluator/checks/check_budget.py`
- **Evidence:** `evidence/budget.json`
- **Unknown when:** the model audit is missing.
- **Feedback must state:** each count with its budget and the excess; the
  face count by class and for the terrain; the three objects with the most
  faces. Likely causes to choose from: terrain not decimated, 3D trees where
  the contract asks for 2D, curves tessellated finely.

**Process**

### X1 — Contract is valid and unchanged

- **Requirements:** REQ-061
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) `contract.yaml` validates against
  `contracts/schemas/job-contract.schema.json`; count the schema errors.
  (2) Only when the round is above 1: the SHA-256 of `contract.yaml` equals
  the contract hash recorded in `round-1/eval/evidence/inputs.json`. The
  check reads the whole file and no single field.
- **Threshold:** 0 schema errors; in rounds above 1, the 2 hashes are
  equal.
- **Basis:** Design proposal, no published anchor. Thresholds fixed before
  the build are what make the evaluator independent.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Unknown when:** `contract.yaml` is missing; the round is above 1 and
  `round-1/eval/evidence/inputs.json` is missing.
- **Feedback must state:** the schema errors with their paths; both hashes.
  When X1 fails, state that no other threshold in this verdict can be
  relied on.

### X2 — The evaluator worked on an unchanged copy with unchanged rules

- **Requirements:** REQ-063
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** Count mismatches among four comparisons. (1) The SHA-256 of
  `eval/model.skp` equals that of `build/model.skp` at copy time. (2) Both
  hashes are the same again after the last check. (3) The file path
  recorded in the model audit is the copy's path and the audit's
  `Model#modified?` value is false. (4) Only when the round is above 1: the
  digest of protected files in `evidence/inputs.json` equals the one in
  `round-1/eval/evidence/inputs.json`.
- **Threshold:** 0 mismatches.
- **Basis:** Design proposal, no published anchor.
- **Contract fields:** none
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Unknown when:** `build/model.skp` is missing; the model audit is
  missing; the round is above 1 and `round-1/eval/evidence/inputs.json` is
  missing.
- **Feedback must state:** which comparison failed, with both values; for
  (4) the protected files whose hash changed. State that the verdict does
  not describe the submitted model when (1), (2) or (3) fails.

### X3 — The withheld levels are the selector's

- **Requirements:** REQ-023, REQ-067
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** (1) Scene `build_kind` equals the build kind the evaluator
  derived (see "Build kind and round"). (2) Validation build: running
  `evaluator/select_holdout.py` on the survey index with
  `validation.holdout_fraction` and `validation.holdout_seed` gives exactly
  the handles in `holdout.json`. (3) Validation build: the set of scene
  `withheld_levels` equals the set of handles in `holdout.json`. (4)
  Delivery build: scene `withheld_levels` is absent or empty. Conditions
  that belong to the other build kind are not counted. The selector takes
  the spot levels of the survey index that are not vertices of the plan
  convex hull of all levels, sorts them by handle, shuffles them with a
  generator seeded by `validation.holdout_seed`, and returns the first
  floor(`validation.holdout_fraction` × count) handles.
- **Threshold:** 0 counted conditions fail.
- **Basis:** Design proposal, no published anchor. Withholding checkpoints
  the surface never saw is what makes P3 an accuracy test in the sense of
  the ASPRS standard.
- **Contract fields:** `validation.holdout_fraction`,
  `validation.holdout_seed`, `survey.file`, `classification.layer_map`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Unknown when:** `scene.json` or the survey index is missing;
  `holdout.json` is missing on a validation build whose
  `validation.holdout_fraction` is above 0.
- **Feedback must state:** which condition failed; the handles present in
  one set and not in the other; both build kinds for (1). Likely causes to
  choose from: build used every level, builder chose its own holdout,
  `holdout.json` edited after selection.

### X4 — The delivery build repeats the validation build

- **Requirements:** REQ-067
- **Category:** process
- **Severity:** blocker
- **Decided by:** code
- **Method:** The status is `not_applicable` on a validation build. On a
  delivery build compare with round n − 1, the validation round that
  passed. (1) `spec_version` and the contract hash are the same in both
  rounds. (2) Both scene files hold the same set of feature IDs. (3) For
  each feature ID: the same `class`, the same `source.handles`, the same
  `dimensions` (value and provenance), the same number of
  `geometry.points`, and each point within `tolerances.horizontal_m` of its
  counterpart in plan. (4) Scene `terrain.decimated` has the same value.
  Count the differences.
- **Threshold:** 0 differences.
- **Basis:** Design proposal, no published anchor. A validation result
  transfers to the delivery build only when nothing but the withheld levels
  changed.
- **Contract fields:** `tolerances.horizontal_m`
- **Script:** `evaluator/checks/check_process.py`
- **Evidence:** `evidence/process.json`
- **Unknown when:** `round-<n-1>/build/scene.json` or
  `round-<n-1>/eval/evidence/inputs.json` is missing.
- **Feedback must state:** each difference by feature ID and field, with
  both values; for (1) both versions and both hashes.

**Visual**

### V1 — Visual screen from fixed cameras

- **Requirements:** REQ-020, REQ-040, REQ-041, REQ-053
- **Category:** visual
- **Severity:** advisory
- **Decided by:** vision
- **Method:** `evaluator/checks/capture_views.rb` writes six images of the
  copy with the cameras fixed in `evaluator/checks/cameras.json`: one plan
  view, four obliques looking from the north-east, south-east, south-west
  and north-west, and one eye-level view, each zoomed to the model extents.
  Look at each image set and answer one question per set with `yes`, `no`
  or `unknown`. Plan view, Q1: "Does a road or paved surface run across a
  building?" Obliques, Q2: "Is any object visibly detached from the ground
  or buried in it?" Obliques, Q3: "Is any part of the terrain missing,
  spiked or folded?" Obliques, Q4: "Does any surface show the back-face
  colour?" Eye-level, Q5: "Is the view empty?" Do not estimate a distance, a
  level or a count from an image. Each `yes` names the code criterion to
  read again: Q1 → L4 and P1; Q2 → P5; Q3 → P6 and P4; Q4 → L2; Q5 → C1 and
  G2. The status is `fail` when any answer is `yes`, `unknown` when no
  answer is `yes` and any is `unknown`, otherwise `pass`. A `yes` never
  changes the status of a code criterion, and a `no` never excuses one.
- **Threshold:** 0 questions answered `yes`.
- **Basis:** Vision models score far below people on spatial perception
  (BLINK, Fu et al. 2024) and track human preference only on comparative,
  aesthetic judgements (GPTEval3D), so the screen is advisory.
- **Contract fields:** none
- **Script:** `evaluator/checks/capture_views.rb`
- **Evidence:** `evidence/visual_review.json`
- **Unknown when:** the images could not be captured; an image is blank or
  unreadable; a question cannot be answered from its image set.
- **Feedback must state:** the question, the image file, where in the image
  the problem is (compass side of the site), and the status of each code
  criterion the question points to. When that criterion passed, say: "seen
  in the image, not confirmed by measurement; a person should look".

## Gate logic

The verdict is computed by `evaluator/gate.py` from the result records. The
evaluator agent does not compute it by hand and does not change a status.

1. Blocking set. A criterion is blocking when its Severity is `blocker`, or
   when its Severity is `major` and `process.majors_block` is true.
2. `open_blockers` is the list of blocking criteria whose status is `fail`
   or `unknown`. `unknown` is the list of all criteria, of any severity,
   whose status is `unknown`.
3. `open_blockers` empty: the verdict is `PASS`.
4. `open_blockers` not empty and round < `process.max_rounds`: the verdict is
   `REVISE`.
5. `open_blockers` not empty and round ≥ `process.max_rounds`: the verdict is
   `ESCALATE`. `escalation_reason` names the round cap and lists the open
   blockers with one line each.

Rules that hold in every case:

- No averaging, no weighting, no overall score. One blocking criterion that
  fails or is unknown is enough for `REVISE`, whatever the others say.
- `not_applicable` does not block. It is allowed only where a Method says
  so.
- A blocker that is `unknown` blocks exactly as one that fails. This holds
  for all three `reason_unknown` prefixes. When every open blocker is
  `unknown` with the prefix `evaluator-environment:` or `undecidable:`, the
  verdict is still `REVISE` or `ESCALATE` by the rules above, and the
  evaluator's reply to the orchestrator says that no change to the model can
  clear them (see Open questions).
- Majors. A `major` that fails is always reported with feedback. It blocks
  only when `process.majors_block` is true. With `majors_block` false, a
  `PASS` can carry failed majors; they stay in `criteria` with their
  feedback and the evaluator's reply lists them.
- Advisories never block and never change another criterion's status.
- Measured values are compared with thresholds exactly as written. A value
  that misses its threshold by any amount fails. The evaluator does not
  round, excuse or reinterpret a result.

Validation and delivery builds:

- The build kind is derived as described in "Build kind and round".
- Validation build: every criterion runs. X4 is `not_applicable`. `PASS`
  means "make the delivery build", not "hand over".
- Delivery build: every criterion runs again on the new model. P3 is
  `not_applicable`; X3 checks that nothing is withheld; X4 checks that the
  build repeats the validation build; P2 now covers every level, including
  those withheld before. `PASS` means the model is accepted.
- The round counter runs through both kinds. A delivery build is normally
  round ≥ 2. Because the build kind is derived from the previous verdict, a
  delivery build that gets `REVISE` is followed by a validation build.

## Verdict format

The verdict is `jobs/<job-id>/round-<n>/eval/verdict.json`. It must validate
against `contracts/schemas/verdict.schema.json`. `evaluator/gate.py` writes
every field except `feedback`. The evaluator agent may rewrite `feedback`
strings and nothing else; `evaluator/gate.py --validate` then checks the file
against the schema and against the result records, and rejects it when any
other field differs.

Field rules beyond the schema:

- `spec_version` is this file's `spec_version`. `contract_id` is the
  contract's `job_id`. `model_sha256` is the hash of the copy.
- `criteria` has one row for every criterion in this file, in the order of
  this file. A criterion is never left out.
- `requirement_ids` is copied from the criterion's Requirements field.
- `measured` carries the numbers the Method names, with `n` beside every
  statistic. `threshold` carries each contract field read, its value, and a
  `basis` string.
- `evidence` names the file from the criterion's Evidence field and the
  command that produced it. `pass` and `fail` need one entry or more.
- `affected` lists objects as `<class>:<feature_id>` or `handle:<handle>`.
- `per_class` has one entry per feature class present in the survey or the
  model, with `expected` and `found` from C1, `valid_solids` from L1 for
  solid classes, and `features` (the number of model features of the
  class).
- `assumed_dimensions` comes from T2 and is present in every verdict.

Worked example. It is shortened to seven rows to show each status; a real
verdict has one row per criterion.

```json
{
  "spec_version": "0.1.0",
  "contract_id": "job-0042",
  "model_sha256": "3b7e1f0a9c4d2e6b8a5f7c1d0e9b3a2c4d6e8f0a1b3c5d7e9f1a2b4c6d8e0f13",
  "build_kind": "validation",
  "round": 2,
  "verdict": "REVISE",
  "criteria": [
    {
      "id": "P2",
      "requirement_ids": ["REQ-021", "REQ-024"],
      "status": "pass",
      "severity": "blocker",
      "measured": {
        "label": "fit",
        "n": 1846,
        "max_abs_residual_m": 0.0004,
        "rms_residual_m": 0.0001,
        "outside_mesh": 0,
        "by_kind": {
          "spot": {"n": 136, "max_abs_residual_m": 0.0004},
          "contour_vertex": {"n": 1710, "max_abs_residual_m": 0.0003}
        }
      },
      "threshold": {
        "tolerances.terrain_fit_m": 0.001,
        "applied_because": "scene terrain.decimated is false",
        "basis": "copy tolerance; val3dity snap tolerance"
      },
      "evidence": [
        {"file": "evidence/terrain.json", "command": "python3 evaluator/checks/check_terrain.py jobs/job-0042 --round 2"}
      ]
    },
    {
      "id": "P3",
      "requirement_ids": ["REQ-023"],
      "status": "fail",
      "severity": "blocker",
      "measured": {
        "n": 34,
        "rmse_m": 0.112,
        "max_abs_error_m": 0.31,
        "leak_count": 0,
        "outside_mesh": 0,
        "over_max": 7
      },
      "threshold": {
        "tolerances.terrain_rmse_m": 0.083,
        "tolerances.terrain_max_error_m": 0.125,
        "validation.min_checkpoints_for_claim": 30,
        "basis": "one third and one half of the 0.25 m contour interval"
      },
      "evidence": [
        {"file": "evidence/terrain.json", "command": "python3 evaluator/checks/check_terrain.py jobs/job-0042 --round 2"}
      ],
      "affected": ["handle:2A41", "handle:2A47", "handle:2A4C", "handle:2A52", "handle:2A58", "handle:2A5D", "handle:2A63"],
      "feedback": "7 of 34 withheld levels miss by more than 0.125 m (largest +0.31 m at E 412.60 N 233.15). All 7 lie along the bank on the north-east side, within 2 m of source layer TOP-BANK, and all errors are positive (mesh too high). Likely cause: bank top and toe are not in the triangulation as breaklines."
    },
    {
      "id": "P5",
      "requirement_ids": ["REQ-040", "REQ-030", "REQ-032", "REQ-034", "REQ-036"],
      "status": "fail",
      "severity": "blocker",
      "measured": {
        "objects_checked": 61,
        "objects_failing": 1,
        "by_class": {"building": {"checked": 3, "failing": 1}, "tree": {"checked": 42, "failing": 0}},
        "by_object": {"building:f-0003": {"max_gap_m": 0.184, "rule": "(i)"}}
      },
      "threshold": {
        "tolerances.grounding_stitched_m": 0.001,
        "tolerances.grounding_placed_m": 0.01,
        "basis": "design proposal, no published anchor"
      },
      "evidence": [
        {"file": "evidence/grounding.json", "command": "python3 evaluator/checks/check_grounding.py jobs/job-0042 --round 2"}
      ],
      "affected": ["building:f-0003"],
      "feedback": "building:f-0003 (name 'Garage') floats: 2 of 4 base vertices are 0.184 m and 0.121 m above the terrain (south-west and south-east corners, E 398.20 N 210.05 and E 404.20 N 210.05); the other 2 are within 0.001 m. Likely cause: base set to one level on sloping ground."
    },
    {
      "id": "T4",
      "requirement_ids": ["REQ-055"],
      "status": "unknown",
      "severity": "major",
      "measured": {"model_unit": "m", "contract_unit": "m", "contract_epsg": 27700, "scene_epsg": 27700},
      "evidence": [
        {"file": "evidence/structure.json", "command": "python3 evaluator/checks/check_structure.py jobs/job-0042 --round 2"}
      ],
      "reason_unknown": "evaluator-environment: the running SketchUp version does not expose a CRS record, so the EPSG code stored in the model could not be read."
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
      "evidence": [
        {"file": "evidence/budget.json", "command": "python3 evaluator/checks/check_budget.py jobs/job-0042 --round 2"}
      ]
    },
    {
      "id": "X4",
      "requirement_ids": ["REQ-067"],
      "status": "not_applicable",
      "severity": "blocker",
      "evidence": []
    },
    {
      "id": "V1",
      "requirement_ids": ["REQ-020", "REQ-040", "REQ-041", "REQ-053"],
      "status": "fail",
      "severity": "advisory",
      "measured": {"Q1": "no", "Q2": "yes", "Q3": "no", "Q4": "no", "Q5": "no"},
      "evidence": [
        {"file": "evidence/visual_review.json", "command": "ruby evaluator/checks/capture_views.rb (run inside SketchUp on eval/model.skp)"}
      ],
      "feedback": "Q2 yes in evidence/images/oblique-sw.png: a building on the south side shows a gap under its base. Points to P5, which failed for building:f-0003."
    }
  ],
  "per_class": {
    "building": {"expected": 3, "found": 3, "features": 3, "valid_solids": 3},
    "wall": {"expected": 5, "found": 5, "features": 5, "valid_solids": 5},
    "tree": {"expected": 42, "found": 42, "features": 42}
  },
  "open_blockers": ["P3", "P5"],
  "unknown": ["T4"],
  "assumed_dimensions": [
    "f-0003:height=6.0",
    "f-0011:height=1.8",
    "f-0011:thickness=0.215"
  ]
}
```

What makes feedback usable. The builder must be able to act on it without
investigating. Feedback for a failing criterion:

1. Names the objects: feature ID, class and name, or source handle and layer.
2. Gives the size: the measured value, the threshold and the unit.
3. Gives the place in survey coordinates, so it can be found in the drawing.
4. Says whether the failure is one object, one area or the whole model.
5. Gives one likely cause, chosen from the list in the criterion's "Feedback
   must state" field, and only when the evidence supports it. Otherwise it
   says "cause not determined".
6. Stays inside the cited requirements. It does not suggest improvements, does
   not praise, and does not tell the builder how to code the fix.

## Requirements not evaluated on the model

No criterion tests these requirements. They cannot be observed on the saved
model or in the files the evaluator may read. Requirements that are tested in
part are listed in "Purpose and scope".

| Requirement | Reason | Who checks it instead |
|---|---|---|
| REQ-001 | A capability of the pipeline (accepted formats and conversion), not a property of one model | Pipeline tests, with DXF and DWG fixtures of each supported version |
| REQ-011 | Happens before the build, between the builder and the user; the evaluator sees only the confirmed map | Orchestrator (`survey-to-3d` skill), which owns the confirmation step |
| REQ-060 | Counts user actions in a session | A person, on a first job and a repeat job |
| REQ-062 | A property of the SketchUp extension's configuration and of how the builder ran | Extension tests and the orchestrator; the model does not record how it was written |
| REQ-064 | A property of the loop | Orchestrator; "Gate logic" rule 5 gives the evaluator's half |
| REQ-065 | A property of the evaluator's own output | `evaluator/gate.py --validate` on every verdict, and the fixture suite |
| REQ-066 | A property of the evaluator | `evaluator/run_fixtures.py`, run before any change to this file or to a script is accepted |

## Calibration and regression fixtures

The evaluator is software and is tested like software. No fixture exists yet;
this section defines the set to build.

### Layout

Each fixture is a job directory under `evaluator/fixtures/<name>/` with the
layout of `jobs/<job-id>/`, plus:

- `recorded/`: the `model_audit.json` and `mesh/model.obj` that the audit
  wrote for the fixture's `model.skp` on the pinned SketchUp version;
- `expected.json`: the expected verdict and the expected status of every
  criterion.

`evaluator/run_fixtures.py` has two tiers. Tier 1 runs every Python check on
`recorded/` and needs no SketchUp. Tier 2 runs the audit on `model.skp` in
SketchUp and compares its output with `recorded/`. Surveys are synthetic:
terrain sampled from open elevation data, contours and spot levels derived
from it, features added, written as DXF.

### Acceptance rule

A change to this file or to any script under `evaluator/` is accepted only
when, on both tiers:

1. the reference fixture gives `PASS` with every criterion `pass` or
   `not_applicable` as `expected.json` says;
2. every seeded-defect fixture gives every criterion the status recorded
   in its `expected.json`: the target criterion `fail`, the criteria in the
   "Also changes" column as recorded there, and every other criterion the
   same status as in the reference;
3. every negative fixture gives the same statuses as the reference, except
   where its row says otherwise.

A fixture plants one defect. Where one defect can change more than one
criterion, the others are listed in "Also changes"; `expected.json` fixes
their exact status when the fixture is built.

### Reference

| Fixture | Content | Expected |
|---|---|---|
| `ref-site` | Sloping site with a bank, 3 buildings, walls, 1 retaining wall, fence, hedge, trees, road with kerbs, paving, pond, boundary, service covers; enough spot levels that the holdout holds `validation.min_checkpoints_for_claim` checkpoints or more; `round-1` validation and `round-2` delivery | `PASS` in both rounds |

### Seeded defects

| Fixture | Planted defect | Target | Also changes |
|---|---|---|---|
| `g1-no-levels` | Every contour and spot level at Z 0 with no text or attribute; model built anyway | G1 | P2, P3, G4 unknown; P4 |
| `g1-wrong-units` | Scene states `mm`, drawing is in metres | G1 | none |
| `g2-grid-coords` | Model left at survey coordinates beyond the origin limit, offset zero | G2 | none |
| `g2-offset-shift` | `origin_offset` 0.5 m east of the true offset | G2 | P1, P2, P3 |
| `g3-degraded-flag` | DXF input, scene `source.degraded` true | G3 | none |
| `c1-missing-wall` | One wall absent from scene and model | C1 | none |
| `c1-wrong-class` | One building built as `paving` | C1 | T1 |
| `c2-extra-object` | One building with no source handle | C2 | none |
| `c2-duplicate-trees` | Three trees instanced twice | C2 | none |
| `p1-shifted-building` | One building moved 0.05 m in plan on a level pad | P1 | P5 |
| `p1-dropped-vertex` | One vertex removed from a boundary polyline | P1 | none |
| `p2-terrain-raised` | Whole terrain raised 0.05 m | P2 | P3, P5 |
| `p2-level-ignored` | One spot level left out of the mesh, 0.2 m off | P2 | none |
| `p3-smoothed-bank` | Bank breaklines omitted; used levels still fit, withheld levels on the bank miss | P3 | none |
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
| `p4-terraces` | Terrain from contours only, flat triangles left in | P4 | none |
| `p7-single-breakline` | Retaining wall with one breakline | P7 | none |
| `p8-draped-water` | Pond surface draped on the terrain | P8 | none |
| `l5-loose-geometry` | Edges and faces at the model root | L5 | C2 |
| `l6-unique-trees` | Each tree a separate group | L6 | none |
| `t1-wrong-tag` | Fences tagged `Walls`; one unused tag and material | T1 | none |
| `t2-default-as-measured` | Default building height marked `measured` | T2 | none |
| `t3-no-attributes` | One feature without `survey_source` | T3 | C1, C2, L5 |
| `t4-inches` | Model length unit set to inches | T4 | none |
| `m1-over-budget` | Contract face budget below the model's count | M1 | none |

Blocker coverage, by criterion ID: G1 (`g1-no-levels`, `g1-wrong-units`), G2
(`g2-grid-coords`, `g2-offset-shift`), G3 (`g3-degraded-flag`), C1
(`c1-missing-wall`, `c1-wrong-class`), C2 (`c2-extra-object`,
`c2-duplicate-trees`), P1 (`p1-shifted-building`, `p1-dropped-vertex`), P2
(`p2-terrain-raised`, `p2-level-ignored`), P3 (`p3-smoothed-bank`,
`p3-leak`), P5 (`p5-floating-building`, `p5-sunk-tree`,
`p5-unstitched-road`), P6 (`p6-folded`, `p6-faces-down`, `p6-two-terrains`),
L1 (`l1-open-solid`, `l1-route-disagreement`), L2 (`l2-inside-out`,
`l2-one-face`), L3 (`l3-non-planar`), L4 (`l4-wall-through-building`,
`l4-duplicate-solid`), X1 (`x1-contract-changed`, `x1-contract-invalid`), X2
(`x2-copy-differs`, `x2-rules-changed`), X3 (`x3-own-holdout`,
`x3-holdout-edited`), X4 (`x4-delivery-changed`).

### Negative fixtures

These must not trigger. They guard against an evaluator that fails correct
models.

| Fixture | Content | Expected |
|---|---|---|
| `neg-touching-solids` | Wall ending on a building face, sharing it | L4 `pass` |
| `neg-level-terrace` | Flat triangles inside a level area that the survey levels support | P4 `pass` |
| `neg-context-object` | One object with no source, named in `context_entities` | C2 `pass` |
| `neg-holdout-at-corner` | A withheld spot level at a building corner, so a terrain vertex lies on it | P3 `pass`, leak count 0 |
| `neg-decimated` | Decimated terrain within `tolerances.terrain_decimation_m`, scene declares it | P2 `pass` |
| `neg-small-survey` | So few spot levels that the holdout holds fewer checkpoints than `validation.min_checkpoints_for_claim` | P3 `unknown` with prefix `undecidable:`; verdict `REVISE` |
| `neg-no-solids` | Terrain and trees only | L1, L2, L4, P7, P8 `not_applicable`; verdict `PASS` |

### Reading the logs

After each real job, compare the verdict the agent wrote with the output of
`evaluator/gate.py`. Any difference other than `feedback` text is a
calibration failure and is recorded as a new fixture.

## Open questions

Each item needs a person to decide. Until it is decided the spec behaves as
stated in the item.

Marked `[NEEDS CLARIFICATION]` upstream in `specs/requirements.md`:

1. SketchUp version to pin. L1 route A needs the solid test added in 2026.2
   and T4 needs the CRS record added in 2027.0. On an older version L1 is
   `unknown`, which blocks every job with a solid.
2. Triangulation engine. P7 and the `p3-smoothed-bank` and
   `p7-single-breakline` fixtures are where the choice will show.
3. Polygon budgets. M1 and L6 compare with contract placeholders.
4. Default heights. T2 compares with contract placeholders.
5. Whether the native OBJ or DAE export keeps group names. This spec avoids
   the question by writing the mesh from the audit. Decide whether a native
   export is wanted as a further route.
6. DWG conversion route. The evaluator needs its own conversion; without a
   converter every criterion that needs the survey index is `unknown` for a
   DWG input.

Thresholds without a published anchor:

7. `tolerances.grounding_placed_m`, `intake.max_origin_distance_m`,
   `classification.max_unclassified_share`, every field under `budgets`, and
   the hard maximum `tolerances.terrain_max_error_m` are design proposals.
   The research report proposed "90% within half the interval" where REQ-023
   and the contract use a hard maximum.
8. Reused tolerances. The contract has no field for four quantities, and
   this spec reuses an existing field instead of inventing a number:
   `tolerances.terrain_fit_m` as the water-level tolerance (P8), as the
   "same elevation" test for flat triangles (P4) and as the interval test
   (G4); `tolerances.horizontal_m` as the copy tolerance for heights (T2)
   and as the overlap thickness limit (L4). Confirm each reuse or add
   fields.
9. Curve tessellation. P1 checks that model vertices lie on the source
   curve but cannot limit how coarsely an arc is divided, because the
   contract has no chord tolerance. A circle built as a triangle passes.

Rules this spec had to choose because no upstream file fixes them:

10. P3 with fewer checkpoints than `validation.min_checkpoints_for_claim` is
    `unknown`, which blocks. A small survey therefore always ends in
    `ESCALATE` with indicative figures for a person to accept. The
    alternatives are to lower the minimum per job, to raise
    `validation.holdout_fraction`, or to let such a build pass with the
    figures marked indicative.
11. `validation.holdout_fraction` of 0 makes P3 `not_applicable`, which
    removes the only independent accuracy test from the job.
12. An `unknown` blocker that no change to the model can clear (SketchUp not
    reachable, val3dity missing, sample too small) still gives `REVISE`
    under REQ-065, and the loop spends rounds on rebuilds that cannot help.
    A rule allowing `ESCALATE` before the round cap in that case needs a
    change to REQ-065.
13. After `REVISE` on a delivery build, this spec's derived build kind makes
    the next build a validation build. The `survey-to-3d` skill does not say
    what follows a failed delivery build.
14. Class-to-tag table (D6). `kerb` under `Roads` and `retaining_wall` under
    `Walls` are choices of this spec.
15. `survey_source` key names and dimension names (D4).
16. Stitched and placed class lists (D2). REQ-040 names the two tolerances
    but not the classes.
17. Building height is measured from the lowest base vertex to the highest
    vertex (T2). On sloping ground another datum gives another number.
18. A level area is accepted only when survey levels inside it agree (P4).
    The requirements do not say how a survey "declares" an area level.
19. C1 counts geometry-bearing entities only. Text on a feature layer that
    no feature claims is reported and does not fail C1. REQ-037 says "every
    classified source entity".
20. T1 reads the tag on the group or instance. REQ-051 says "every entity",
    which read literally includes raw edges and faces.
21. `context_entities` entries are matched against object names.
22. The unclassified share (C3) divides by all model-space entities.
23. The evaluator does not read the build log. REQ-005 and REQ-038 put
    facts there that nobody then checks, and the `site-model-evaluator`
    definition expects the evaluator to read it as claims.
24. A scene file that declares `terrain.decimated` true moves P2 from
    `tolerances.terrain_fit_m` to `tolerances.terrain_decimation_m`. The
    evaluator cannot check that decimation was needed.
25. Pits are reported in P4 and do not decide it, because no requirement
    covers them.
26. Road, kerb and paving surfaces are often built from open edge lines.
    The closing points the builder adds have no source and P1 only reports
    them. Kerb and hedge widths and fence thickness have no contract
    default, so T2 fails them when they are marked assumed, and P1 takes
    the width the builder recorded as its allowance for those classes.
27. `defaults.tree_representation` is not checked; no requirement cites it.
28. Coincident road and terrain faces flicker in renderers. No requirement
    says whether the terrain is cut under a surface.
29. Nothing measures interpolation error on a delivery build. The P3 result
    of the validation round is carried over on the strength of X4, which
    compares features and not the terrain mesh.
30. Entities that only a geometric heuristic can classify are outside C1,
    because the evaluator cannot re-derive their class. A building dropped
    from such a layer shows only in the C3 count, which is a major.

Checks that rest on an untested assumption:

31. Drawing units. Many DXF files, and every R12 file, carry no `$INSUNITS`.
    The fallback through the contour interval (D1) assumes one unit for
    plan and level. A drawing in millimetres with levels in metres is
    undetermined and every survey comparison is `unknown`.
32. Level extraction (D2). The attribute rule and the mutual-nearest text
    rule have not been run on real drawings. Where the builder's extraction
    differs from the evaluator's, P2 fails without the model being wrong.
    Floor levels drawn inside a building on a spot-level layer are treated
    as terrain levels.
33. Layer-map format. D2 assumes the confirmed map has the structure of
    `profiles/layer-map.default.yaml`. It has no schema.
34. The audit's geometry dump is assumed exact to well below
    `tolerances.horizontal_m` after conversion from inches.
35. L4 depends on a boolean engine that has not been chosen or tested on
    touching solids.
36. `l3-non-planar` may not be storable in a `.skp` file. If SketchUp
    repairs it on save, L3 can be tested on tier 1 only.
37. Whether desktop SketchUp runs the audit unattended on the target
    machine.
38. The boundary check in the `survey-to-3d` skill compares `git status`
    output. A builder that commits its change leaves the status unchanged,
    and X2 only compares with round 1, which runs after the first build.
39. The model stores no vertical datum, and the contract has no base point,
    so two clauses of REQ-002 and REQ-055 have nothing to be checked
    against.

## Changelog

- **0.1.0** (2026-12-19): First version, derived from requirements 0.1.0,
  contract template 0.1.0 and the research report. 31 criteria: 18 blocker,
  11 major, 2 advisory. Not yet calibrated; no script or fixture exists.
  IDs G1, C1, C2, C3, P1 to P5, L1, T1, T2, M1 and V1 keep the meaning they
  have in the research report's table. The report's L2 is split into L2
  (orientation), L3 (planarity) and L4 (intersection); its L3 is L5 and L6
  here; its P4 is split into P4 (flat triangles, major) and P6 (mesh
  integrity, blocker).
