# Design process record

A running account of how this framework was designed: what was asked, what
was decided, what was built, what went wrong and how it was found. It is kept
beside the work so that a case study can be written from it later without
reconstructing events from memory.

This file is the record, not the case study. It is written in order and is
only added to.

## How this record is kept

- **One entry per piece of work,** in the order it happened, with the date
  and, where a commit fixes it, the time of the commit (UTC).
- **Each entry says** what prompted the work, what was done, what was found,
  and where the evidence is: a commit, a pull request, a file, a build log.
- **Facts come from the repository** (commits, files, build logs) or from the
  working session in which the entry was written. Where an entry rests on a
  conversation that is not in the repository, it says so.
- **Interpretation is labelled.** Anything that is a reading of events rather
  than an event goes under "Themes" and is marked as the writer's.
- **Client and site names stay out,** as do drawings and screenshots of
  them, until the owner decides otherwise (Q-09 in `docs/tasks.md`). Surveys
  are named by their role: the Test Area survey, the full site survey, the
  test-area crop.
- **Figures are copied from a build log or a check,** never rounded from
  memory. A figure that was not measured is not given.
- **"Owner to add"** marks something only the project owner can supply.

## Where things stand

As of the last entry below (28 December 2026):

- **In the repository:** a research report; a requirements list (0.5.0); a
  job contract with schemas; three agent definitions; an evaluator
  specification (0.5.0: 45 criteria, 35 of them run on a stage 1 job); the
  evaluator's check scripts for stage 1; and a Python pipeline that turns a
  survey drawing into a scene file, a 3D drawing for ZWCAD or AutoCAD and a
  file SketchUp opens.
- **Run so far:** the pipeline on three real drawings, and six rounds on
  the test-area crop. Rounds 5 and 6 were graded by the check scripts. Both
  verdicts are `ESCALATE`. Round 6 has three blockers failing and no
  criterion unmeasured (entry 23).
- **Not done:** the file for SketchUp has not been opened in SketchUp.
  Stage 2, a SketchUp model built by the framework, has not been started.
  The check scripts do not cover stage 2 or validation builds, and the
  evaluator is not calibrated: the clean synthetic survey does not pass it
  (T-166).
- **How the rounds were run:** by the main session, which ran the pipeline
  and the check scripts itself. The builder and evaluator agents have not
  yet run the loop between themselves on a real survey.

## Timeline

### 19 December 2026

All of the history so far falls on this one day.

#### 1. Repository created (08:15)

Commit `b903a10`, by the owner.

#### 2. Research (08:35 to 08:43)

- **What was done:** four sets of cited research notes were written and
  committed (`8e5773d`): academic 2D-to-3D reconstruction, SketchUp industry
  workflows and tooling, survey data standards and parsing, and builder and
  evaluator agent design. A fifth set, on file reading and MCP servers,
  followed at 09:49 (`e24f198`). Together they run to 1,862 lines in
  `research_notes/`.
- **What came of it:** `reports/SketchUp survey to 3D automation.md`
  (commit `25a244b`), titled "Deterministic pipelines turn surveys into
  SketchUp sites".
- **Its main finding,** in the report's own conclusion: converting a survey
  to a site model "is not primarily a 3D modelling task that an AI agent
  performs inside SketchUp; it is a data-conditioning task whose geometry is
  already solved by published, deterministic methods". The agent's value is
  at the two ends: reading an unstandardised drawing, and proving the result
  is faithful to it.
- **Findings that shaped the design:**
  - How contour data are conditioned matters more than which interpolator is
    used; flat triangles are the known failure.
  - SketchUp has no headless mode and no scripting interface to its contour
    tool, which forces geometry to be computed outside it.
  - Surveys arrive with no fixed schema: layer names come from each
    surveyor, and levels arrive in four encodings.
  - Invalid 3D models usually look correct, so acceptance has to be measured
    with code and images can only be a secondary screen.
- **What it left open,** to be settled by fixtures rather than reading:
  whether an unconstrained triangulation is adequate at retaining walls, what
  terrain error a withheld-point test shows at site scale, and how reliably
  desktop SketchUp runs unattended.
- **Not in the repository:** the conversation in which the research was
  commissioned and reviewed. The commits carry a link to that session.
  *Owner to add: the question put to the research, what was asked for and
  rejected along the way, and how long it took.*

#### 3. The two-agent template (08:43)

- **What was done** (`25a244b`): requirements (`specs/requirements.md`, 41
  requirements today), a job contract template with schemas for the
  contract, the scene file and the verdict, a starter layer-map profile,
  definitions for three agents (builder, evaluator, evaluator spec writer),
  and a linter for the evaluator specification.
- **Design decisions carried from the research** (`docs/architecture.md`):
  geometry is computed outside SketchUp; the builder runs a fixed pipeline
  and does not write coordinates or free-form Ruby; the evaluator measures
  with code; "done" is fixed in a job contract before any build.

#### 4. The evaluator specification, written by an agent (09:10 to 09:22)

- **What was done:** the evaluator spec writer agent wrote
  `specs/evaluator-spec.md` version 0.1.0 (`fb7be3c`): 31 criteria, of which
  18 blockers, 11 major and 2 advisory.
- **What that first run found:** gaps in the interfaces it had to write
  against. They were closed in the next commit (`753ca93`): the contract
  gained drawing units, a base point, a class-to-tag mapping, missing
  defaults and dedicated tolerances; the scene schema gained terrain input
  handles, a parameter digest and fixed dimension names; the verdict schema
  gained an "unknown" cause.
- **Second run** (`ac68940`): spec 0.2.0, 31 criteria (18 blocker, 12 major,
  1 advisory), "no borrowed tolerances". `docs/open-items.md` was started
  with eight decisions for the owner.

#### 5. The pipeline (09:44 to 09:49)

- **What was done** (`4032839`): the `survey2scene` package. It reads a
  survey DXF, classifies entities with a confirmed layer map, recovers
  levels, builds a conforming Delaunay terrain with flat-triangle repair,
  lifts and stitches features, and writes a scene file and a build log.
- **How it was tested:** on synthetic surveys with a known ground surface,
  so every test can compare the terrain with the truth.
- **Then** (`e24f198`): a `describe` command that says what any job file is
  and how to read it, a skill teaching the agents the route per file type,
  and `docs/TLDR.md`.

#### 6. The owner's existing workflow enters the repository (11:40)

- **What was done** (`69760e3`, pull request 1, by the owner):
  `landscape-workflow-reference.md`, a summary of the owner's present way of
  working: six AutoLISP commands in ZWCAD that turn a 2D survey with level
  annotations into 3D geometry, export it, and import it into SketchUp.
- **Why it matters here:** it is the baseline the framework is measured
  against, and it describes a route through CAD that the first design had
  not planned for.
- The framework was merged into `main` at 11:44 (`5534916`).

#### 7. First real survey, and a change of direction (13:03)

- **What prompted it:** the pipeline read its first real drawing, the Test
  Area survey: 2,350 entities, plan in millimetres with levels written in
  metres, no entity carrying a height, every level a text beside a flat
  point, 13 layers of levels.
- **Decisions the owner made** (D-01 to D-20 in `docs/tasks.md`, commit
  `eb457ac`). The largest is D-01: delivery in two stages. Stage 1 produces
  3D geometry inside a ZWCAD or AutoCAD drawing; SketchUp becomes stage 2.
  Others that changed the design: the layer mapping is confirmed for every
  survey, not once per surveyor (D-05); a layer is never taken to hold
  ground levels because of its name (D-06); every feature layer is built,
  draped or ignored (D-07); buildings are outlines in the terrain, not
  solids (D-15); trees are draped, not modelled (D-20).
- **What was built in response** (`7efa21e`, pull request 2, "Stage 1 round
  1"): written values get their own unit; level layers get an explicit role;
  numbers are paired with their markers; lines are fixed in the terrain at
  the levels marked on them; triangles with no levels under them are left
  out; contours can check a terrain built without them; `export-dxf` writes
  the scene as a 3D drawing.
- **Result on the Test Area survey** (`docs/tasks.md`, "Round 1"): 3,947
  terrain points and 7,591 triangles; the terrain within half a contour
  interval of the contours at 96.8% of 1,014 points, largest difference
  1.57 m, not looked into; 47 problems logged. 45 tests passing.
- **Left behind knowingly:** the requirements and the evaluator
  specification were not revised to match (T-160).

#### 8. One command to run a job (14:56)

Commit `a586eb5`: the `run` command (prepare the contract, propose a layer
map, then build and export the next round), `AGENTS.md`, and the
`survey-to-dxf` skill, which has the user review the contract and the layer
mapping.

#### 9. First full-size survey: a numerical failure (to 15:23)

- **What prompted it:** the first build of a full site survey, about 1.04 km
  by 0.86 km, with 4,414 spot-level records and 506 contours. It finished
  and wrote a scene, but the scene held 761,913 terrain points of which
  17,370 were used by a triangle, and the build log held 736,015 problems
  and was 90 MB.
- **How the cause was found:** a read-only diagnosis in a separate session,
  handed to the working session as text. Its strongest evidence was a
  numerical test: the same 50,000 terrain points gave a triangulation using
  16,122 of them at their stored coordinates and all 50,000 after being
  moved near the origin.
- **The chain of causes:**
  1. The local origin was taken from the corner of everything drawn. One
     stray entity at the drawing origin left the site hundreds of
     kilometres from the local origin.
  2. At that distance the triangulator could not tell closely spaced points
     apart, and left them out.
  3. A constraint ending on a left-out point could never become a terrain
     edge, so it was split again and again, each split adding points even
     closer together.
  4. Every failed segment was logged as its own problem, and every point
     stayed in the scene.
- **What was changed** (`9019e63`, pull request 3): the origin is the middle
  of the level points; the triangulation works about the middle of its
  points; a segment ending on a left-out point is given up and reported; the
  build stops when splitting alone would fill the contract's face budget;
  the scene holds only points the terrain uses; repeated problems are
  reported once per cause, with a summary by kind.
- **Result on the same survey:**

  | Measure | Before | After |
  |---|---|---|
  | Terrain points in the scene | 761,913 | 15,489 |
  | Points used by a triangle | 17,370 | 15,489 |
  | Problems logged | 736,015 | 1,982 |
  | Constraint segments that are not terrain edges | 734,111 | 0 |
  | Build log | 90 MB | 0.3 MB |

- **Why the tests had not caught it:** a test already built a survey
  400 km from the origin and passed, because with nothing stray in the
  drawing the old origin rule removed the distance. The failure needed two
  things real drawings have and the fixture did not: national-grid
  coordinates and something left at the drawing origin. The new tests add
  both, and on the old code the new fixture grows from 4,081 points to
  20,601 with 1,808 used.
- **Not explained by this fault:** the contour check on that survey, which
  was unchanged by the fix (largest difference 7.54 m). See entry 13.

#### 10. Working rules for the repository (15:25)

Commit `122f9a3`, pull request 4: a pushed branch is merged into `main`
through a pull request once the checks pass, and merged branches are
deleted. Requested by the owner.

#### 11. Running everything from the conversation

- **What prompted it:** the owner asked that the whole process run through
  the assistant, with no terminal to open and no environment to create by
  hand, and that settings be changed in dialogue.
- **What was done:** `tools/setup_pipeline.py`, which creates the
  environment when it is missing and prints the program to run; the skills,
  the builder agent and `AGENTS.md` now say that the assistant runs every
  command itself.

#### 12. A job set up in dialogue: the test-area crop

- **The drawing:** a crop of the original full survey, 12,203 entities on 49
  layers, 1,392 spot levels and 736 contour lines.
- **How the contract was settled:** one setting at a time, each shown with
  evidence read from the drawing.
  - *Units.* The file header says millimetres; the levels run from 67 to 90
    and the site is about 366 by 262, which only fits metres. Kept as
    metres. A header cannot be trusted over the geometry.
  - *Contour interval.* 90 contour levels, every one 0.25 m above the last.
  - *Contours* check the terrain and do not shape it (the owner's choice).
- **Decisions the owner made in that dialogue:**
  - Fences are assumed 1.5 m high.
  - Trees have no height: trunk positions and canopy outlines are draped.
    The tree symbol blocks were still being built as tree objects with an
    assumed 8 m height, through a block-name rule, and were re-mapped.
  - Kerbs stay draped.
  - A wall has no single height. Its top follows the coping levels surveyed
    along it, interpolated between them along the wall's length. This
    answers part of Q-03. It is not built yet (T-130), and no layer of
    coping levels could be found in this drawing.
- **Result, round 1:** 10,559 terrain points, 20,872 triangles, no
  constraint segment left out, 1,336 problems (nearly all features lying
  beyond the surveyed ground), contours within half an interval at 95.7% of
  points, largest difference 7.54 m.

#### 13. What the numbers showed that the drawing did not

Found by measurement while reading the result of entry 12; none of it is
visible in a plan view.

- **Levels that are not ground.** The 7.54 m contour difference is at a
  place where a contour reads 81.50 and a ground level 81.52, and two more
  points on the ground-level layer read 89.07. In all, 21 points on that
  layer stand more than 2 m above their six nearest neighbours, at about ten
  places. Each is built into the terrain as a spike. Open.
- **Coverage.** The terrain covered 64% of the area inside the outermost
  levels; a quarter of the wall length had no ground under it.

#### 14. What the owner's eye showed that the numbers had not flagged

- **An island.** Looking at round 1 in CAD, the owner found three terrain
  triangles detached from the rest. Cause: the pipeline leaves out any
  triangle with a side longer than 25 m, as having no levels under it. In
  that corner the levels are on a grid about 18.5 m apart, whose diagonal is
  about 26.2 m. The triangles joining the island had longest sides of 25.9
  to 26.9 m.
- **What was tried:** the limit was measured against coverage (62% at 25 m,
  70% at 30 m, 86% at 75 m). Round 2 was built at 30 m, a job parameter in
  the job folder: one terrain piece, 71% coverage. A longer limit does not
  fill the wide gaps and bridges places with no levels.
- **A gap under a shrubbery.** The owner then pointed at a large empty area
  where the surveyor could not take levels, and said the ground there should
  connect, interpolated between the levels around its edge.
- **What was built:** a long triangle is now left out only where it opens
  onto the outer edge of the survey. Where surveyed ground shuts a gap in on
  every side, the ground is interpolated across it. That ground is marked:
  listed in the scene file, counted with its area in the build log, and
  drawn on its own layer (`3D-TERRAIN-INTERPOLATED`), so it is never passed
  off as surveyed. The marking is decided from the measured levels alone, so
  a wall crossing the gap does not turn interpolated ground into surveyed
  ground.
- **Result, round 3:**

  | Measure | Round 2 | Round 3 |
  |---|---|---|
  | Triangles | 21,456 | 24,278 |
  | Left out as too long | 151 | 82 |
  | Interpolated across enclosed gaps | none | 2,856 triangles, 11,254 m2, in 6 gaps |
  | Area covered | 71% | 82% |
  | Wall length with terrain under it, of 2,276 m | 1,724 m | 1,935 m |
  | Problems logged | 1,044 | 540 |
  | Contours within half an interval | 95.0% | 94.0% |

  The largest gap filled is the shrubbery, 8,660 m2. The contour check is
  slightly worse because interpolated ground follows the contours less
  closely than surveyed ground; the contours there are the only measure of
  how far off it is.

#### 15. A second failure, caused by the fix in entry 14

- **What happened:** the first build of round 3 ran out of memory.
- **Cause:** with the gap filled, more walls lay on ground and were stitched
  into the terrain. Two of the points this added were 0.04 mm apart, closer
  than the 0.1 mm at which points are meant to count as one, but on either
  side of a boundary in the grid used to merge them, so both were kept. Each
  then lay "on" a line ending at the other, each line was cut at the other's
  end, and putting the cuts back went round for ever.
- **What was changed:** a point closer than the snapping distance to an
  existing point is that point, whichever grid cell it falls in; a point is
  not treated as lying along a line when it is at one of the line's ends;
  and putting cuts back now stops the build with a reason if it ever goes
  round.
- **The fault was older than the change that exposed it.** It needed a
  drawing with enough stitched lines to produce such a pair.

#### 16. A lighter terrain: walls stop being terrain edges

- **What prompted it:** looking at round 3, the owner found the ground far
  too finely triangulated around walls and across the interpolated area, and
  asked for it to be simplified even at the cost of precision at the foot of
  a wall, to keep the SketchUp model light.
- **What was measured:** the same job built twice, with and without the two
  faces of each wall put into the terrain as edges. With them: 12,196
  terrain points and 24,278 triangles. Without: 1,832 and 3,574. So 85% of
  the terrain's triangles served only to make wall faces into terrain edges.
- **Why they carried nothing:** a wall face took its levels from the terrain
  under it. Putting it in changed the triangles and added no knowledge of the
  ground. The design had come from the research (an object should share
  edges with the terrain so that it neither floats nor sinks); a wall laid on
  the finished terrain meets that aim without the edges.
- **What was changed:** walls and kerbs are laid on the finished terrain
  like fences. A retaining wall still goes into the terrain, because the
  ground differs on its two sides. The old behaviour stays available as a
  parameter.
- **Result, round 4 against round 3:**

  | Measure | Round 3 | Round 4 |
  |---|---|---|
  | Terrain points | 12,196 | 1,832 |
  | Terrain triangles | 24,278 | 3,574 |
  | Of which interpolated | 2,856 | 463 |
  | Points along walls | 10,715 | 2,915 |
  | 3D drawing file | 15.9 MB | 7.3 MB |
  | Contours within half an interval | 94.0% | 94.0% |

- **What it cost:** the two grounds were compared at 76,923 points on a 1 m
  grid. They agree within 1 mm at 90% of points and within 0.23 m at 99%.
  700 points differ by more than 0.25 m; 505 of those are within 30 m of one
  of the levels that are not ground (entry 13), and the largest difference
  elsewhere is 0.64 m, inside an interpolated gap. Where levels are sparse,
  which triangles join them decides the ground between them.

#### 17. Reading what a layer holds: the wall labels

- **What prompted it:** the owner pointed out that the wall heights on this
  survey are not on a layer of their own. They are text on the general label
  layer, beside the walls, and every new survey may arrange its layers
  differently.
- **What the drawing showed:** 35 labels on that layer name a wall or are a
  bare height. 24 read like "Brick Wall 2mh", 6 read like "Low Wall 83.76m",
  and 5 carry no number. The walls join into 196 runs; 12 runs carry a
  label, and those hold 1,436 m of the 2,276 m of wall.
- **The owner's reading** (D-25): "mh" is the height of the wall above the
  ground at that spot; "m" alone is the level of the coping, like a spot
  level. Both give the height of the wall.
- **How the question was put:** one open question at a time, with the
  evidence from the drawing beside it. The owner asked for this form.
- **What it corrected:** entry 12 says no layer of coping levels could be
  found. There is none; the heights are on a layer shared with every other
  label. The label layer was already mapped as notes, and no wall took a
  height from it. Why is the first thing to find out (T-135).
- **Recorded as work for later:** a report of what each layer holds, for
  every new survey (T-115); wall heights from labels beside the wall
  (T-135); levels on the ground layer that are not ground (T-125).

#### 18. The changes had not been evaluated

- **What prompted it:** the owner asked whether every edit made that day had
  passed through the framework's evaluation. It had not. The changes were
  checked by the pipeline's own tests and by the measurements in each build
  log; no round on a real survey had been graded by the evaluator, and the
  evaluator specification still described the SketchUp-only design from
  before entry 7.
- **The owner's decision** (D-24): revise the evaluation and have every
  change evaluated.
- **What was done:** the requirements were brought into line with decisions
  D-01 to D-25 (version 0.3.0: each requirement names its stage, building
  solids are retired, twelve requirements are new). Two limits moved into
  the job contract so that they can be graded: the widest gap between levels
  the terrain may span, and the share of contour points the terrain must
  match. The evaluator specification is being revised from them by the
  specification-writing agent. *To be continued in the next entry.*

#### 19. The levels that were not ground, and a stage the framework lacked

- **What prompted it:** the second open question put to the owner. Of the
  21 levels on the ground layer standing more than 2 m above their
  neighbours (entry 13), 18 sit at telegraph poles and carry the value of an
  "Overhead Cable=...m" label nearby. They are cable heights, recorded on the
  same layer as the ground. Three, in the north, have no label.
- **The owner's answer was a design, not a choice between the options
  offered** (D-26, D-27). The survey is loaded and then reviewed. What the
  drawing makes plain is decided in the review without asking: a cable
  height is plainly not ground. What it leaves open goes to the user as
  questions before any modelling. Every parameter and every question has a
  default chosen by the framework, which the user may change later.
- **What was built:** a review of the ground levels before modelling. A
  level is left out when a label within 10 m states the same level under a
  name and the level stands 1 m or more off the ground around it; the build
  log lists each one with the reason. A level that stands 2 m or more off
  the ground with no label becomes a question, with the default that it is
  kept. All four figures are parameters with those defaults.
- **A false alarm found by the tests:** the first version judged a level
  against the median of its neighbours and asked about a corner of the
  synthetic survey, where the ground climbs steadily to the edge and every
  neighbour is lower. A level is now judged against both the median of its
  neighbours and the plane through them, and stands off the ground only as
  far as the nearer of the two says. With that, the three unlabelled levels
  in the north of the real survey read as ground on a rising slope, and no
  question is raised.
- **Result, round 5 against round 4:**

  | Measure | Round 4 | Round 5 |
  |---|---|---|
  | Levels left out as not ground | none | 18 |
  | Questions raised | none | none |
  | Contours within half an interval | 94.0% | 97.8% |
  | Largest difference from a contour | 7.56 m | 0.93 m |
  | Root mean square difference | 0.53 m | 0.05 m |

  The contour check had carried the same largest difference of about 7.5 m
  since the first full survey (entry 9). It was these cable heights all
  along.
- **Still to build:** the review as a stage of its own, covering more than
  the ground levels, with a place for the user's answers (T-116).

#### 20. A file SketchUp can open

- **What prompted it:** the owner named it the highest priority: a way to
  export the model in a format SketchUp reads, to carry on modelling there
  by hand (D-28).
- **What was built:** `model.dae`, a COLLADA file, written beside the 3D
  drawing on every run. What is drawn, and on which layer, now comes from
  one place, so the drawing and the SketchUp file always hold the same
  things; the drawing written after that change was compared with the one
  written before it, entity for entity, and is identical.
- **Choices made for SketchUp:** the model is in metres and sits at the
  origin, not at survey coordinates, where SketchUp loses precision; the
  offset back is reported. Each layer of the drawing is one group, because a
  group per feature would bring thousands of component definitions. The
  terrain is one connected surface, with interpolated ground under a
  material of its own. A surveyed point is drawn as a small cross.
- **Where the assistant overreached:** SketchUp was installed on the
  machine, so the assistant started a second copy of it with a script to
  import the file, check it and save a SketchUp file. The owner, who had
  SketchUp open with their own work, stopped that: the framework only has to
  write a file SketchUp can open. The script was removed.
- **What that leaves unconfirmed:** the file is checked by reading it back,
  not by opening it in SketchUp. How SketchUp treats its lines and names its
  groups is not known until the owner imports one.

#### 21. The evaluator gets a model of its own

- **What prompted it:** the owner asked for the evaluator to run on Opus 5.5
  (D-29).
- **What changed:** the evaluator's agent definition names that model. The
  builder and the main session are unchanged, so the model that grades is no
  longer the one that builds.
- **Assistant's reading:** this adds to the evaluator's independence, which
  so far rested on what it may read and write. The owner did not give a
  reason.

#### 22. The evaluation is rebuilt for stage 1, and fails the first round it grades

- **What prompted it:** the owner asked whether every change passed through
  the framework's evaluation. It did not: the evaluator specification still
  described a SketchUp model, and no check script existed. The owner asked
  for the evaluation to be revised and every change to be graded (D-24).
- **What was built:** the requirements were brought up to the decisions
  taken so far (0.4.0), including the survey review and the file SketchUp
  opens. The specification was rewritten by its own agent (0.4.1; 44
  criteria, 34 run on a stage 1 job). A separate agent then wrote the check
  scripts from the specification alone, without reading the pipeline, with
  tests that seed six defects and expect each to be caught.
- **Contract fields:** the specification could not grade four things without
  a number from the contract, so four optional fields were added, each with
  a default chosen by the framework (D-27): the stage of the job, what
  counts as a flat triangle, how close a level marker must be to a line, and
  how close a label must be to a level.
- **First verdict:** round 5 of the test area, which the owner had judged
  good by eye, came back `ESCALATE` with four failing blockers and five that
  could not be measured because an earlier one failed. Two failures were
  confirmed against the files by hand: three draped features with points
  hundreds of kilometres from the site, carried from the survey into both
  output files; and needle triangles in the terrain where survey points lie
  a fraction of a millimetre apart, because the pipeline's merge distance is
  fixed in its code and is tighter than the contract's tolerance. A third is
  a disagreement of 4 mm between the pipeline and the specification over
  when a label names a level. The fourth is not yet investigated.
- **The evaluator against its own reference:** the clean synthetic survey
  the pipeline's tests use does not pass either. That is recorded as an
  expected failure in the evaluator's tests, not hidden, and it means the
  evaluator is not yet calibrated (REQ-066).
- **Where the specification gave way:** the scripts' writer listed twelve
  places where it was ambiguous or could not be implemented as written, and
  implemented the most literal reading of each: vertices on a curve's chord
  (P1, P13); merged vertices making zero-area triangles (P6); no canopy
  circle in stage 1 (P1); the form of a schedule reference (T2); merged
  interpolated triangles shorter than the gap limit (L8); re-hashing after
  the last check (X2); what the protected hash leaves out (D0); which entity
  types carry which level role (D2); the duplicates formula (C2); where
  per-object lists go in the verdict (D6); what counts as a group in the
  SketchUp file (L9); the model hash when there is no model.
- **Still to do:** stage 2 and validation builds are not implemented in the
  scripts, and the round cap counted development rounds.
- **Assistant's reading:** the first graded round shows the gap the owner
  suspected. Five rounds had been accepted on screenshots and counts, and
  the first independent measurement found defects none of those showed.

#### 23. The first round built against a verdict

- **What prompted it:** the owner asked for the three faults confirmed in
  round 5 to be fixed and a sixth round built and graded.
- **How each fix travelled:** two of the three needed more than a change to
  the pipeline. Leaving out what lies far from the site needed a
  requirement (REQ-007), a rule in the specification, a check in the
  scripts and a list in the scene file before the pipeline could be said to
  be right. The label allowance became a contract field that both sides
  read. Only the merge distance was a change to the pipeline alone, and
  there the fault was a tolerance fixed in the code against the project's
  own rule.
- **The evaluator corrected the fix:** the first version of the off-site
  rule listed only entities on layers in use. The new check counted 253
  more, on an ignored layer, that the requirement also covers. The pipeline
  was changed to list them.
- **A fix that went too far:** to remove the last thin triangle the
  assistant first thinned every line going into the terrain. That removed
  the triangle and broke another criterion: 47 segments of a bank line were
  no longer edges of the terrain. The thinning was cut back to the one
  place that caused the triangle, a crossing point falling within a
  millimetre of a line vertex, and both criteria then passed.
- **Result:** round 6 has no criterion unmeasured. Passing for the first
  time with a measurement behind them: every ground level lies on the
  terrain (1,372 levels, no residual); 97.8% of contour length lies within
  half a contour interval of the terrain, against 90% asked; no hole or
  long triangle is unexplained; the interpolated ground is marked; the file
  for SketchUp holds what the drawing holds and stays on the site.
- **Still failing:** line points on curves, where the specification asks
  for more than the chord tolerance allows (T-165); five small vegetation
  outlines at the terrain's edge with kinks of 0.3 to 0.8 m, a fault not
  seen before (T-169); and the check that the builder did not change the
  protected folders, which fails by design while the framework itself is
  being changed between rounds (T-168).
- **Assistant's reading:** this is the loop the framework was designed
  around, run for the first time: a verdict, changes made against it, and a
  second verdict that shows what the changes did, including the one that
  did harm.

*Note, 28 December 2026: entry 23 records work done on 28 December, not
19 December as the date heading above it suggests. Entries 20 to 22 are
from 19 December.*

### 28 December 2026

#### 24. Every session starts from the shared copy

- **What prompted it:** the owner asked that every session begin by pulling
  `main` from GitHub, and that the project's instructions say so.
- **What changed:** the instructions for the main session now put that
  first, with two conditions the assistant added: unfinished local work is
  reported and kept, never discarded to get to `main`; and if `main` cannot
  be brought up to date cleanly the session stops and says so.
- **Why it matters here:** this session had resumed nine days after its
  last work, on a branch that was not yet merged, with the browser signed
  out of GitHub so that no pull request could be opened.

#### 25. The heights had been written on the drawing all along

- **What prompted it:** the owner asked that the framework check every
  layer of a drawing for text beside the base of a wall or fence that gives
  its height, on a layer of levels or any other, and give the wall or fence
  that height; and that this be done at the first stage, when the
  parameters are set (D-30).
- **What the last round showed:** in round 6 every one of 805 wall lines and
  120 fence lines had the height assumed from the contract. The build
  listed 45 height notes on the label layer as lying beside no wall or
  fence. Measured against the drawing, 44 of them lay between 0.05 m and
  0.86 m from one.
- **The cause:** when a survey is moved to a local origin (entry 9) its
  points move, but the points along a text's baseline, which a note is
  found by, had been left in survey coordinates. No note had been within
  reach of a line on any survey moved that way. The task list had fence
  notes as done, from a survey built before that change. The tests had not
  caught it: a test survey near the origin is not moved, and the one built
  far from it carried no note.
- **Three further limits behind it:** one note served one line; a number
  followed by `m` alone, which the owner had read as the level of the
  coping (D-25), was not read; and a note gave a height only to the line it
  lay beside, where this surveyor draws a wall as many lines end to end.
- **What changed:** one reader of height labels (`labels.py`), used by the
  first stage and by the build. The first stage reports, layer by layer,
  the texts that state a height, at the proposal and again when the map is
  confirmed (REQ-017). The build gives each run of wall, fence or hedge the
  top its labels state (REQ-039, rewritten): the scene holds the level of
  the top at every point of the line. Two contract fields set the reach of
  a label and the greatest height it may give. Decisions D-31 to D-34 are
  the framework's own defaults (D-27), for the owner to change.
- **Measured on the test-area crop, round 7:** 86 labels are read, 45 as a
  height above the ground and 41 as the level of the top; 56 lie beside a
  wall and 30 beside a fence; none is left over. Before lines were joined
  into runs, 55 of the 805 wall lines and 24 of the 120 fence lines took a
  stated height. With runs, 449 wall lines (1,375 m of 2,276 m) and 44
  fence lines (531 m of 711 m) do. 24 runs have more than one line; the
  longest has 117. The stated heights at the points of those lines run
  from 0.46 m to 3.88 m.
- **Not settled:** 135 m of wall with an assumed height runs within 0.6 m
  of wall with a stated one, most likely the other face of the same wall
  (T-137). The owner asked, for later, whether a wall has one height or a
  varying one; as built it varies between labels (Q-14). Levels on a layer
  given the role of top levels are not yet used as labels.
- **The evaluation, in part:** the specification was revised to 0.6.0 by
  its writer agent: two criteria added (T9, which texts are height labels
  and that each is used or listed; X5, the first-stage report), T7 rewritten
  to measure the tops along a run, and T2, C2 and C3 changed. The check
  scripts were not brought up to it in this piece of work (T-170), so round
  7 has no grade against 0.6.0. Graded by the 0.5.0 scripts it stands as
  round 6 did, with T2 failing in addition, because those scripts expect
  every wall and fence to carry one height.
- **What the specification's writer could not settle from the requirement:**
  eleven points, among them: from which point of a text its distance to a
  line is measured (the pipeline estimates the length of the text from a
  character width fixed in the code); words such as "wide" and "dia" that
  the pipeline takes as another measure; the nearer of two labels at one
  point being the one used; the top following the ground where a straight
  run of level would pass below it; and that labels found unusable after
  the terrain is built are added to the entities not built after the
  ceiling on that share has been checked. Each needs a ruling (T-170). The
  writer also found the report calling a layer with no class "used by the
  build" when the build did not read it; the build was changed to read it.
- **Raised by the owner while this was being built**, and recorded as
  tasks: walls to be capped (T-136); what the colours of the elements mean
  (T-146); a default rule for when contours go into the terrain (T-126);
  and that every project should begin with an analysis stage that sets the
  parameters from the survey itself, which the repository has only in part
  (T-117).

## Themes

These are the writer's readings of the events above (written by the
assistant on 19 December 2026), to be tested against later entries and
replaced where they turn out wrong.

- **The research moved the problem.** The project began as "have an agent
  model a site in SketchUp" and became "condition survey data with
  deterministic code, and use agents to read the drawing and to check the
  result". Most later decisions follow from that.
- **The owner's practice moved it again.** The first design targeted
  SketchUp only. The owner's existing CAD workflow and the first real
  drawing produced twenty decisions in one sitting and a two-stage delivery.
- **Synthetic fixtures passed while real drawings failed.** Each real
  drawing has carried something the fixtures did not: a stray entity at the
  drawing origin, a header that states the wrong units, levels on the ground
  layer that are not ground, a survey grid whose diagonal is just over a
  fixed limit, two points 0.04 mm apart. Each became a test.
- **Two kinds of checking found different faults.** Measurement found what
  cannot be seen in a drawing (a precision failure, spikes from non-ground
  levels). The owner looking at the model found what the measurements had
  not been asked (an island, a hole that should be ground).
- **Saying what is not measured.** A recurring design rule: a wall height
  from a default goes on its own layer; ground interpolated across a gap
  goes on its own layer; a problem is logged rather than hidden.
- **A fix can expose an older fault.** Entry 15 came from entry 14, and the
  failure in entry 9 only appeared at full scale.
- **Asked to choose between options, the owner redesigned the stage.** The
  question about cable heights offered three ways to treat them; the answer
  set out when the framework decides for itself, when it asks, and that
  every setting starts from a default (entry 19).
- **A rule taken from the literature was undone by a measurement.** Sharing
  edges between walls and terrain was sound in principle and cost 85% of the
  mesh in practice (entry 16).
- **The checking that was designed was not the checking that was done.** A
  day of changes went through tests and build logs while the evaluator the
  framework was built around stood unused, because the design had moved away
  from what it could grade (entry 18).

## Still open

Carried in `docs/tasks.md` and `docs/open-items.md`; listed here only where
this record raised them.

- Wall tops that follow the coping levels (T-130), and which layer holds
  those levels in the original survey.
- The survey review covers the ground levels only, and the user's answers
  to its questions have nowhere to be recorded yet (T-116).
- A level far from the site still costs the triangulation its precision on
  the site. The points it loses are now reported, not corrected.
- The requirements and the evaluator specification still describe the
  design before entry 7 (T-160). The scene file has since gained a field for
  interpolated ground that the specification does not know about.
- The builder and evaluator loop has not been run on a real survey. In hand
  (entry 18).

## Material to collect for the case study

- *Owner to add:* the research session, and what the research was asked.
- *Owner to add:* the conversation behind `landscape-workflow-reference.md`
  and how long the manual workflow takes per survey, as the baseline.
- *Owner to add:* the screenshots of the island and of the shrubbery gap,
  before and after, if the client's drawing may be shown (Q-09).
- Time taken per stage. The commit times above give the order; they do not
  give effort.
- A comparison of the pipeline's drawing with the manual workflow's on the
  same survey (T-142).
