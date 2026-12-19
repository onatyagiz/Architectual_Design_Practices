---
name: survey-file-reading
description: How to read each kind of file in a survey-to-SketchUp job (DXF, DWG, PDF sheets and schedules, CSV and XLSX, LandXML, SketchUp models, exported meshes, images). Use before opening any job file, and whenever a file will not open with the Read tool.
---

# Reading job files

Start with one command for any file. It prints JSON saying what the file is
and how to read it:

```bash
survey2scene describe <file>
```

`survey2scene` is the program whose path `python3 tools/setup_pipeline.py`
prints; that script sets up `.venv` when it is missing.

Read that JSON, not the raw file. Measurements come from code; looking at a
drawing or an image is only for orientation.

## By file type

| File | How to read it | Limits |
|---|---|---|
| `.dxf` survey | `describe` (or `inspect`) lists layers, entity types, blocks, sample text, units, extent and how levels are encoded | Do not open the DXF as text; it is thousands of lines of group codes |
| `.dwg` survey | Same command. It converts through the ODA File Converter when that is installed | With no converter it stops. Ask the user for DXF; do not look for another converter |
| `.pdf` schedule or report | Read tool (whole file up to 10 pages, then `pages: "1-5"`) | Use pdfplumber `extract_tables()` when rows must be exact |
| `.pdf` drawing sheet | `describe` says whether each page is vector, scanned or text. To look at detail: `survey2scene tiles <file> --page N`, then Read each tile | A whole A1 sheet is shown at under 100 dpi, so levels are unreadable. A PDF is not a build input in this version |
| `.csv`, `.xlsx` | `describe` gives columns and first rows. The Read tool opens CSV but refuses XLSX | A tree schedule needs the column names `describe` prints |
| LandXML `.xml` | `describe` counts points and surfaces | Not a build input in this version |
| `.skp` model | Only desktop SketchUp can measure it, through the project extension | Without SketchUp the answer is "unknown". Never infer the model from the scene file |
| `.obj`, `.dae`, `.glb`, `.stl` mesh | `describe` gives per-object vertex and face counts, bounds and whether it is closed | The file does not state its units |
| `.png`, `.jpg` render or scan | Read tool for an overview; `tiles` for anything larger than 2,400 px | Never take a dimension or a count from an image |

## Rules

- A survey's levels are read by the pipeline with fixed rules. If `describe`
  shows `without_level` entities or no `level_encodings`, tell the user what
  the surveyor needs to re-export instead of reading levels off a picture.
- A scanned sheet is degraded input. Tile it, show the user, and trace
  together; do not build from it unattended.
- If a reader library is missing, the command says which one. Run
  `python3 tools/setup_pipeline.py`, which installs what is missing.
- If you are the evaluator: `describe` is for finding your way around a
  file. It is the builder's code, so no verdict may rest on it; measurements
  come from the scripts under `evaluator/`.
- Do not add an MCP server to read a file. The optional ones and their risks
  are listed in `docs/file-reading.md`; enabling one is the user's decision.
