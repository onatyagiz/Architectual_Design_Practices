# Requirements: 2D survey to 3D SketchUp site model

Version: 0.2.0

This file is the single source of requirements. The builder works to it, and
`specs/evaluator-spec.md` is derived from it by the `evaluator-spec-writer`
agent. Every evaluator criterion cites the requirement IDs it tests.

Conventions:

- Statements use EARS phrasing ("The pipeline shall…", "When…, the model
  shall…", "If…, then…").
- Numbers written as `contract:<field>` are read from the job contract
  (`contracts/job-contract.template.yaml`). They are never invented at build
  or grading time.
- `[NEEDS CLARIFICATION]` marks a decision that is still open. Do not guess
  it; list it and carry on with the rest.
- IDs are stable. Retire an ID rather than reuse it.

Sources for the reasoning behind these statements are in
`reports/SketchUp survey to 3D automation.md`.

## Scope

In scope: one topographic or landscape survey drawing in, one SketchUp model
out, covering terrain, buildings, walls, fences, hedges, trees, roads, kerbs,
paving and water.

Out of scope: design proposals, interiors, underground services in 3D,
rendering, and raster (scanned) drawings as automated input.

## Intake

- **REQ-001** The pipeline shall accept DXF (R12 to R2018) as its primary
  input and shall convert DWG to DXF before parsing.
- **REQ-002** When a survey is ingested, the pipeline shall record in the
  scene file the drawing units (from `contract:survey.drawing_units` when set,
  otherwise from the file header), the vertical datum if stated, and the
  elevation encoding (3D geometry, elevation property, block attribute, or
  text beside a point).
- **REQ-003** If no recoverable elevation exists for terrain, then the
  pipeline shall stop before modelling and report what the surveyor needs to
  re-export.
- **REQ-004** When survey coordinates lie further than
  `contract:intake.max_origin_distance_m` from the drawing origin, the
  pipeline shall translate geometry to a local origin and store the offset, so
  that model coordinates plus the offset reproduce survey coordinates.
- **REQ-005** Where the input is a vector PDF, the pipeline shall run in a
  degraded mode that extracts geometry only and shall flag the job as degraded
  in the build log.

## Classification

- **REQ-010** The pipeline shall assign every source entity to exactly one
  feature class or to `unclassified`, and shall record the rule that matched
  and a confidence value for each assignment.
- **REQ-011** Where a saved layer-map profile exists for the surveyor, the
  pipeline shall apply it without asking; otherwise it shall propose a mapping,
  obtain one confirmation from the user, and save it as a profile.
- **REQ-012** The pipeline shall report unclassified entities by count and by
  layer, and if the share exceeds `contract:classification.max_unclassified_share`
  then it shall stop and ask before building.

## Terrain

- **REQ-020** The model shall contain one terrain mesh, triangulated from
  contours, spot levels and breaklines, that is single-valued in Z and whose
  face normals point up.
- **REQ-021** The terrain mesh shall pass through every level used in the
  build within `contract:tolerances.terrain_fit_m`.
- **REQ-022** The terrain mesh shall contain no flat triangles (three vertices
  at one elevation) outside areas the survey declares level.
- **REQ-023** When a validation build withholds spot levels, the terrain shall
  reproduce the withheld levels within `contract:tolerances.terrain_rmse_m`
  (RMSE) and `contract:tolerances.terrain_max_error_m` (maximum). Where fewer
  than `contract:validation.min_checkpoints_for_claim` levels are withheld,
  the same comparison shall still decide the result, and the result shall be
  reported as indicative with its sample size and without any claim of
  compliance with an accuracy standard.
- **REQ-024** Where the terrain is decimated to meet a budget, the decimated
  mesh shall stay within `contract:tolerances.terrain_decimation_m` of the
  undecimated mesh at every source level.
- **REQ-025** The pipeline shall re-join contours broken at labels, check that
  contour elevations follow the declared interval, and report outliers
  instead of silently using them.

## Features

- **REQ-030** Each building outline shall become a closed solid whose plan
  vertices match the source, whose height comes from an annotation or else
  from `contract:defaults.building_height_m`, and whose base sits on the
  terrain.
- **REQ-031** Each wall and retaining wall shall become a closed solid along
  the surveyed line, with thickness and height from annotations or else from
  contract defaults; a retaining wall shall also appear in the terrain as top
  and bottom breaklines.
- **REQ-032** Each fence and hedge shall become a grouped object along the
  surveyed line that follows the terrain.
- **REQ-033** Each tree shall be an instance of a shared component definition
  placed at the surveyed position and scaled from height, crown spread and
  stem diameter where given, or from contract defaults where not; root
  protection areas shall not be modelled in 3D.
- **REQ-034** Roads, kerbs and paving shall be surfaces that follow the
  terrain and share edges with it.
- **REQ-035** Water bodies shall be horizontal surfaces at the surveyed water
  level.
- **REQ-036** Boundaries and service covers shall be kept as tagged linework
  or markers on the terrain and shall not be extruded.
- **REQ-037** Every classified source entity in a 3D class shall have a model
  entity, and no model entity shall exist without a source entity unless the
  contract declares it as context.
- **REQ-038** Any dimension taken from a contract default shall be flagged as
  assumed on the entity and listed in the build log; it shall never be
  reported as measured.

## Integration

- **REQ-040** No object shall float above or sink into the terrain by more
  than `contract:tolerances.grounding_stitched_m` for stitched classes
  (building, wall, retaining wall, road, kerb, paving, which share terrain
  vertices) or `contract:tolerances.grounding_placed_m` for placed classes
  (tree, fence, hedge, service).
- **REQ-041** No two solids shall intersect or duplicate each other.

## Model structure

- **REQ-050** Every feature shall be one named group or component instance,
  and the model root shall hold no loose edges or faces.
- **REQ-051** Every feature group or component instance shall carry the tag
  that `contract:class_tags` gives for its feature class, and the model shall
  hold no tags outside `contract:tags` and no purgeable tags, materials or
  definitions.
- **REQ-052** Every feature shall carry an attribute dictionary named
  `survey_source` recording source DXF handles, source layer, feature class,
  classification rule, and the provenance of each height (measured or
  assumed).
- **REQ-053** All faces shall be planar and all solids shall be closed and
  2-manifold with front faces outward.
- **REQ-054** The model shall stay within the face, edge, instance and
  material budgets in `contract:budgets`.
- **REQ-055** The model shall use the units in `contract:units` and shall
  record `contract:survey.base_point` and `contract:survey.crs_epsg` where the
  contract supplies them.

## Process

- **REQ-060** A first job from a new surveyor shall need at most three user
  actions (choose file, confirm mapping, run); a repeat job with a saved
  profile shall need one.
- **REQ-061** A job contract shall exist and validate against its schema
  before any build starts, and its tolerances shall not change during a job.
- **REQ-062** The builder shall produce geometry through the deterministic
  pipeline and the typed SketchUp tools only; arbitrary Ruby evaluation shall
  stay disabled.
- **REQ-063** The evaluator shall read only the survey input and tree
  schedule, the contract, the confirmed layer map, `holdout.json`, the scene
  file, the build log, the saved model, and its own earlier verdicts and
  evidence for the job. It shall treat the scene file and the build log as
  claims and shall not pass a criterion on either alone when the model can be
  measured. It shall work on a hashed copy of the model, and the builder shall
  not modify `evaluator/`, `specs/` or `contracts/`.
- **REQ-064** The build and evaluate loop shall stop after
  `contract:process.max_rounds` rounds and escalate to a person if blockers
  remain.
- **REQ-065** Each evaluation shall end in one verdict file that validates
  against `contracts/schemas/verdict.schema.json`. Before the round cap, any
  blocker that fails or is unknown shall produce `REVISE`; at the round cap it
  shall produce `ESCALATE`. Scores shall not be averaged.
- **REQ-066** The evaluator shall pass a clean reference fixture and detect
  every seeded-defect fixture before any change to its spec or scripts is
  accepted.
- **REQ-067** After a validation build passes, the delivery build shall use
  every level with unchanged parameters, and all criteria except the withheld
  level test shall be re-run on it.
- **REQ-068** If every open blocker is unknown for a cause that no rebuild can
  clear (the evaluator's own environment, or an input that cannot be decided),
  then the verdict shall be `ESCALATE` whatever the round number, and the
  round shall not count against `contract:process.max_rounds`.
- **REQ-069** The scene file shall validate against
  `contracts/schemas/scene.schema.json` before the SketchUp build starts.

## Open questions

- `[NEEDS CLARIFICATION]` Target SketchUp version to pin (the Ruby runtime
  changed in 2027.0, so compiled extensions are version-specific).
- `[NEEDS CLARIFICATION]` Triangulation engine: a licensed constrained
  Delaunay library, or densified breaklines with a permissive unconstrained
  one. Decide from the retaining-wall fixtures.
- `[NEEDS CLARIFICATION]` Polygon budgets per target renderer. No vendor
  figure exists; the contract template ships placeholders.
- `[NEEDS CLARIFICATION]` Default heights for buildings, walls, fences and
  trees by region and project type.
- `[NEEDS CLARIFICATION]` Whether OBJ or DAE export from SketchUp keeps group
  names well enough for per-feature checks outside SketchUp.
- `[NEEDS CLARIFICATION]` Schemas are still missing for the confirmed layer
  map, `build-log.json`, `holdout.json` and the `survey_source` dictionary.
- `[NEEDS CLARIFICATION]` Where the user's answer is recorded when the
  unclassified ceiling in REQ-012 is exceeded.
- `[NEEDS CLARIFICATION]` DWG conversion route for anything distributed
  commercially (the free converter's licence restricts bundling).
