# Requirements: 2D survey to 3D site model

Version: 0.6.0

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
- Each requirement names the stage it applies to: `[1]`, `[2]` or `[1, 2]`.
  A stage 2 requirement is not graded on a stage 1 job.
- `D-nn` and `Q-nn` are the owner's decisions and open questions in
  `docs/tasks.md`.

Sources for the reasoning behind these statements are in
`reports/SketchUp survey to 3D automation.md`.

## Changes in 0.6.0

Heights of walls, fences and hedges from the labels beside them (D-30 to
D-33; T-130, T-135).

- New: REQ-017 (the first stage reports, layer by layer, the texts that
  state a height).
- Revised: REQ-032 (a fence or hedge takes its height as a wall does) and
  REQ-039 (rewritten: which text is a height label, what its number is, how
  the top runs between labels and along a run of several lines). REQ-039's
  two open points are settled by D-31 and D-32.

## Changes in 0.5.0

From the first graded round (T-162, T-164).

- New: REQ-007 (entities far from the site are left out and listed).
- Revised: REQ-015 (when a label names a level is set by two contract
  fields).

## Changes in 0.4.0

Brought into line with decisions D-25 to D-28.

- New: REQ-015 and REQ-016 (the survey is reviewed before modelling),
  REQ-058 (a file SketchUp opens).

## Changes in 0.3.0

Brought into line with decisions D-01 to D-24 (T-160).

- Two stages (D-01). Stage 1 delivers a scene file and a 3D drawing for
  ZWCAD or AutoCAD. Stage 2 delivers the SketchUp model.
- Revised: REQ-002, REQ-011, REQ-020, REQ-022, REQ-031, REQ-033, REQ-034,
  REQ-036, REQ-037, REQ-040, REQ-060, REQ-062, REQ-063, REQ-067.
- Retired: REQ-030 (building solids), replaced by REQ-029.
- New: REQ-006, REQ-013, REQ-014, REQ-026 to REQ-029, REQ-039, REQ-042,
  REQ-056, REQ-057, REQ-070.

## Scope

In scope, stage 1: one topographic or landscape survey drawing in; one scene
file and one 3D drawing out, in the survey's units and coordinates. The
drawing holds the terrain, with steps, banks, building outlines, roads and
paving modelled into it; walls, retaining walls, fences and hedges as
objects standing on it; and every draped layer, trees and kerbs among them,
as linework laid on it.

In scope, stage 2: one SketchUp model made from the stage 1 result.

Out of scope: design proposals, interiors, building solids (D-15),
underground services in 3D, rendering, and raster (scanned) drawings as
automated input.

## Intake

- **REQ-001** `[1]` The pipeline shall accept DXF (R12 to R2018) as its
  primary input and shall convert DWG to DXF before parsing.
- **REQ-002** `[1]` When a survey is ingested, the pipeline shall record in
  the scene file the drawing units (from `contract:survey.drawing_units` when
  set, otherwise from the file header), the unit of written values
  (`contract:survey.written_units`), the vertical datum if stated, and the
  elevation encoding (3D geometry, elevation property, block attribute, or
  text beside a point).
- **REQ-003** `[1]` If no recoverable elevation exists for terrain, then the
  pipeline shall stop before modelling and report what the surveyor needs to
  re-export.
- **REQ-004** `[1]` When survey coordinates lie further than
  `contract:intake.max_origin_distance_m` from the drawing origin, the
  pipeline shall translate geometry to a local origin and store the offset,
  so that model coordinates plus the offset reproduce survey coordinates. The
  local origin shall be taken from the levels of the site, so that an entity
  left elsewhere in the drawing does not keep the site far from it.
- **REQ-005** `[1]` Where the input is a vector PDF, the pipeline shall run
  in a degraded mode that extracts geometry only and shall flag the job as
  degraded in the build log.
- **REQ-006** `[1]` Levels and dimensions written as text or attributes shall
  be read in `contract:survey.written_units`, and geometry in the drawing
  units. If the drawing is not in metres and the unit of written values is
  not set, then the pipeline shall stop and ask (D-02).
- **REQ-007** `[1]` An entity with a point further than
  `contract:intake.max_origin_distance_m` from the local origin lies off the
  site. It shall be left out of the terrain, the drawing and the file
  SketchUp opens, whatever its layer, and the scene file shall list it by
  handle with that reason. It shall not count towards the unclassified
  share.

## Classification

- **REQ-010** `[1]` The pipeline shall assign every source entity to exactly
  one feature class or to `unclassified`, and shall record the rule that
  matched and a confidence value for each assignment.
- **REQ-011** `[1]` The pipeline shall propose a layer mapping for every
  survey and shall not build until the user has confirmed it for that
  survey. A saved profile may pre-fill the proposal and shall never confirm
  it (D-05).
- **REQ-012** `[1]` The pipeline shall report unclassified entities by count
  and by layer, and if the share exceeds
  `contract:classification.max_unclassified_share` then it shall stop and ask
  before building.
- **REQ-013** `[1]` A layer of levels shall take part in the terrain only in
  the role the user confirmed for it: ground level, top of a feature, or not
  used. No layer shall be taken to hold ground levels because of its name
  (D-06).
- **REQ-014** `[1]` Each feature layer shall be given one treatment: built as
  a 3D object, draped (its points and lines laid on the terrain as drawn), or
  ignored. Draped and ignored entities shall be accounted for and shall not
  count towards the unclassified share (D-07).
- **REQ-015** `[1]` Before the terrain is built, the pipeline shall review
  the levels the user confirmed as ground (D-26). A level that the drawing
  itself names as something other than ground, and that stands off the
  ground around it, shall be left out of the terrain without asking. A label
  names a level when it lies within `contract:survey.level_label_reach_m` of
  the level in plan and the number it states differs from the level by no
  more than `contract:survey.level_label_match_m`. The
  build log shall name each level left out and give the reason, and no level
  left out shall be a vertex of the terrain.
- **REQ-016** `[1]` A level the review cannot explain shall be kept, and
  the build log shall raise it as a question that states the default taken
  (D-27). A question shall not stop the build, and a level shall never be
  left out for standing off its neighbours alone.
- **REQ-017** `[1]` Before the build, and before the user confirms the layer
  map, the pipeline shall read the text on every layer of the survey,
  whatever class the layer has, and report for each layer how many texts
  state a height beside a wall, fence or hedge (REQ-039): how many give a
  height above the ground, how many the level of the top, how many cannot
  be settled, how many lie beside no such line, and the forms of wording
  found. When the map is confirmed the report shall be made again with the
  classes as confirmed, written to the job folder and shown to the user. A
  layer the map sets to be ignored shall be reported like any other, with
  the statement that its labels will not be used.

## Terrain

- **REQ-020** `[1, 2]` The model shall contain one terrain mesh, triangulated
  from the ground levels, the lines fixed at surveyed levels (REQ-028) and,
  where `contract:survey.contours_use` is `build`, the contours. It shall be
  single-valued in Z and its face normals shall point up.
- **REQ-021** `[1, 2]` The terrain mesh shall pass through every level used
  in the build within `contract:tolerances.terrain_fit_m`.
- **REQ-022** `[1, 2]` The terrain mesh shall contain no flat triangles
  outside areas the survey declares level. A triangle is flat by its slope,
  not by the difference between its vertex levels, so that a very small
  triangle on sloping ground is not counted.
- **REQ-023** `[1, 2]` When a validation build withholds spot levels, the
  terrain shall reproduce the withheld levels within
  `contract:tolerances.terrain_rmse_m` (RMSE) and
  `contract:tolerances.terrain_max_error_m` (maximum). Where fewer than
  `contract:validation.min_checkpoints_for_claim` levels are withheld, the
  same comparison shall still decide the result, and the result shall be
  reported as indicative with its sample size and without any claim of
  compliance with an accuracy standard.
- **REQ-024** `[1, 2]` Where the terrain is decimated to meet a budget, the
  decimated mesh shall stay within `contract:tolerances.terrain_decimation_m`
  of the undecimated mesh at every source level.
- **REQ-025** `[1]` The pipeline shall re-join contours broken at labels,
  read a contour's level from its label where the line carries none, check
  that contour elevations follow the declared interval, and report outliers
  and unlabelled pieces instead of silently using or guessing them.
- **REQ-026** `[1]` Where `contract:survey.contours_use` is `check`, the
  contours shall not shape the terrain, and the finished terrain shall be
  compared with them: the share of comparison points at which the terrain is
  within half of `contract:survey.contour_interval_m` of the contour level
  shall be at least `contract:tolerances.contour_check_min_share`, and the
  largest difference shall be reported with its position (D-04).
- **REQ-027** `[1, 2]` The terrain shall not reach beyond the surveyed
  ground. A triangle that spans more than
  `contract:terrain.max_level_gap_m` between levels shall be left out where
  the gap opens onto the outer edge of the survey. Where surveyed ground
  shuts the gap in on every side, the ground shall be interpolated across it
  between the levels around it (D-23).
- **REQ-028** `[1, 2]` A road or paving edge, building outline, step line or
  bank line shall be a fixed line in the terrain at the levels the survey
  marks on it, between its first and last marked level. Beyond them, and
  where it carries no level, it shall be laid on the terrain built from
  everything else (D-08, D-12, D-14, D-16, D-18).
- **REQ-029** `[1, 2]` A building shall be its outline in the terrain
  (REQ-028). The terrain inside the outline shall be cut away, and the ground
  inside shall be recorded as one flat level, the lowest level on the
  outline. No building solid shall be built (D-15, D-17).

## Features

- **REQ-030** Retired in 0.3.0. Building solids are not built (D-15); see
  REQ-029.
- **REQ-031** `[1, 2]` Each wall and retaining wall shall be built along the
  surveyed line, with thickness and height from the survey or else from
  contract defaults, and with its foot on the terrain. A retaining wall
  shall also appear in the terrain as a breakline along each face, at the
  level of the ground on that side.
- **REQ-032** `[1, 2]` Each fence and hedge shall be built along the surveyed
  line and shall follow the terrain, with its height from the labels beside
  it as REQ-039 states for a wall, or else from contract defaults.
- **REQ-033** `[1]` Trees shall not be built as objects in stage 1: trunk
  positions and canopy outlines shall be laid on the terrain (D-20). `[2]`
  Each tree shall be an instance of a shared component definition placed at
  the surveyed position and scaled from height, crown spread and stem
  diameter where given, or from contract defaults where not; root protection
  areas shall not be modelled in 3D.
- **REQ-034** `[1, 2]` Road and paving edges shall be edges of the terrain
  (REQ-028). Walls and kerbs shall be laid on the finished terrain and shall
  add no vertex to it (D-23).
- **REQ-035** `[1, 2]` Water bodies shall be horizontal surfaces at the
  surveyed water level.
- **REQ-036** `[1, 2]` Boundaries, service covers and everything on a draped
  layer shall be kept as linework or markers on the terrain and shall not be
  extruded.
- **REQ-037** `[1, 2]` Every classified source entity in a built or draped
  class shall have a model entity, and no model entity shall exist without a
  source entity unless the contract declares it as context.
- **REQ-038** `[1, 2]` Any dimension taken from a contract default shall be
  flagged as assumed on the entity and listed in the build log; it shall
  never be reported as measured. In the 3D drawing, a feature with an assumed
  height shall be on a layer that says so.
- **REQ-039** `[1, 2]` A wall, fence or hedge shall take its height from
  the texts that state it (D-21, D-25, D-30 to D-33).
  (a) A text is a height label when it states a height and lies within
  `contract:survey.height_label_reach_m` of the line in plan, whatever layer
  it is on, unless the layer is ignored. A text states a height when it
  holds a number followed by `mh`, `h` or `high` or preceded by `H`, `HT`,
  `HGT` or `HEIGHT`, which is a height above the ground at that spot; or a
  number followed by `m`. A number followed by `m` is the level of the top
  when it stands above the ground at the line by more than zero and no more
  than `contract:survey.height_label_max_m`, and a height above the ground
  when it is itself more than zero and no more than that. A text of the
  form `name = number` whose name is not a word for height states no
  height, and neither does a bare number. A label goes to the nearest such
  line; a label that says hedge goes to a hedge and no other label does.
  (b) Each label marks its height at the point of the line nearest to it,
  and the line shall have a point within
  `contract:tolerances.horizontal_m` of it. Between two labels the top shall
  run evenly along the line from one to the other: as a straight run of
  level between two levels of the top, and otherwise as a height above the
  ground that changes evenly. Before the first label and after the last the
  height above the ground shall stay as that label gives it.
  (c) Lines of one class whose ends meet within
  `contract:tolerances.horizontal_m`, where no third line of that class
  ends, are one run, and the labels of the run set the top of every
  line in it.
  (d) A line in a run with no usable label shall take the contract default,
  flagged as assumed (REQ-038). A text that states a height and is not used
  shall be listed with the reason, and shall not be counted as built.
  (e) A level on a layer the user gave the role of top levels is not yet
  used as a height label (T-130).

## Integration

- **REQ-040** `[1, 2]` No object shall float above or sink into the terrain
  by more than `contract:tolerances.grounding_stitched_m` for the lines that
  are terrain edges (building outline, road, paving, step, bank, retaining
  wall face) or `contract:tolerances.grounding_placed_m` for what is laid on
  the terrain (wall, kerb, fence, hedge, tree, service, draped linework).
- **REQ-041** `[2]` No two solids shall intersect or duplicate each other.
- **REQ-042** `[1, 2]` Ground interpolated across a gap in the survey
  (REQ-027) shall never be presented as surveyed: its triangles shall be
  listed in the scene file, counted with their area in the build log, and in
  the 3D drawing shall be on a layer of their own (D-23).

## Model structure

- **REQ-050** `[2]` Every feature shall be one named group or component
  instance, and the model root shall hold no loose edges or faces.
- **REQ-051** `[2]` Every feature group or component instance shall carry the
  tag that `contract:class_tags` gives for its feature class, and the model
  shall hold no tags outside `contract:tags` and no purgeable tags, materials
  or definitions.
- **REQ-052** `[2]` Every feature shall carry an attribute dictionary named
  `survey_source` recording source DXF handles, source layer, feature class,
  classification rule, and the provenance of each height (measured or
  assumed).
- **REQ-053** `[2]` All faces shall be planar and all solids shall be closed
  and 2-manifold with front faces outward.
- **REQ-054** `[1, 2]` The model shall stay within the budgets in
  `contract:budgets`. In stage 1 the face budget applies to the faces of the
  3D drawing.
- **REQ-055** `[2]` The model shall use the units in `contract:units` and
  shall record `contract:survey.base_point` and `contract:survey.crs_epsg`
  where the contract supplies them.
- **REQ-056** `[1]` The 3D drawing shall be in the survey's drawing units and
  coordinates, so that it lies over the survey it came from. Each feature
  class shall be on a layer of its own whose name begins `3D-`, and the
  drawing shall hold the same terrain and the same features as the scene
  file, no more and no fewer.
- **REQ-057** `[1, 2]` The terrain shall be light (D-23). Every terrain
  vertex shall be a level used in the build, a point of a line fixed in the
  terrain, a point of a contour where contours are used, or a point the
  build log accounts for as added to make such lines into edges or to repair
  a flat triangle.
- **REQ-058** `[1]` Each round shall also give a file that SketchUp opens
  (D-28), holding the same terrain faces and the same features as the 3D
  drawing, group for layer. It shall be in metres and in the scene's local
  coordinates, so that the model sits at SketchUp's origin, and the offset
  back to survey coordinates shall be reported. Ground interpolated across a
  gap in the survey shall stay told apart from surveyed ground in it
  (REQ-042). Nothing in the round shall depend on SketchUp being run.

## Process

- **REQ-060** `[1]` A job shall need at most three user actions: confirm the
  job parameters in the contract, confirm the layer mapping, and run. The
  mapping is confirmed on every job (REQ-011, D-03, D-05).
- **REQ-061** `[1, 2]` A job contract shall exist and validate against its
  schema before any build starts, and its tolerances shall not change during
  a job.
- **REQ-062** `[1, 2]` The builder shall produce geometry through the
  deterministic pipeline only, and in stage 2 through the typed SketchUp
  tools as well; arbitrary Ruby evaluation shall stay disabled.
- **REQ-063** `[1, 2]` The evaluator shall read only the survey input and
  tree schedule, the contract, the confirmed layer map, `holdout.json`, the
  scene file, the build log, the delivered model (in stage 1 the 3D drawing,
  in stage 2 the saved SketchUp model), and its own earlier verdicts and
  evidence for the job. It shall treat the scene file and the build log as
  claims and shall not pass a criterion on either alone when the delivered
  model can be measured. It shall work on a hashed copy of the model, and the
  builder shall not modify `evaluator/`, `specs/` or `contracts/`.
- **REQ-064** `[1, 2]` The build and evaluate loop shall stop after
  `contract:process.max_rounds` rounds and escalate to a person if blockers
  remain.
- **REQ-065** `[1, 2]` Each evaluation shall end in one verdict file that
  validates against `contracts/schemas/verdict.schema.json`. Before the
  round cap, any blocker that fails or is unknown shall produce `REVISE`; at
  the round cap it shall produce `ESCALATE`. Scores shall not be averaged.
- **REQ-066** `[1, 2]` The evaluator shall pass a clean reference fixture and
  detect every seeded-defect fixture before any change to its spec or
  scripts is accepted.
- **REQ-067** `[1, 2]` After a validation build passes, the delivery build
  shall use every level with unchanged parameters, and all criteria except
  the withheld level test shall be re-run on it. `[NEEDS CLARIFICATION]`
  Whether a stage 1 job may be delivered without a validation build while
  the holdout selector does not exist (T-150, Q-06).
- **REQ-068** `[1, 2]` If every open blocker is unknown for a cause that no
  rebuild can clear (the evaluator's own environment, or an input that
  cannot be decided), then the verdict shall be `ESCALATE` whatever the round
  number, and the round shall not count against `contract:process.max_rounds`.
- **REQ-069** `[1, 2]` The scene file shall validate against
  `contracts/schemas/scene.schema.json` before the 3D drawing is written or
  the SketchUp build starts.
- **REQ-070** `[1, 2]` A round shall be reported to the user as accepted
  only with a verdict file for that round, and a change to the pipeline
  shall be reported as done only after a round built with it has been
  evaluated (D-24).

## Open questions

- `[NEEDS CLARIFICATION]` Target SketchUp version to pin (the Ruby runtime
  changed in 2027.0, so compiled extensions are version-specific).
- `[NEEDS CLARIFICATION]` Polygon budgets per target renderer. No vendor
  figure exists; the contract template ships placeholders.
- `[NEEDS CLARIFICATION]` Default heights for walls, fences and trees by
  region and project type.
- `[NEEDS CLARIFICATION]` Whether OBJ or DAE export from SketchUp keeps group
  names well enough for per-feature checks outside SketchUp.
- `[NEEDS CLARIFICATION]` Schemas are still missing for the confirmed layer
  map, `build-log.json`, `holdout.json` and the `survey_source` dictionary.
- `[NEEDS CLARIFICATION]` Where the user's answer is recorded when the
  unclassified ceiling in REQ-012 is exceeded.
- `[NEEDS CLARIFICATION]` DWG conversion route for anything distributed
  commercially (the free converter's licence restricts bundling).
- `[NEEDS CLARIFICATION]` The values of
  `contract:tolerances.contour_check_min_share` and
  `contract:terrain.max_level_gap_m`. The template ships placeholders (Q-06).
- `[NEEDS CLARIFICATION]` Levels on a ground-level layer that are not ground
  (Q-13, T-125). Until that is settled they are built into the terrain.

Settled since 0.2.0: the triangulation engine. The pipeline builds a
conforming triangulation on a permissively licensed library.
