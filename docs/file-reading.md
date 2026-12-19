# Reading job files: what is built in and what is optional

The agents read every file in a job through one command,
`survey2scene describe <file>`, taught to them by the project skill
`.claude/skills/survey-file-reading/`. Nothing else needs to be enabled. The
research behind this page is in
`research_notes/SketchUp survey to 3D automation/file_reading_skills_and_mcp_servers.md`.

## Built in

| File | Route | Library (licence) |
|---|---|---|
| DXF survey | `describe`, `inspect`, then the pipeline | ezdxf (MIT) |
| DWG survey | Converted to DXF when the ODA File Converter is installed; otherwise the build stops and asks for DXF | ezdxf add-on; converter not bundled |
| PDF schedule or report | Claude's Read tool; pdfplumber for exact tables | pdfplumber (MIT) |
| PDF drawing sheet | `describe` classifies each page; `tiles` cuts a page into readable pieces | pdfplumber, pypdfium2 (BSD/Apache) |
| CSV, XLSX | `describe` | standard library, openpyxl (MIT) |
| LandXML | `describe` (counts only) | standard library |
| OBJ, DAE, glTF, STL meshes | `describe` (per-object counts, bounds, closed or not) | trimesh (MIT) |
| Images | Read tool; `tiles` above 2,400 px | Pillow |
| SKP model | Not readable without desktop SketchUp; `describe` says so | none |

Install the readers with `pip install -e 'pipeline[read]'`. Claude's Read
tool needs `pdftoppm` (poppler-utils) to read a PDF in page ranges.

Two limits to keep in mind:

- A whole A1 sheet reaches the model at under 100 dpi, so spot levels on it
  are not legible. That is why sheets are tiled, and why a PDF is not a
  build input in this version.
- An image is never a source of dimensions or counts.

## Why no MCP server is enabled by default

A `.mcp.json` committed to a repository is loaded without an approval prompt
in headless runs and in single-repository cloud sessions, so every entry is
third-party code that runs for everyone who clones the project. None of the
MCP servers found reads survey geometry better than the libraries above, most
are weeks old or have one maintainer, and several expose a tool that runs
arbitrary code. Anthropic's `pdf` and `xlsx` skills cover text and tables,
which the built-in route already handles.

## Optional, for you to switch on

| Tool | What it adds | Why it is not on by default |
|---|---|---|
| ODA File Converter | DWG input | Proprietary; you download it; it may not be bundled in a commercial product |
| A SketchUp MCP server with read tools (for example `2ez4gcx/sketchup-mcp`) | Lets the evaluator query a model open in desktop SketchUp (model info, tags, checks, screenshots) until the project extension has its own audit | Two months old, one maintainer, tested on Windows only; has a tool that runs arbitrary Ruby, which must be switched off |
| OpenSkp | Reads a `.skp` on Linux | Unofficial and reverse-engineered; its accuracy on these models is unproven, so it cannot decide a criterion |
| PyMuPDF | Faster vector extraction from PDF | AGPL or commercial licence |
| Tesseract, ocrmypdf | Text from scanned sheets | System dependency; scanned input is for tracing with a person |
| Blender, QGIS, FreeCAD and AutoCAD MCP servers | Opening files in those applications | Need the desktop application; all can run arbitrary code |

To add one for yourself only, use the local scope so it is not committed:

```bash
claude mcp add --transport stdio --scope local sketchup -- node /path/to/sketchup-mcp/server/index.mjs
```

Then grant an agent only the tools it needs, by name, in its definition:

```yaml
tools: Read, Grep, Glob, Bash, Write, mcp__sketchup__model_info, mcp__sketchup__check_model
```

Both agents list their tools explicitly, so they get no MCP tool unless it is
named there. The server command and tool names above come from that
project's documentation and have not been run here. Keep Ruby evaluation off
(`SKETCHUP_MCP_RUN_RUBY=false` for that server); REQ-062 forbids it.

Do not send client drawings to a remote conversion service. Several DWG MCP
servers upload the file to an operator nobody has vetted.
