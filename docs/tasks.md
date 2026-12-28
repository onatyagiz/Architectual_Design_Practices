# Tasks and staging

What is to be done, in what order, and which decisions each task rests on.
Written on 19 December 2026 after the first real survey was read by the
pipeline. `docs/open-items.md` remains the list of undecided points; this
file turns them, and the findings from the real survey, into staged work.

The work is set out in three tables: **Stages**, **Tasks** and **Open
points**. The decisions the tasks rest on, and the record of round 1, follow
them.

Three kinds of ID are used here:

- `D-nn` is a decision the project owner has made.
- `Q-nn` is a question still open for the project owner.
- `T-nnn` is a task. Work on a task goes on a branch named after its ID, for
  example `T-101-written-value-units`.

## Stages

The project is delivered in two stages (D-01), after a stage of foundations.
The counts are of tasks, as of 28 December 2026, after round 6 on the
test-area crop.

| Stage | Name | What it delivers | Parts | Tasks | Done | In part | Not started |
|---|---|---|---|---|---|---|---|
| 0 | Foundations | The repository, its documents and the machines made ready for stage 1. | None | T-001 to T-006 (6) | 0 | 2 | 4 |
| 1 | Survey to 3D in ZWCAD or AutoCAD | Commands or scripts that run in ZWCAD or AutoCAD and turn a 2D survey drawing into 3D geometry inside a drawing. | 1A job parameters; 1B layer mapping; 1C levels and terrain; 1D features; 1E output and running in ZWCAD; 1F checks that need no SketchUp | T-101 to T-169 (42) | 20 | 11 | 11 |
| 2 | SketchUp | The SketchUp model. | None | T-201 to T-207 (7) | 0 | 2 | 5 |

The repository was first written with SketchUp as the only target. Its
README, `docs/TLDR.md`, `docs/architecture.md` and `CLAUDE.md` still say so
until T-001 is done.

## Tasks

One row per task, in the order of the stages. The Stage column gives the
stage, and for stage 1 the part of it, as named in the Stages table.

The Status column is the one place a task's status is kept. Change it, and
the counts in the Stages table, in the same branch as the work.

- **Done.** Nothing is left to do. A remark after it says what was built, or
  what the owner may still want to check.
- **In part.** Some of it is done. The remark says what is left.
- **Not started.** The task may still not be ready to start: the Needs
  column says what it waits for.

| ID | Stage | Task | Comes from | Needs | Status |
|---|---|---|---|---|---|
| T-001 | 0 | Rewrite the openings of `README.md`, `docs/TLDR.md`, `docs/architecture.md` and `CLAUDE.md` for the two-stage direction. | D-01, D-11 | None | **Not started.** The four files still open with SketchUp as the only target. |
| T-002 | 0 | Add the "Landscape Master, December 2026" bundle (19 scripts and its README) to the repository unchanged, as the stage 1 baseline. | `landscape-workflow-reference.md` | The bundle from the owner | **Not started.** The bundle is not in the repository. |
| T-003 | 0 | Keep client drawings out of git: ignore job inputs and move the test survey to `jobs/<job-id>/input/`. | First real survey | Q-09 | **In part.** Job folders are ignored by git (`jobs/*/`). After round 1 the survey DWG lay in the repository root, uncommitted; it is not in git. Q-09 is still to be confirmed. |
| T-004 | 0 | Check the LibreDWG conversion of the test survey against a DXF exported from ZWCAD: entity counts per layer, and the 158 "Object handle not found" warnings. Until then the converted file is provisional. With stage 1 running in ZWCAD, ZWCAD can write the DXF itself, which removes the converter from the normal route (owner decision 7 in `docs/open-items.md`). | First real survey | A DXF export from the owner | **Not started.** Waits for the DXF export. |
| T-005 | 0 | Document the local setup. The default `python3` on the development Mac is PyPy and cannot run the pipeline; a `.venv` with Python 3.12 does, and the 32 tests pass there. | First real survey | None | **In part.** `tools/setup_pipeline.py` creates `.venv`, and `AGENTS.md` says to run it. The note about PyPy is not written down. |
| T-006 | 0 | Install Python and the pipeline on the Windows machine that runs ZWCAD, together with the owner, and run the tests there. | D-10, D-11 | The owner, at that machine | **Not started.** |
| T-101 | 1A | Add the units of written values to the contract template and schema. Apply them to levels and dimensions read from text and attributes; keep the drawing units for geometry. Stop the build where D-02 says so. Test with a synthetic survey drawn in millimetres with levels in metres. Today one factor is applied to everything, so a level of 84.64 in a millimetre drawing becomes 0.08 m without any error. | D-02 | None | **Done.** `survey.written_units` in the contract; a build stops where D-02 says so. |
| T-102 | 1A | Fix the list of parameters asked at job creation (plan units, written-value units, contour interval, use of contours, surveyor, datum) and update step 1 of the `survey-to-3d` skill. Revise REQ-060, which allows three user actions for a first job. | D-03 | T-101, T-103 | **In part.** REQ-060 is revised. The list of parameters is not fixed, and step 1 of the skill does not name written-value units, the use of contours or the datum. |
| T-103 | 1A | Add the contract parameter for the use of contours: build from them, or check against them. | D-04 | None | **Done.** `survey.contours_use` is `build` or `check`. |
| T-110 | 1B | Confirm the layer mapping on every job. Revise REQ-011 and REQ-060, step 2 of the README workflow and the header of `profiles/layer-map.default.yaml`. A saved profile pre-fills the proposal and nothing more. | D-05 | None | **In part.** Done in the code: a saved profile pre-fills a proposal and never confirms it. REQ-011, REQ-060 and the profile header are revised. Step 2 of the README workflow still says once per surveyor. |
| T-111 | 1B | Give each level layer a role (shapes the ground, top of a feature, not used for the terrain). The proposal must not default a `Levels` layer to ground. Show, as evidence, how far each layer sits from the open-ground levels near it. On the test survey that measure separates `LevelsCoping` (typically 2.3 m above ground, 34 points) from the layers at ground level. | D-06 | None | **Done.** A layer named for levels is proposed as `level_layer` and stops the build until it is given a role. The proposal prints each such layer's height above the nearby ground levels. |
| T-112 | 1B | Add the draped treatment beside built and ignored. Give the scene schema a place for entities that are classified but not built, and check that draped and ignored entities do not count towards the unclassified share. | D-07; `docs/open-items.md` | None | **In part.** The `draped` meaning exists, and annotation that is not modelled is listed in the scene file (`not_modelled`). Ignored entities are still not listed anywhere. |
| T-113 | 1B | Paths: path levels feed the terrain and path edges are kept as lines in it by default; add the option to drape paths instead. | D-08 | T-111, T-112 | **Done.** A path edge is fixed in the terrain at the levels marked on it. To drape a path instead, give its layer the meaning `draped`. |
| T-114 | 1B | Correct the default rules that mis-map the test survey (`StreetFurniture` was proposed as trees, because the keyword TREE matches inside STREET) and record the confirmed mapping for it. | First real survey | Q-07 | **In part.** `StreetFurniture` no longer matches the tree rule. The mapping confirmed for the test survey is in its job folder, outside git. Q-07 is open. |
| T-115 | 1B | Layer content report for every new survey. Before the mapping is confirmed, show for each layer what it actually holds (kinds of entity, numbers that read as levels or as heights, what the text sits beside) so that a layer is given its role from its content. Include layers that mix several kinds of information, such as a label layer that also carries wall heights. | D-22 | T-111 | **In part.** The first stage reads the text on every layer and reports, layer by layer, the texts that state a height beside a wall, fence or hedge, at `propose-map` and again at `confirm-map` (REQ-017). Other kinds of content are not yet reported. |
| T-116 | 1B | The survey review as a stage of its own, run after the survey is loaded and before the model is built. It gathers what each layer holds (T-115) and every check that can be made on the drawing alone; decides what is plain, with the evidence written down; and puts what is left to the user as questions, each with its default. The user's answers are kept in the job folder and applied on every later build. Today the review covers the ground levels only and runs inside the build. | D-26, D-27 | T-115 | **In part.** The review of ground levels exists (`survey2scene/review.py`) and runs inside the build. It is not a stage of its own, covers nothing else, and the user's answers are not recorded. |
| T-117 | 1B | The analysis stage sets each project's parameters from its own survey. Every project starts with it: the survey is loaded and analysed, and the framework proposes the contract's values for that survey (units, contour interval and how contours are used, the reaches for labels and levels, the gap limit, default heights where the survey states none), each with the evidence it rests on, for the user to accept or change before anything is built. Today a new job's contract is a copy of one template, the same for every survey, and four of its settings are shown to the user. | Owner, 28 December 2026; D-26, D-27 | T-115, T-116 | **Not started.** The layer proposal and the report of height labels (REQ-017) are the parts of this stage that exist. |
| T-120 | 1C | Find out why the pipeline recovers 648 levels where the drawing has 749 level markers and 40 level texts without a marker, then correct the pairing rule. Things to examine: pairing across layers, code text such as `CP-BKW` beside the number, and levels given as text only (`LevelsService`). In the trial build, with `LevelsSpot` and `LevelsPath` as the only ground layers, 459 of 486 markers were given a level; 27 markers got none and 31 level texts found no marker. | First real survey | None | **Done.** Numbers are paired with markers on their own layer, along the text's length, for the most pairs at the least total distance. On the test survey 666 ground levels and 39 wall-top levels are recovered; 3 markers have no number in reach. |
| T-121 | 1C | Read a contour's level from its label. Re-join lines broken at labels (REQ-025), report conflicting labels and unlabelled pieces, and never guess a level. On the test survey all 53 contours are flat and carry their level only as text. | D-04 | T-101 | **Done.** 44 of the 53 contour lines take a level from a label, and join into 36 lines; 9 pieces have no label in reach and are reported. |
| T-122 | 1C | Check the finished terrain against the contours where they were not used to build it. The threshold belongs in the contract. | D-04 | T-121, T-103 | **Done.** The build log gives the difference between terrain and contours. The contract's `tolerances.contour_check_min_share` judges it, and the evaluator grades it. |
| T-123 | 1C | Limit a job to a chosen area and report what lies outside it. Use the earlier failure with 52 unresolved building vertices 146 to 163 m outside the terrain as the test case. The trial build of 19 December 2026 showed the same weakness: path lines that leave the surveyed area pulled the ground out into 188 long triangles with no levels under them. | `landscape-workflow-reference.md` | None | **In part.** The terrain stops where the surveyed levels stop, and a line beyond them no longer stretches it. A boundary chosen by the user is not built. |
| T-124 | 1C | Keep each building outline as fixed lines in the terrain at its surveyed levels, taking those levels from `LevelsBuilding` and from `LevelsSpot` points on the outline. Build no building solid, and report an incomplete outline (the `Building` layer holds six polylines and one loose line). Revise REQ-030 and remove the default building height. The trial build of 19 December 2026 still made 6 m solids. | D-15, D-16; `landscape-workflow-reference.md` | T-111 | **Done.** Six outlines fixed in the terrain, the terrain cut away inside. The one loose line on the `Building` layer is reported as an open outline. |
| T-125 | 1C | Levels on a ground-level layer that are not ground. Leave out a level that a label names as something else, put a level that stands well off the ground with no label to the user as a question, and record the user's answer in the job so that it is applied on the next build. | Round 1 on the test-area crop; D-26 | T-116 | **In part.** Levels a label names as something else are left out and listed in the build log, and a level that stands well off the ground around it with no label is put as a question and kept (`survey2scene/review.py`). Still to do: a way for the user's answer to such a question to be recorded in the job and applied on the next build (T-116). |
| T-126 | 1C | A default rule for when contour lines go into the terrain as well as the spot levels. Today the contract makes one choice for the whole survey (`survey.contours_use`: build or check). Spot levels on a grid miss landform that closely spaced contours show, so the rule should bring contours in where they are close together and the ground is complex, with more detail where that ground is near a building. The first stage should show the user where the contours are that close and offer to include them, with the framework's default already chosen (D-27). | Owner, 28 December 2026 | T-116 | **Not started.** On the test-area crop the contours are checked against the terrain and not built into it. |
| T-127 | 1C | Retaining walls found from the ground. Where the ground differs from one side of a wall to the other by more than a set amount (0.3 m to start with, as a contract field), treat the wall as a retaining wall: bring the levels at its base on each side into the terrain and keep the wall as a line in it, so that the step in the ground shows in the model. Today walls are not terrain edges (process log, entry 16), so the ground runs smoothly under a wall whatever the levels on either side, and a wall is a retaining wall only when its layer is given that class. The analysis stage should show the user which walls it reads this way (T-117). | Owner, 28 December 2026 | T-116 | **Not started.** |
| T-128 | 1C | Edges of roads and paths as break lines in the terrain. The triangles of the terrain should divide along the edge of every road and path, so that in SketchUp the surface of a road or path can be given its own material apart from the ground around it. Decide with it whether the file for SketchUp puts the triangles inside each road and path in a group or material of their own. Today a path edge is an edge of the terrain only where levels are marked on it (T-113); elsewhere road and path edges are lines laid on the terrain, and the triangles run across them. | Owner, 28 December 2026 | T-145 | **Not started.** |
| T-130 | 1D | Wall tops from the surveyed coping heights: the top runs between them along the wall (D-21), and the contract default is used, marked as assumed (REQ-038), where a wall has none. | `landscape-workflow-reference.md` (high priority there); D-21 | Q-03, T-111, T-135 | **In part.** The top of a wall runs between the heights its labels state (D-31), along the whole run of lines the wall is drawn as (D-34). On the test-area crop 1,375 m of 2,276 m of wall takes its height this way. Levels on a layer given the role of top levels are not yet used. |
| T-131 | 1D | Fence and hedge heights from the surveyor's notes on the `Text` layer. | D-13 | Q-08 | **Done.** Read by the same reader as wall labels (D-33). An earlier fault had left every note unread on a survey moved to a local origin (process log, entry 25). On the test-area crop 531 m of 711 m of fence takes its height from a label. |
| T-132 | 1D | Trees: drape the trunk positions (37 blocks) and canopy outlines (13) onto the terrain, with no tree object. The tree notes (38) are kept for stage 2. | D-20 | T-112 | **Done.** Trunk positions and canopy outlines are draped. |
| T-133 | 1D | Steps and banks: step lines with `LevelsStep`, and bank lines with `LevelsTopBank` and `LevelsBottomBank`, shape the ground. | D-12, D-14, D-18 | T-111 | **Done.** Step and bank lines are fixed in the terrain at the levels marked on them. |
| T-134 | 1D | Model the area inside each building footprint as flat ground at the lowest level on its outline. The pipeline README lists level building pads as not implemented. | D-15, D-17 | T-124 | **Done.** Flat ground at the lowest level on each outline. |
| T-135 | 1D | Wall heights written as text beside the wall on a shared label layer. Find the label texts that lie along a wall and read as a wall height, pair each with its wall and its position along it, and pass them to T-130 as the heights the wall top runs between. A text that cannot be paired is reported, not guessed. The reader of fence and hedge notes (T-131) is the place to start. On the test-area crop the label layer is already mapped as notes and no wall took a height from it; find out why first. | D-21, D-22, D-25 | T-115, T-130 | **Done.** 86 labels on the test-area crop's label layer are read, 45 as heights above the ground and 41 as levels of the top; none is left over. |
| T-136 | 1D | Cap the walls: close the top of each wall with a face, so that a wall is a closed shape and not two open sides. Decide with it whether fences and hedges, which have no thickness, stay as single upright faces. | Owner, 28 December 2026 | T-130 | **Not started.** Walls are drawn as upright faces along the surveyed line, open at the top. |
| T-137 | 1D | A wall drawn as two lines, one for each face. A label gives its height to the nearest line and to that line's run; the line of the other face keeps the assumed height. Decide how the second face is recognised and given the same top. | Round 7 on the test-area crop | T-130 | **Not started.** On the test-area crop 135 m of wall with an assumed height runs within 0.6 m of wall with a stated one. |
| T-138 | 1D | Carry a height across small gaps in a wall or fence. Where two pieces of one wall or fence are separated by a gap smaller than a set amount (0.3 m to start with, as a contract field), treat them as one wall, so that a label beside any piece gives its height to the whole length. Today a run joins only lines whose ends meet within `tolerances.horizontal_m` (D-34), so a piece across even a small gap keeps the assumed height. Decide with it whether the gap itself is drawn as wall. | Owner, 28 December 2026 | T-130 | **Not started.** |
| T-140 | 1E | Write the scene as a 3D drawing: terrain mesh, built features, draped linework, one layer per class, in the survey's own units and coordinates. Decide here whether an export near the origin is also offered. | D-01, D-11 | None | **Done.** `survey2scene export-dxf` writes `model.dxf` on layers named `3D-...`, in the survey's units and coordinates. |
| T-141 | 1E | The ZWCAD command or commands the user runs. Check every function used against ZWCAD as well as AutoCAD. | D-01, D-11 | Q-02, T-006 | **Not started.** |
| T-142 | 1E | First full run on the Test Area survey, compared with the output of the present fast workflow on the same drawing. | First real survey | T-002, T-101 to T-141 | **In part.** The test survey was built and exported on the development Mac. The drawing has not been opened in ZWCAD and has not been compared with the fast workflow. |
| T-143 | 1E | Run the second survey when it arrives, including the comparison in T-004. | Owner | T-142 | **In part.** Two further drawings were built, the full site survey and the test-area crop (process-log entries 9 and 12). The comparison in T-004 is not done. |
| T-144 | 1E | Add `survey2scene run` for contract review, layer confirmation and delivery DXF export. Share the project guide and `survey-to-dxf` skill across agents and test the workflow and skill copies. | D-03, D-05, D-11 | T-110, T-140 | **Done.** |
| T-145 | 1E | Write the scene as a file SketchUp opens. | D-28 | T-140 | **Done.** `survey2scene export-dae` writes `model.dae` (COLLADA), in metres at the origin, one group per drawing layer, the terrain as one surface with interpolated ground under a material of its own; `run` writes it beside the drawing. The file has not been opened in SketchUp, so how SketchUp treats the lines and the group names is unconfirmed until the owner imports one. |
| T-146 | 1E | Say what the colour of each kind of element means, in one place the user can read, and make the 3D drawing and the file for SketchUp follow it. Today each drawing layer has a colour chosen in the code and nothing explains it. Include how an assumed height and interpolated ground are told apart from measured ones. | Owner, 28 December 2026 | T-140, T-145 | **Not started.** |
| T-150 | 1F | Write the holdout selector. A validation build cannot run without it. | `docs/open-items.md` | None | **Not started.** |
| T-151 | 1F | Correct the flat-triangle test (P4) in the evaluator specification: it counts very small sloping triangles as flat, and it accepts any flat area that a survey level touches. | `docs/open-items.md` | None | **Done.** From specification 0.4.1, P4 tests slope against `tolerances.flat_gradient`, and an area the scene declares level no longer excuses a triangle. |
| T-152 | 1F | Set the accuracy thresholds in the contract template once Q-06 is answered. | `docs/open-items.md` | Q-06 | **Not started.** Waits for Q-06. |
| T-153 | 1F | Run the numeric checks on the scene file and the 3D drawing: fit at the levels used, error at withheld levels, the contour check, and the list of assumed dimensions. | D-04; REQ-021, REQ-023, REQ-038 | T-150 to T-152 | **In part.** The check scripts run on the scene file and the drawing of a delivery build. The error at withheld levels waits for T-150. |
| T-160 | 1F | Bring `specs/requirements.md` into line with decisions D-02 to D-20, then regenerate `specs/evaluator-spec.md` with the `evaluator-spec-writer` agent. Round 1 changed the pipeline first, so the code now departs from REQ-011 and REQ-060 (confirmation on every survey), REQ-030 (no building solid), REQ-033 (trees draped in stage 1) and from the specification's rule for pairing a level text with its marker. | Round 1 | T-001 | **Done.** Requirements 0.4.0 and evaluator specification 0.4.1 (44 criteria, 34 of them run on a stage 1 job). Both are now at 0.5.0. |
| T-161 | 1F | The evaluator's check scripts for stage 1 (`evaluator/checks/`, `evaluator/gate.py`, `evaluator/run_checks.py`), written from the specification and tested with seeded defects. | D-24 | T-160 | **In part.** Done for stage 1 delivery builds, and brought up to specification 0.5.0. Not done: stage 2, validation builds (`select_holdout.py`), the reference fixtures REQ-066 asks for. |
| T-162 | 1F | Leave out of the model anything the survey holds far from the site, and report it. Found by the evaluator (L9) on round 5: three draped features with points up to 477 km away went into the drawing and the SketchUp file. | D-24, D-28 | T-161 | **Done.** (REQ-007.) An entity with a point further than `intake.max_origin_distance_m` from the local origin is left out and listed in the scene's `off_site`. On the test area: 256 entities, 253 of them on an ignored layer. |
| T-163 | 1F | Merge terrain points closer than `tolerances.horizontal_m`. Found by the evaluator (P6): the pipeline merges below 0.1 mm, a value fixed in the code, which leaves needle triangles where survey points are a fraction of a millimetre apart. | D-24 | T-161 | **Done.** Terrain points closer than `tolerances.horizontal_m` are one point, and of a line vertex and a crossing point within that tolerance of each other only one goes into the terrain. On round 6 the evaluator finds no degenerate triangle and no hanging vertex. |
| T-164 | 1F | Settle how far a label's number may differ from the level it names, as one contract field read by the build and by the evaluator. Found by the evaluator (T8): the pipeline allows 15 mm, the specification 11 mm, and two cable levels fall between. | D-26 | T-161 | **Done.** `survey.level_label_match_m` (0.015 m, chosen by the framework under D-27) is read by the build and by the evaluator. The owner may change it. |
| T-165 | 1F | Line vertices up to 9 mm off the surveyed line (P1, 848 vertices on 37 features) and 20 terrain vertices the build log does not account for (P13). The scripts' writer reads both as the specification asking more of points draped on a curve's chord than the chord tolerance allows; not yet investigated. | D-24 | T-161 | **Not started.** P1 still fails on round 6. |
| T-166 | 1F | The clean synthetic survey does not pass the evaluator (P1, P9, P13, T2, T7; P6 with contours in the terrain). Decide for each whether the pipeline, the synthetic survey or the specification is wrong. Until then REQ-066 is not met. | D-24 | T-161 | **Not started.** |
| T-167 | 1F | The twelve places the scripts' writer found the specification ambiguous or not implementable as written (listed in process-log entry 22). Each needs a ruling in the specification. | D-24 | T-161 | **Not started.** |
| T-168 | 1F | Rounds made while the framework is being developed count against `process.max_rounds`, so a development job escalates on that alone. Decide how a development job is told from a delivery. | D-24 | None | **Not started.** |
| T-169 | 1F | A draped line that runs past the edge of the terrain takes, for each point outside, the level of the nearest terrain vertex, which can be a different height from the ground beside the line. Found by the evaluator (P5) on round 6: five small vegetation outlines at the terrain edge have kinks of 0.3 to 0.8 m. Take the level from the nearest point of the terrain's edge. | D-24 | T-161 | **Not started.** |
| T-170 | 1F | Bring the evaluator's check scripts up to specification 0.6.0: the new criteria T9 (which texts are height labels, and that each is used or listed) and X5 (the first-stage report), T7 rewritten for tops along a run, and T2, C2 and C3 changed for a feature whose height comes from labels. Rule on the eleven points the specification's writer found ambiguous in REQ-039 and REQ-017 (process log, entry 25). Then grade round 7. | Specification 0.6.0 | T-161 | **Not started.** The scripts still implement 0.5.0, so they fail T2 on every feature with a stated top. |
| T-201 | 2 | Choose the hand-off from stage 1 and pin the SketchUp version. | `docs/open-items.md` | Q-10 | **In part.** `model.dae` is the hand-off for now (D-28). The SketchUp version is not pinned and Q-10 is open. |
| T-202 | 2 | Build the SketchUp side: the extension described in `sketchup/README.md`, or a checked import of the stage 1 drawing. | `sketchup/README.md` | T-201 | **Not started.** |
| T-203 | 2 | Build the evaluator's audit scripts and fixtures (REQ-066). | `evaluator/README.md` | T-202 | **Not started.** |
| T-204 | 2 | Trees as shared components, starting from `lightweight_oak_tree.rb`. | `landscape-workflow-reference.md` | T-132, T-202 | **Not started.** |
| T-205 | 2 | Test whether SketchUp runs unattended reliably enough for the loop. | `docs/open-items.md` | T-202 | **Not started.** |
| T-206 | 2 | Close the remaining interface gaps and linter limits listed in `docs/open-items.md`, including a sanctioned way to amend a contract. | `docs/open-items.md` | None | **In part.** Stage 1 work closed some items: the P4 test, the list of entities not modelled, and separate units for the plan and for written values. `docs/open-items.md` has not been brought up to date. |
| T-207 | 2 | Package the framework for use outside this repository. | `docs/TLDR.md` | T-202 | **Not started.** |

## Open points

Questions still open for the project owner, and the tasks each one holds
back. Points of the evaluator specification that are undecided are in
`docs/open-items.md`.

| ID | Question | Blocks |
|---|---|---|
| Q-02 | Which ZWCAD version runs stage 1, and whether AutoCAD must also work. The rest is answered in D-10. | T-141 |
| Q-03 | Wall heights. D-21 and D-31 settle how the top runs between and beyond the heights stated along a wall. Still open: a wall with no height stated anywhere on its run takes the contract default, marked as assumed; whether that default should instead be taken from walls nearby. | T-130 |
| Q-06 | The accuracy test: minimum number of checkpoints for a pass, whether a holdout fraction of zero is allowed, and the hard maximum error (owner decisions 2, 3 and 4 in `docs/open-items.md`). | T-152 |
| Q-07 | Treatment and role of the remaining layers of the Test Area survey: `Gate`, `Canopy`, `Control`, `Hatching`, `Overhead`, `SlopeSymbol`, `Service`, and the level layers `LevelsHedge`, `LevelsTree`, `LevelsService`. | T-114 |
| Q-08 | The meaning of the surveyor's notes: fence notes such as `CBF 1.25H`, `PRF` and `PKT`; `HEDGE 5mH`; tree notes such as `CE 0.19/7`. | T-131, T-132 |
| Q-09 | Whether client drawings may be committed to the repository. Proposed answer: no; job inputs are ignored by git. | T-003 |
| Q-10 | Stage 2 hand-off. For now (D-28) SketchUp imports `model.dae`, written by the pipeline. Still open: whether a SketchUp extension that reads the scene file is wanted later, and the SketchUp version to pin (owner decision 1 in `docs/open-items.md`). | Stage 2 |
| Q-14 | Raised by the owner on 28 December 2026, to come back to: does the framework give a wall one height along its full length, or a height that varies? As built (D-31) it varies. Each label marks a height at the nearest point of the wall; the top runs evenly from one label to the next and keeps the last label's height beyond the ends. A wall has one height only when it has one label or its labels agree. The owner to confirm this is what is wanted, or to say where one height should be used. | T-130 |

Answered, and no longer listed: Q-05 by D-24, Q-12 by D-25, Q-13 by D-26.
For Q-13: on the test-area crop 18 of the 21 levels are overhead cable heights, named by their labels, and are left out. The other three fit the slope of the ground around them and are kept.

## Decisions made on 19 December 2026

| ID | Decision |
|---|---|
| D-01 | Stage 1 delivers ZWCAD or AutoCAD scripts or commands. SketchUp is stage 2. |
| D-02 | House standard: the plan is drawn in millimetres and every written number (levels, heights in notes) is in metres. The units of written values are a contract parameter of their own. Where the drawing is not in metres and that parameter is empty, the build stops and asks. |
| D-03 | Job parameters are entered at the start of each job, in the job contract. |
| D-04 | Whether the contours shape the terrain is chosen per job. A dense grid of spot levels is enough on its own; a sparse one needs the contours. Where the contours are left out of the build, they are used as a check on the finished terrain. |
| D-05 | The layer mapping is confirmed for every survey, not once per surveyor. An earlier survey from the same surveyor may pre-fill the proposal. |
| D-06 | A layer is never taken to hold ground levels because its name starts with `Levels`. Each level layer is given a role at the confirmation: it shapes the ground, it is the top of a feature (coping, for example), or it is not used for the terrain. |
| D-07 | Each feature layer gets one of three treatments: built (a 3D object), draped (its 2D points and lines laid onto the terrain surface), or ignored. |
| D-08 | The terrain is shaped by the survey grid of spot levels, by the contours when D-04 includes them, and by the path levels. Paths can instead be draped, as an option. |
| D-09 | For the Test Area survey: `Drain` is draped and its levels do not shape the ground; `StreetFurniture` is ignored; `LevelsCoping` is wall tops; `LevelsFence` is the ground along the fence line. `Grid` is ignored (the pipeline's proposal, not discussed). |
| D-10 | The machine that runs ZWCAD is a Windows machine. The owner has administrator rights on it and Python may be installed there. |
| D-11 | In stage 1 the Python pipeline computes the geometry. A ZWCAD command hands the survey to it and draws what it returns. The alternative, AutoLISP alone, was set aside because it would mean rewriting code that already exists and has tests. |
| D-12 | Steps are landscape features. Their heights are treated like wall feet and path edges: each step line takes the level surveyed beside it and shapes the ground. How far steps are modelled beyond that is open (Q-11). |
| D-13 | The `Text` layer is not modelled and its labels are not levels. Heights written on it, such as fence and hedge heights, are still read. The owner suspects those heights may be on that layer by the surveyor's mistake. |
| D-14 | A bank is a landscape feature and is included in the terrain: its lines and its top and bottom levels shape the ground. |
| D-15 | Buildings are not built as 3D objects. The outline of a building, with the levels surveyed on it, is a terrain feature and is modelled into the terrain. The area inside the footprint is a flat piece of ground, on which the building is later modelled by hand in SketchUp. REQ-030, which asks for a closed solid per building, and the default building height in the contract have to be revised to match. |
| D-16 | The levels of a building outline are the points on `LevelsBuilding`, which record the ground at the building's corners and edges, together with any general ground levels (`LevelsSpot`) that sit on the outline. Not every outline level is on the building layer. |
| D-17 | The flat ground inside a building footprint sits at the lowest level found on that building's outline. Decided "for now", so it may be revisited. |
| D-18 | In stage 1, step lines are kept as fixed lines in the terrain at their surveyed levels, so the ground forms the flight. No separate step objects are built. To be judged on a worked example. |
| D-19 | Work proceeds in rounds: a round of development and checks, then an example is run, the owner checks it and writes back. |
| D-20 | In stage 1 trees are not modelled as 3D objects. The trunk positions (`TreeTrunk`) and the canopy outlines (`TreeSpread`) are recorded and draped onto the terrain mesh. |
| D-21 | A wall has no single height. Its top follows the coping heights surveyed along it, interpolated between them along the length of the wall. This holds for walls only. Fences take an assumed height and kerbs are draped. Answers the first part of Q-03. |
| D-22 | What each layer holds is worked out for every new survey, not taken from its name or from an earlier survey. On the test-area crop the wall heights are text on the general label layer, beside the walls, and not on a layer of their own. Extends D-05 and D-06. |
| D-23 | The terrain is kept light for SketchUp. Walls and kerbs are laid on the finished terrain and their faces are not terrain edges; precision at the foot of a wall is given up for fewer triangles. A gap in the levels that surveyed ground shuts in is filled by interpolation between the levels around it, and that ground is marked as interpolated. |
| D-24 | Stage 1 keeps the evaluation: the evaluator specification is revised to the present design, and every change to the pipeline is graded by it before it is reported as done. Answers Q-05. |
| D-25 | Wall labels on the test-area crop's label layer: a number ending in `mh` is the height of the wall above the ground at that spot; a number ending in `m` alone is the level of the coping, measured from the datum like a spot level. Both give the height of the wall. Answers Q-12. On that drawing 24 labels are heights, 6 are coping levels and 5 carry no number; 12 of the 196 runs of wall carry a label, and those runs hold 1,436 m of the 2,276 m of wall. |
| D-26 | The framework works in this order: the survey is loaded; the survey is reviewed; what the drawing itself makes plain is decided in that review without asking the user, and written down with its evidence (a level on the ground layer that a label names as an overhead cable is left out, for example); what the drawing leaves open is put to the user as questions before any 3D modelling; then the model is built and evaluated. Answers Q-13. |
| D-27 | Every parameter and every question has a default that the framework chooses, so that a build never waits for an answer. The user may change a default afterwards. |
| D-28 | A file SketchUp can open, to carry the model on by hand there, is the highest priority. The pipeline writes one; it does not have to be opened in SketchUp and checked by the framework. |
| D-29 | The evaluator agent runs on Opus 5.5, set in its agent definition. The builder and the main session keep the session's model. |
| D-30 | 28 December 2026. Heights of walls and fences are read from text beside the base of the line, whatever layer the text is on: a label layer, a layer of levels, any other. This is assessed at the first stage, when the parameters are set: the framework reports, layer by layer, which texts state a height, before the layer map is confirmed. |
| D-31 | Chosen by the framework (D-27), for the owner to change. Between two labels on a wall the top runs evenly from one to the other: as a straight run of level between two levels of the top, otherwise as a height above the ground that changes evenly. Before the first label and after the last the height above the ground stays. Answers the first open part of Q-03; see Q-14. |
| D-32 | Chosen by the framework (D-27). A number followed by `m` alone (D-25) is told from a height by the ground at the foot of the line: it is the level of the top when it stands above that ground by no more than `survey.height_label_max_m`, and a height when it is itself no more than that. A label lies beside a line when it is within `survey.height_label_reach_m` of it. Both are contract fields, 6 m and 3 m by default. |
| D-33 | Fences and hedges take their height from labels in the same way as walls. This replaces the part of D-21 that kept labelled tops to walls. A fence with no label still takes the assumed height. |
| D-34 | Chosen by the framework (D-27). A wall or fence drawn as several lines end to end is one run: lines of one class whose ends meet, where no third line of that class ends. The labels anywhere on a run set the top of every line in it. A run stops at a junction. |

## Round 1, 19 December 2026

The first round of development after the decisions above. All of it is on the
branch `stage-1-round-1` and none of it is committed. The pipeline's tests
pass (45: the 32 earlier ones, revised for D-15, and 13 new ones in
`pipeline/tests/test_stage1.py`), and the specification linter passes.

What each task reached, in this round and since, is in the Status column of
the Tasks table above.

### The run on the Test Area survey

In `jobs/test-area/`, which git ignores: the contract, the confirmed layer
map, and under `round-1/build/` the scene file, the build log, `model.dxf`
and `preview.png`.

- Terrain: 3,947 points and 7,591 triangles, about 93 m by 166 m, from 74.81 m
  to 86.03 m. 31 triangles with a side over 25 m were left out. 30 lines are
  fixed by levels marked on them.
- Contours as a check (D-04): at 1,014 points along 36 contour lines the
  terrain differs from the contour level by 0.07 m or less at 90% of points
  and by half the contour interval or less at 96.8%. The largest difference
  is 1.57 m and has not been looked into.
- 2.7% of entities are not built, under the contract ceiling of 5%.
- 47 problems are logged, most of them features that run on beyond the
  surveyed ground. Eight wall faces could not be offset from their centre
  line.

### Choices made for that run that the owner has not made

They are in the confirmed layer map of the run and are easy to change.

- `LevelsWall` and `LevelsFence` shape the ground. The owner confirmed that
  both sit at ground level, and D-12 treats wall feet like path edges; their
  role in the terrain was not stated outright.
- `LevelsHedge`, `LevelsTree` and `LevelsService` are not used (Q-07).
- `Gate`, `Service`, `Control`, `Hatching`, `Overhead` and `SlopeSymbol` are
  ignored (Q-07). `Canopy` is draped and `TreeText` is annotation.
- Every wall is 1.8 m high, the contract default, on a layer of its own in
  the drawing (`3D-WALL-ASSUMED-HEIGHT`) until Q-03 is answered.

### Found in round 1

- The five hedges make 9,275 faces of the drawing's 20,149, because their
  outlines are drawn with very many points. The drawing is heavier than it
  needs to be.
- The `Fence` layer holds 13 short parallel lines in the north of the site
  that may not be fences.
- The length of a text is estimated from its character count, to find the
  end a level is written against. The estimate fits this survey's font and
  has not been tried on another.

## The Test Area survey, as read on 19 December 2026

Read from a LibreDWG conversion that has not yet been checked (T-004).

- `Test Area Base Survey Drawing Clean.dwg`, AutoCAD 2018 format, 2,350
  entities, about 219 m by 294 m in plan.
- Plan in millimetres; levels written in metres, from about 75 m to 86 m.
- No entity carries a height. Every level is text beside a flat point.
- 53 contour lines with 54 labels, from 75.0 to 85.5 at 0.5 m intervals.
- 13 `Levels` layers. Before round 1 the pipeline recovered 648 levels; see
  round 1 above for the figures after it.
- Wall-top level less the nearest wall-foot level within 2 m: 13 pairs, from
  0.22 m to 3.13 m.
- A trial build ran end to end in a temporary folder, on a copy with the plan
  scaled to metres as a stand-in for T-101. It gave a terrain of 6,531
  triangles and 238 features, with all 322 feature dimensions taken from
  contract defaults and 19 problems logged. It stopped once, as designed,
  because 7.3% of entities were not built, and continued after that share
  was accepted. Nothing from the trial is kept in the repository.
