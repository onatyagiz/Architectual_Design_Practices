# ZWCAD to SketchUp Landscape Modelling Workflow (Reference)

Source: shared ChatGPT conversation "SketchUp Landscape Workflow"
https://chatgpt.com/share/6b266750-2920-83eb-a20b-bdc3e65eba71
Captured: 2026-12-19. Baseline name used in the source: "Landscape Master, December 2026".

## How to read this file

- This is a summary of a conversation, not the script source. The `.lsp` and `.rb` files are not included here. Add them to the repo separately (see "Bundle layout").
- Nothing below has been runtime tested as part of writing this file. The source itself states the consolidated bundle was not re-tested in ZWCAD or SketchUp, and that it may not reflect every earlier chat.
- Items marked UNCONFIRMED or CONFLICT need checking against the real scripts before relying on them.

## Purpose

Convert a 2D landscape survey DWG (with level annotations) into 3D geometry in ZWCAD using AutoLISP commands, export it to a separate DWG, and import that into SketchUp.

## Pipeline

```
Original 2D survey DWG (geometry + levels)
  -> LANDSCAPE3DFAST   prepare elevated geometry
  -> TERRAIN3DFAST     triangulated terrain mesh
  -> WALLS3DFAST  \
  -> TREES3DFAST   }   independent of each other, all require terrain
  -> PATHS3DFAST  /
  -> EXPORT3DFAST      3D DWG
  -> SketchUp import (units: Millimeters)
```

## Current commands (fast workflow)

| Order | Command | Version | File | Purpose | Required |
|---|---|---|---|---|---|
| 1 | LANDSCAPE3DFAST | V2 | `landscape3dfast_v2.lsp` | Spot levels, elevated path and building edges, wall/fence source geometry | Yes |
| 2 | TERRAIN3DFAST | V2 | `terrain3dfast_v2.lsp` | Triangulated terrain mesh with protected building and path breaklines | Yes |
| 3 | WALLS3DFAST | V2 | `walls3dfast_v2.lsp` | Simplified wall and fence surfaces. Uses surveyed wall-base levels where available, terrain draping elsewhere | Yes |
| 4 | TREES3DFAST | V1.1 | `trees3dfast_v1_1_zwcad_fix.lsp` | Projects tree trunks and canopy outlines onto terrain. Includes ZWCAD compatibility fix | Optional |
| 5 | PATHS3DFAST | V1.3 | `paths3dfast_v1_3_zwcad.lsp` | Separates roads and paths from soft landscape without regenerating terrain | Optional |
| 6 | EXPORT3DFAST | V2 | `export3dfast_v2.lsp` | Exports generated 3D geometry to a separate DWG | Yes |

Command sequence:

```
LANDSCAPE3DFAST
TERRAIN3DFAST
WALLS3DFAST
TREES3DFAST
PATHS3DFAST
EXPORT3DFAST
```

## Operating procedure

1. Prepare the survey. Save a separate DWG containing only the area to model. Keep the original survey layers and level annotations intact.
2. Load the scripts with `APPLOAD` (the six fast workflow scripts only).
3. Run the commands in the order above. Run each one individually and wait for it to finish before starting the next.
4. Shortcut: trees and path classification can be skipped. Go from WALLS3DFAST straight to EXPORT3DFAST.
5. PATHS3DFAST is interactive: click inside the relevant regions in Top View.
6. Import into SketchUp: File > Import > DWG > Options, set import units explicitly to Millimeters. Then check a known dimension with the Tape Measure tool.

## Survey layer selection

Prompts raised by LANDSCAPE3DFAST:

| Prompt | Survey layer |
|---|---|
| Spot levels and points | `LevelsSpot` |
| Path outlines | `Footpath` |
| Path levels | `LevelsPath` |
| Building outlines | `Building` |
| Building levels | `LevelsBuilding` (see CONFLICT below) |
| Additional building levels | `LevelsSpot` |
| Wall outlines | `Wall` |
| Wall base levels | `LevelsWall` |
| Fence outlines | `Fence` |

Prompts raised by TREES3DFAST:

| Prompt | Survey layer |
|---|---|
| Tree trunks | `TreeTrunk` |
| Tree spreads | `TreeSpread` |

CONFLICT: an earlier recap in the same conversation (26 Nov) mapped "Building levels" to `LevelsSpot` only. The later consolidated table uses `LevelsBuilding`, with `LevelsSpot` as additional building levels. The later version is used above. Confirm against the actual prompts in `landscape3dfast_v2.lsp`.

## Gotchas

- Layer selection is drawing-wide. Selecting a layer collects every object on that layer, not just what is visible on screen. Always work from a cropped copy of the survey.
- Wall base elevations: select `LevelsWall`, not `LevelsFence`.
- SketchUp import scale: if units are not set to Millimeters, the model imports 25.4x out of scale.
- Do not load the legacy scripts alongside the fast scripts. Some share internal function names and can overwrite newer routines.
- WALLS3DFAST defaults to a 900 mm wall height where matching coping geometry is unavailable. Wall heights are therefore not survey accurate.

## Known failure: unresolved building vertices (run logged 26 Nov)

Outcome of that run:

| Feature | Result | Status |
|---|---|---|
| Spot-level 3D points | 1,478 | Generated |
| Path edges | 1,543 / 1,543 | Complete |
| Building edges | 214 / 266 | Partial |
| Unresolved building vertices | 52 | Needs review |
| Wall source segments | 726 | Cached |
| Surveyed wall-base segments | 92 | Matched |
| Wall segments for terrain draping | 640 | Ready |
| Terrain mesh | none | Stopped |

Symptoms:

- LANDSCAPE3DFAST completed. TERRAIN3DFAST stopped because of 52 unresolved building vertices.
- The unresolved vertices were roughly 146 to 163 m outside the reference terrain mesh, so this is not a tolerance or interpolation issue.
- A distant coordinate appeared in the terrain report: `XY: 1901617.097, -907432.731`. Possible stray or duplicated survey geometry (not confirmed).
- A coincident elevation conflict of 566 mm was reported. The script kept the first elevation and marked it for review.

Suspected cause: the `Building` layer selection picked up buildings outside the intended survey area.

Diagnosis steps:

1. `LA` to open the Layer Manager.
2. Find the unresolved feature diagnostic layer and isolate it.
3. Zoom Extents to locate the diagnostic points.
4. Check whether they belong to buildings outside the intended modelling area.

Resolution:

- Outside the required area: delete the diagnostic points and any unwanted generated feature geometry, then rerun TERRAIN3DFAST only. Do not rerun LANDSCAPE3DFAST.
- Inside the required area: resolve the building elevations instead of deleting the diagnostics.

## Outstanding development work

| Item | Priority | Detail |
|---|---|---|
| Accurate wall heights | High | WALLS3DFAST uses surveyed base levels but falls back to 900 mm. Reinstate surveyed coping levels without bringing back the slow wall reconstruction process. The user explicitly asked to fix this. |
| Building footprint cut-outs | High | Remove all valid building footprints from the terrain. Clearly identify incomplete building boundaries. |
| Large-area terrain failures | High | See the 52 unresolved building vertices failure above. Review survey extent and missing levels. |
| Path and road classification | Needs testing | Improve recognition of boundaries formed by combinations of walls, fences, buildings and path edges. |
| Automatic 3D tree placement | Future | Use surveyed tree centres and canopy diameters to position and scale lightweight SketchUp tree components. |
| Export units and local origin | Future | Set millimetre unit metadata automatically. Optionally relocate the exported model near the origin while preserving survey coordinates in the source DWG. |

## Testing status

| Tool | Status |
|---|---|
| Landscape preparation | Successfully run |
| Terrain generation | Working, with large-area issues |
| Simplified walls | Successfully run |
| Accurate wall heights | Requires development |
| Tree projection V1.1 | UNCONFIRMED: latest fix awaiting confirmation |
| Path classification V1.3 | UNCONFIRMED: latest fix awaiting confirmation |
| DWG export | Successfully run |
| SketchUp import scale | Resolved |

## Legacy commands (reference only)

Retained because they contain functionality removed from the fast workflow for speed. Not for normal use.

| Command | Version | Function |
|---|---|---|
| LANDSCAPE3D | V16 | Detailed landscape preparation |
| TERRAIN3D22 | V22 | Advanced constrained triangulation |
| TERRAIN3D | Basic | Original terrain generation |
| SPOT3D3 | V3 | Spot-level conversion |
| FEATURE3D5 | V5 | Feature elevation |
| FEATURE3D5L | V5 Layer | Layer-based feature elevation |
| WALLCLOSE3D5 | V5 | Wall footprint reconstruction |
| WALLLEVELS3D3 | V3 | Wall base and coping elevations |
| WALLMESH3D | V2 | Detailed wall mesh |
| FENCE3D3 | V3 | Detailed fence modelling |
| TREEPROJECT3D | V22 embedded | Original tree projection |
| LANDSCAPEEXPORT | V1 | Original export tool |
| LANDSCAPEEXPORTQUICK | V2 | Quick export tool |

Likely relevant to the wall height work: WALLLEVELS3D3 (base and coping elevations) and WALLMESH3D.

## SketchUp oak tree generator

- File: `lightweight_oak_tree.rb` (SketchUp Ruby).
- Creates a simplified reusable 3D oak component: 10 m high, 9 m canopy diameter.
- Separate from TREES3DFAST, which only projects surveyed outlines in ZWCAD.

## Bundle layout

`Landscape_Master_2026-12-19.zip` (19 scripts plus `Landscape_Master_README.txt`):

```
01_FAST_WORKFLOW/      six current scripts, numbered in loading order
02_SKETCHUP/           lightweight_oak_tree.rb
03_LEGACY_REFERENCE/   latest versions of the earlier specialist commands
```

## Working rules for changes

- Treat "Landscape Master, December 2026" as the baseline. Make all changes against this set, not earlier versions.
- Languages: AutoLISP targeting ZWCAD (not AutoCAD, so check ZWCAD compatibility of any function used) and SketchUp Ruby.
- Keep the fast workflow fast. Do not reintroduce slow reconstruction steps from the legacy commands without a clear reason.
- Bump the version in the command name or file name when a script changes, and update the tables in this file.
