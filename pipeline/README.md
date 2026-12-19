# pipeline/

Owned by the builder. Turns a survey drawing into a scene file without
SketchUp. Everything here runs on Linux, macOS and Windows.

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
| `describe <file>` | What any job file is and how to read it, as JSON |
| `tiles <pdf-or-image>` | Cut a sheet into pieces small enough to look at in full detail |
| `inspect <survey>` | Layers, blocks, units, extent and level encodings of a drawing |
| `propose-map --job DIR` | Propose a layer-to-class mapping for the user to confirm |
| `confirm-map --job DIR [--assign LAYER=class]` | Record the confirmation, save the surveyor profile |
| `build --job DIR --round N --kind validation\|delivery` | Write `scene.json` and `build-log.json` |

`build` exits 0 when the scene is written, 2 when it stopped and a person has
to act (the build log says why and what to do), 1 on an error.

## Stages

| Stage | Module | Requirements |
|---|---|---|
| Intake: read DXF, units, flatten curves | `intake.py` | REQ-001, REQ-002 |
| Classification by the confirmed layer map | `layermap.py` | REQ-010 to REQ-012 |
| Local origin | `build.py` | REQ-004 |
| Levels: recover, check interval, join contours | `levels.py` | REQ-003, REQ-025 |
| Terrain: conforming triangulation, flat repair | `tin.py` | REQ-020 to REQ-023 |
| Features: lift, dimensions and their provenance | `features.py` | REQ-030 to REQ-038 |
| Stitching outlines into the terrain | `features.py`, `tin.py` | REQ-034, REQ-040 |
| Scene file and build log | `build.py` | REQ-069 |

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
- Feature outlines are laid on that terrain and added as constraints, so
  buildings, roads, paving, walls and kerbs share edges with the ground. The
  terrain is not moved to suit a feature, except at retaining walls, whose
  two faces become hard breaklines.

## What it assumes

- Levels are recovered by the rules in the evaluator specification, in the
  same order: 3D geometry, elevation property, block attribute, text beside
  a marker. A level of exactly zero counts as no level.
- Every number in the drawing is in drawing units, except stem diameter and
  girth in tree block attributes, which are millimetres
  (`stem_attribute_unit`).
- A height note is text on a building layer, inside the outline, of the form
  `H=6.50`, `HT 6.5` or `HEIGHT: 6.5`.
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
- Contour levels from label text. Contours need 3D geometry or an elevation.
- Level building pads, ridge and eaves levels, wall heights from 3D lines.
- A drawing whose plan and level units differ.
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
