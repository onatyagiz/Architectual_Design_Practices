# pipeline/

Owned by the builder. Turns a survey drawing into a scene file, and the scene
file into a 3D drawing for ZWCAD or AutoCAD, without SketchUp. Everything
here runs on Linux, macOS and Windows.

## Run it

From the repository root:

```bash
pip install -e 'pipeline[read,test]'
```

```bash
python3 -m pytest pipeline/tests -q
```

Without installing, put the package on the path instead:
`PYTHONPATH=pipeline python3 -m survey2scene <command>`.

| Command | Purpose |
|---|---|
| `run --job DIR [--survey FILE]` | Prepare the contract, propose a layer map, then build and export the next delivery round as `round-N/build/model.dxf` and `model.dae` |
| `describe <file>` | What any job file is and how to read it, as JSON |
| `tiles <pdf-or-image>` | Cut a sheet into pieces small enough to look at in full detail |
| `inspect <survey>` | Layers, blocks, units, extent and level encodings of a drawing |
| `propose-map --job DIR` | Propose a layer-to-class mapping for the user to confirm |
| `confirm-map --job DIR [--assign LAYER=class]` | Record the confirmation, save the surveyor profile |
| `build --job DIR --round N --kind validation\|delivery` | Write `scene.json` and `build-log.json` |
| `export-dxf --job DIR --round N` | Write the scene as `model.dxf`, a 3D drawing in the survey's own units and coordinates |
| `export-dae --job DIR --round N` | Write the scene as `model.dae`, a COLLADA model that SketchUp opens with File > Import. In metres, at the origin, one group per drawing layer |

For a new job, `survey2scene run --job "North Site"` looks for one DXF or
DWG in the job folder or its `input` subfolder. Use `--survey` with an
absolute or job-relative path to select one. Check the printed contract
values and rerun. Review the proposal, run `confirm-map` with your choices,
then rerun for the DXF. Each review returns 2, delivery returns 0 and an
error returns 1. An existing contract determines the survey on later runs.

`build` exits 0 when the scene is written, 2 when it stopped and a person has
to act (the build log says why and what to do), 1 on an error.

## Stages

| Stage | Module | Requirements |
|---|---|---|
| Intake: read DXF, drawing units and written units, flatten curves | `intake.py` | REQ-001, REQ-002 |
| Classification by the confirmed layer map | `layermap.py` | REQ-010 to REQ-012 |
| Local origin | `build.py` | REQ-004 |
| Levels: recover, read contour labels, check interval, join contours | `levels.py` | REQ-003, REQ-025 |
| Lines fixed by the levels marked on them | `features.py` | REQ-034 |
| Terrain: conforming triangulation, flat repair, limit of the surveyed ground | `tin.py` | REQ-020 to REQ-023 |
| Features: lift, dimensions and their provenance | `features.py` | REQ-030 to REQ-038 |
| Stitching outlines into the terrain, cutting out buildings | `features.py`, `tin.py` | REQ-034, REQ-040 |
| Scene file and build log | `build.py` | REQ-069 |
| 3D drawing | `export_dxf.py` | none yet |

Several of these stages now follow the decisions in `docs/tasks.md` (D-02 to
D-20) where those differ from `specs/requirements.md`, which has not been
revised yet: see task T-160 there.

## What each layer can be

A layer is given one meaning in the layer map, confirmed for every survey.

| Meaning | What happens to it |
|---|---|
| `spot_level` | Ground levels. They shape the terrain |
| `top_level` | Levels on top of a feature, such as a wall coping. Recorded, never terrain |
| `level_layer` | Levels whose role nobody has chosen. The build stops until each such layer is made `spot_level`, `top_level` or `ignore`. The starter profile gives this meaning to any layer named for levels, because the name does not say whether they are ground levels |
| `contour_major`, `contour_minor` | Shape the terrain, or check it: `survey.contours_use` in the contract |
| `building` | Outline fixed in the terrain at its surveyed levels; terrain cut away inside; flat ground inside at the lowest level on the outline. No solid |
| `road`, `paving`, `step`, `bank` | Lines fixed in the terrain at the levels marked on them |
| `wall`, `retaining_wall`, `kerb` | Both faces put into the terrain |
| `fence`, `hedge`, `boundary` | Laid on the finished terrain |
| `draped` | Not modelled. Points and lines laid on the finished terrain as drawn |
| `note` | Annotation, not modelled. A height written beside a fence, hedge or wall is read |
| `ignore` | Left out |

`propose-map` prints, for every layer of levels, how far its levels sit from
the ground levels near them, as evidence for whoever chooses the role.

## How the terrain is built

- Contours are resampled, then they, the surveyed breaklines and the spot
  levels are triangulated. Constraint segments are split until each piece is
  an edge of the Delaunay triangulation (a conforming triangulation). This
  needs only scipy, so there is no GPL or non-commercial dependency.
- Flat triangles (slope below `flat_gradient`) are repaired by adding a point
  with an estimated level: interpolated between two contours, or, inside a
  closing contour with no surveyed level, continued from the slope outside
  and held within half a contour interval. Extrapolated points are counted
  in the build log.
- A level marker that sits on a path edge, building outline, step or bank
  (within `line_level_snap_m`) marks that line's level there. Between two
  marked levels no further apart than `line_level_max_gap_m` the line rises
  evenly and is a fixed line in the terrain. Elsewhere the line is laid on
  the terrain built from everything else and added as a constraint, so
  outlines, walls and kerbs share edges with the ground.
- A triangle with a side longer than `terrain_max_edge_m` has no levels under
  it and is left out, and a line is put into the terrain only where it lies
  on surveyed ground. A path that runs on beyond the survey keeps its full
  length as a feature but does not stretch the terrain out to reach it.
- The terrain inside a building outline is cut away. A level surveyed inside
  a footprint is not used.
- Where the contract sets `survey.contours_use: check`, the contours stay out
  of the terrain and the build log reports how far the terrain lies from
  them (`contour_check`).

## What it assumes

- Levels are recovered in this order: 3D geometry, elevation property, block
  attribute, text beside a marker. A level of exactly zero counts as no level.
- A level text is paired with a marker on its own layer first, anywhere along
  the text's length, giving the most pairs and among those the least total
  distance, and never further than `level_text_max_m`. The evaluator
  specification still describes the earlier rule (each the other's nearest).
- Geometry is in the drawing units. Numbers written as text or attributes
  (levels, heights in notes) are in `survey.written_units`. Stem diameter and
  girth in tree block attributes are millimetres (`stem_attribute_unit`). A
  height held in the geometry itself (a 3D point, an elevation property) is
  read in drawing units; no survey with heights of that kind in a different
  unit from the plan has been tried.
- A contour drawn flat takes the level of the label nearest to it, within
  `contour_label_max_m`. A piece with no label takes the level of the piece
  it was broken from, across a gap no wider than `contour_join_gap_m` and
  straight ahead. A contour with two different labels, or with none in
  reach, is left out and reported.
- A height label is a text that states a height beside the line of a wall,
  fence or hedge, on any layer that is not ignored (`labels.py`, REQ-039).
  `Brick Wall 2mh`, `CBF 1.25H`, `HEDGE 5mH` and `H=1.8` give a height above
  the ground. A number followed by `m` alone, such as `CBF 86.19m`, is the
  level of the top when it stands above the ground at the line by no more
  than `survey.height_label_max_m`, and a height when it is itself no more
  than that. `Eaves=85.3m` names a level of something else and a bare number
  is a level; neither is a label. A label goes to the nearest line within
  `survey.height_label_reach_m`; one containing `HEDGE` goes to a hedge and
  any other to a fence or wall.
- A line can carry several labels. Each marks its height at the nearest
  point of the line. Between two labels the top runs evenly from one to the
  other; before the first and after the last the height above the ground
  stays. Lines of one class that meet end to end, where no third ends, are
  one run, and the labels of the run set the top of every line in it. The
  scene holds the result as `geometry.tops`, `height_marks` and `height_run`;
  such a feature has no `dimensions.height`.
- `propose-map` reports, layer by layer, the texts that state a height, and
  `confirm-map` reports again with the classes as confirmed and writes
  `height-labels.yaml` in the job folder (REQ-017).
- A tree is a block or point on a tree layer, with any circles around it; or
  a group of concentric circles. Block attributes `HEIGHT`, `SPREAD` and
  `DBH` are read, and a `NO` attribute looks the tree up in the schedule.
- A tree schedule is a CSV with a `tree` column and any of `height_m`,
  `crown_diameter_m`, `crown_n_m` `crown_e_m` `crown_s_m` `crown_w_m`,
  `stem_diameter_mm`, `stem_diameter_m`.
- Pipeline parameters are in `survey2scene/params.py`. They are not
  acceptance thresholds, and their digest is written into every scene file.

## Not implemented

- PDF input (REQ-005). The build stops and asks for DXF or DWG.
- DWG without the ODA File Converter installed.
- Terrain decimation (REQ-024). A terrain over budget is reported, not thinned.
- Wall heights from the surveyed wall-top levels. Those levels are recorded
  (`top_levels` in the scene file) but every wall still takes the contract
  default height.
- A chosen boundary for the area to model. The terrain is limited by the
  surveyed levels themselves, not by a line the user draws.
- A ZWCAD command. `export-dxf` writes a drawing to open in ZWCAD.
- The retaining-wall step is estimated: each face takes its level from the
  terrain 0.5 m beyond it. A survey that gives top and bottom breaklines is
  used as surveyed.
- Building the SketchUp model. That is `sketchup/`.

## Tests

`tests/make_survey.py` writes synthetic surveys of a valley whose ground
level is known exactly, so tests compare the terrain with the truth: fit at
every level used, error at withheld levels, no flat triangles, stitched
outlines present as terrain edges, origin offset, units, every way a build
should stop, and that two builds give identical files.

`tests/test_stage1.py` covers the decisions of 19 December 2026: a plan in
millimetres with levels in metres, roles of level layers, pairing of numbers
with markers, a path fixed at the levels marked on it, a line that runs
beyond the survey, buildings as outlines, draped layers, height notes,
contours levelled from labels and used as a check, and the 3D drawing.
