# Agent-facing ways to read the framework's input and output files

Research date: 2026-12-19. Scope: what is **not** already in `reports/SketchUp survey to 3D automation.md` and the two notes files (ezdxf, ODA File Converter, LibreDWG, GDAL, PyMuPDF, mhyrr/sketchup-mcp, zinin/sketchup-mcp2, darwin/supex and Trimble's SketchUp Connector are treated as established and only referred to).

How things were verified:

- **Registry**: the official MCP Registry REST API, `https://registry.modelcontextprotocol.io/v0/servers?search=<term>&version=latest`, queried 2026-12-19. Dates given as "registry" are the entry's `updatedAt`.
- **PyPI**: `https://pypi.org/pypi/<name>/json`, queried 2026-12-19 (latest version, upload date, licence).
- **README**: the repository's README fetched from `raw.githubusercontent.com/<owner>/<repo>/HEAD/README.md` on 2026-12-19. A successful fetch is my proof that the repository exists.
- **Last commit**: `https://github.com/<owner>/<repo>/commits.atom`, where fetched. Where I did not fetch it, the date given is a release or registry date and is labelled as such.
- Nothing was installed and no server was run. Tool lists and security properties are the projects' own claims.
- Nothing in this report came from memory notes (none exist for this repository).

---

## 1. MCP servers that read or query these file types

### 1.1 What the discovery tools returned

| Tool | Result |
|---|---|
| `SearchMcpRegistry`, `ListConnectors`, `SuggestConnectors` | **Not in this session's tool list** (ToolSearch did not surface them). I queried the official registry API directly instead (table below). `SuggestConnectors`, `SuggestSkills`, `SuggestPluginInstall` were not called. |
| `ListPlugins` (no filter) | `{"results":[]}`: no plugins enabled on the account. |
| `ListSkills` (no filter) | 19 enabled skills. Relevant: `pdf`, `xlsx`, `docx`, `pptx`, `skill-creator`. None for CAD, DXF, GIS or SketchUp. |
| `SearchSkills` [dxf, cad, autocad, dwg, sketchup, gis, survey, pdf] | One result, unrelated (`human-writing-style`). No CAD/GIS/SketchUp skill on the account. |
| `SearchPlugins` [cad, dxf, autocad, sketchup, gis, pdf, spreadsheet, 3d model] | 10 results, all "available", none enabled. Loosely relevant: **Text To Cad** (earthtojake, community; generates STEP/GLB/STL, does not read surveys), **ParCAD** (part design), **Pdf To Excel** (community skill), **EasyPDF** (remote MCP), **DevExpress Office & PDF File API** (.NET). Others unrelated. |
| `SearchPlugins` [sketchup, blender, qgis, autodesk, ifc, geospatial, rhino, freecad] | 10 results, none enabled. Relevant: **Ifc Skills** (Bharathi Kannan N, community, one `ifc` skill using IfcOpenShell), **Architecture & Built Environment Academy** (BNM, community, 73 skills incl. `geospatial-survey-site-intelligence`, `landscape-architecture-design`, `openbim-ifc-interoperability`), **AltoDocs** (remote MCP, has `altodocs-cad`), **revit-bim**. **No plugin for SketchUp, Blender, QGIS, AutoCAD or Rhino** in the Anthropic directory search. I did not open any of these plugins' contents. |

Official MCP Registry searches (substring match on server name; count returned, first page of 100):

| Term | Count | Relevant hits |
|---|---|---|
| dxf | 5 | none usable (laser/garment/countertop niche; one unrelated) |
| dwg | 4 | `io.github.dimitrovakulenko/dwg-mcp-server`, `io.github.bimwright/dwg-mcp`, `com.lorchlabs/dwg-to-pdf-converter` (1 unrelated) |
| autocad | 9 | `com.aecomcps/autocad-mcp`, `io.github.erik-blasko/autocad-mcp`, `io.github.woodystory/cad-mcp-for-autocad`, `net.dmytro-prototypes/cadbridge-mcp-autocad` (status **deprecated**), others domain-specific |
| autodesk | 3 | `com.autodesk.aps.api/fusion-local-mcp`, `com.autodesk.aps.api/product-help-mcp`, one community Revit server |
| sketchup | 1 | `io.github.2ez4gcx/sketchup-mcp` (new, see 1.7) |
| blender | 11 | several community servers (see 1.6) |
| ifc | 8 | `io.github.flinker-app/ifc-mcp`, `io.github.j03rul4nd/ifc-viewer-mcp` (rest unrelated) |
| qgis | 1 | `io.github.sinus7722/qgis-mcp` |
| freecad | 2 | `io.github.neka-nat/freecad-mcp`, `io.github.blwfish/freecad-mcp` |
| rhino | 14 | `com.aecomcps/rhino-mcp` only (rest are name collisions) |
| landxml | 1 | `io.github.mrfentmen/landxml-mcp` |
| pymupdf | 1 | `io.github.penny4nonsense/mcp-pymupdf` |
| markitdown | 3 | community wrappers (Microsoft's own `markitdown-mcp` is on PyPI, not found under this name in the registry) |
| docling | 3 | `io.github.docling-project/docling-mcp` |
| excel | 43 | `io.github.haris-musa/excel-mcp-server`, others |
| spreadsheet | 15 | `io.github.marekrost/mcp-server-spreadsheet`, others |
| csv | 53 | `io.github.melihbirim/csvql`, others |
| drawing | 4 | `net.dmytro-prototypes/drawing-mcp-server` |
| civil3d | 1 | `com.aecomcps/civil3d-mcp` |
| collada | 1 | `io.github.mrfentmen/collada-mcp` |
| gltf | 1 | trivial utility |
| topograph | 1 | OpenTopography data API (not a file reader) |
| geospatial | 6 | data-service servers, not file readers |
| **gdal, trimble, libredwg, ezdxf, trimesh, 3d-model** | **0 each** | none |
| opendesign | 2 | both unrelated to the Open Design Alliance |
| skp | 13 | **none relevant** (all name collisions) |
| survey | 57 | **none relevant** (questionnaire tools and lead-generation sites) |
| cad, aps, gis, pdf, mesh, ocr | 100+ each | first page only inspected; relevant hits are listed in the sections below |

**No ODA-based MCP server and no official Autodesk, Trimble, McNeel or OSGeo MCP server that reads DWG/DXF/SKP files was found.**

### 1.2 DXF

| Server | Maintainer, licence | Activity | Tools | Install | Needs | Caveats |
|---|---|---|---|---|---|---|
| [OmniZenRaj/dxf-mcp](https://github.com/OmniZenRaj/dxf-mcp) | individual; MIT (README) | **one commit**, 2026-09-06 (commits.atom) | `list_drawings`, `drawing_summary`, `list_layers`, `extract_bill_of_materials`, `check_standards`, `find_text`; read-only, ezdxf | git clone + `pip install -e .`; not on PyPI (`dxf-mcp` 404) | Python | File access confined to `DXF_MCP_ROOT` (resolves symlinks first, tested). No network. No entity-level geometry query. |
| [Codemod3/cad-mcp](https://github.com/Codemod3/cad-mcp) | individual; MIT (README badge) | 4 commits, all 2026-08-12 (commits.atom) | Read: `dxf_summary`, `dxf_list_layers`, `dxf_get_layer_entities`, `dxf_get_entities_by_type`, `dxf_get_text`, `dxf_get_dimensions`, `dxf_get_blocks`, `dxf_get_block_detail`. Write: `cad_create_editable_copy`, `cad_add_*`, `cad_delete_entity`, `cad_export_dwg` | `claude mcp add cad -- uvx --from git+https://github.com/Codemod3/cad-mcp cad-mcp` | Python/uv; ODA File Converter for DWG | Installs from an unpinned git HEAD. No path confinement stated. Has write tools. |
| [puran-water/autocad-mcp](https://github.com/puran-water/autocad-mcp) | Puran Water; licence not checked | active (README mentions December 2026 changes) | 8 consolidated tools (`drawing`, `entity`, `layer`, `block`, `annotation`, `pid`, `view`, `system`); ezdxf "headless" backend is for DXF **generation**; has `execute_lisp` on the AutoCAD backend | git clone + uv | Windows + AutoCAD LT 2024+ for the live backend | Aimed at P&ID drafting, not reading surveys. |

Assessment: both pure-DXF servers are thin ezdxf wrappers with a few days of history. They expose less than `pipeline/` already does with ezdxf directly, and their output shape is not the project's. **No reason to adopt either.** The agent-facing route for DXF is the project's own CLI plus the `ezdxf` launcher that ships with the library (verified locally, ezdxf 1.4.5): `ezdxf info`, `ezdxf audit`, `ezdxf browse`, and `ezdxf draw -o out.png --dpi 300 [--backend matplotlib|mupdf|custom_svg]`, which renders a DXF to an image the agent can look at. `ezdxf draw` needs matplotlib or PyMuPDF; neither is installed in this container.

### 1.3 DWG

| Server | Maintainer, licence | Activity | What it does | Install | Needs | Caveats |
|---|---|---|---|---|---|---|
| [dimitrovakulenko/dwg-mcp-server](https://github.com/dimitrovakulenko/dwg-mcp-server) | individual; **GPL-3.0** | last commit 2026-11-16 "Prepare 0.2.6"; registry 0.2.4 (2026-11-14); 76 commits, 25 stars | Read-only DWG/DXF via vendored **LibreDWG**, one Rust worker per file. Tools: `dwg.list_roots`, `dwg.open_file`, `dwg.close_file`, `dwg.list_types`, `dwg.list_file_types`, `dwg.describe_type`, `dwg.get_objects`, `dwg.query_objects`, `dwg.set_entity_properties` (in memory only), `dwg.list_render_views`, `dwg.render_view` (PNG/SVG), `dwg.report_feedback` | `claude mcp add --scope user --transport stdio dwg-mcp -- npx -y @dmytro-prototypes/dwg-mcp-server` | Node; binaries for macOS arm64, Windows x64, Linux x64/arm64; **no CAD app** | npm launcher downloads a native binary from GitHub Releases on first run (SHA-256 checked). Access limited to MCP roots or `DWG_MCP_ALLOWED_ROOTS`. Inherits LibreDWG's beta coverage. Writes a local feedback log. |
| `net.dmytro-prototypes/drawing-mcp-server` ([product page](https://dmytro-prototypes.net/products/drawing-mcp-server)) | same author; no repository listed | registry 0.2.14, 2026-12-17 | "Read, query, edit and render DWG drawings with AI. No AutoCAD required." npm `@dmytro-prototypes/cad-drawing-mcp-server` and a **remote** endpoint | npx or remote URL | — | **Not inspected.** Closed source as far as the registry shows; the remote variant means uploading drawings. |
| [bimwright/dwg-mcp](https://github.com/bimwright/dwg-mcp) | bimwright.dev; Apache-2.0 | registry 2.6.0, 2026-12-17 | Gateway to a **running AutoCAD 2022–2027** through an in-process ObjectARX .NET plug-in. 84 typed tools, e.g. `dwg_get_drawing_profile`, `dwg_query_entities`, `dwg_cluster_bands`, DXF export, view capture | NuGet `Bimwright.Dwg.Server` or Windows setup .exe | **Windows + licensed AutoCAD** | Has C# scripting (`dwg_send_code`, Roslyn) = arbitrary code in AutoCAD. Mitigations it documents: `--read-only` mode (31 tools), token-authenticated loopback/named pipe, AutoLISP execution always blocked. |
| [erik-blasko/autocad-mcp](https://github.com/erik-blasko/autocad-mcp) | individual; **"Free to use, closed source"** | registry 1.0.2, 2026-12-06 | 110 tools over AutoCAD COM | `.mcpb` bundle or Claude Code plugin | Windows 10/11, full AutoCAD (not LT) | `run_lisp` escape hatch; adds a folder to AutoCAD `TRUSTEDPATHS`. Closed source. |
| [woodystory/cad-mcp-for-autocad](https://github.com/woodystory/cad-mcp-for-autocad) | individual; Apache-2.0 | registry 1.0.2, 2026-12-15 | 56 tools, managed .NET plug-in; read path and batch-edit path | release installer | Windows + AutoCAD 2025–2027 | States script injection is "a hard red line" (no eval tool claimed). Not inspected further. |
| `com.aecomcps/autocad-mcp`, `com.aecomcps/civil3d-mcp`, `com.aecomcps/rhino-mcp` ([aecomcps.com](https://aecomcps.com/autocad)) | vendor unknown; no repository | registry 2026-11-30 | "Read and edit drawings in AutoCAD 2020–2027 on your PC"; Civil 3D variant reads surfaces, alignments, corridors | **remote** streamable-http URL + a local plug-in | Windows + the Autodesk app | **Not inspected.** A remote server relaying to a local plug-in; publisher identity not established (the name resembles AECOM; I found no evidence of affiliation). Treat as untrusted. |
| `com.aicadapp/aicad` ([aicadapp.com](https://aicadapp.com)) | vendor; no repository | registry 0.221.0, 2026-12-02 | "Open, query and edit DWG drawings" | remote URL with `Authorization` header | account/API key | Uploads drawings to a third party. Not inspected. |
| [LorchZachery/dwg-to-pdf-converter](https://github.com/LorchZachery/dwg-to-pdf-converter) | Lorch Labs LLC; MIT | registry 1.0.0, **2026-12-18** (one day old) | An **Agent Skill** plus a free remote MCP. Scripts `info.py`, `convert.py` (DWG/DXF to PDF/SVG/PNG), `extract.py` (text, block attributes, layers to CSV). Own DWG reader in standard-library Python "written from the Open Design Alliance's public DWG specification"; claims R13–2018 format | upload skill zip, or remote MCP `https://dwg-mcp.lorchlabs.com/mcp` | Python 3.9+, no CAD app | Brand new and unproven. The local skill is offline by its own statement; the remote MCP is not. Useful only as a **viewer** (DWG to PNG for the agent to look at), not as a geometry source. |

**Autodesk official.** Autodesk publishes two servers in [Autodesk/ai-integrations](https://github.com/Autodesk/ai-integrations) (17 commits; licence per folder): **Product Help MCP** (hosted, public, unauthenticated, read-only documentation for 110+ products; registry `com.autodesk.aps.api/product-help-mcp` 1.0.12, 2026-10-27, endpoint `https://api.aps.autodesk.com/knowledge/public/v1/mcp`) and **Fusion local MCP** (registry 1.0.1, 2026-10-29; needs Fusion running). Autodesk's site also lists Revit, Model Data Explorer and Fusion Data servers ([search summary of autodesk.com/solutions/autodesk-ai/autodesk-mcp-servers](https://www.autodesk.com/solutions/autodesk-ai/autodesk-mcp-servers); the page itself returned 403 to me, and the [help page](https://help.autodesk.com/cloudhelp/ENU/ADSKMCP-CommonContent/files/ADSKMCP_CommonContent_about_autodesk_mcp_servers_html.html) names no products). **I found no official Autodesk MCP server for AutoCAD, DWG, Civil 3D or Model Derivative.**

**APS.** [autodesk-platform-services/aps-mcp-server-nodejs](https://github.com/autodesk-platform-services/aps-mcp-server-nodejs) is a code **sample** (last commit 2026-05-07): Node server over APS with Secure Service Accounts; its example prompts are ACC projects and issues. It needs an APS app (client ID and secret), an SSA private key and ACC provisioning. It does not convert DWG to DXF. Not useful here.

### 1.4 GIS (QGIS, GDAL)

| Server | Maintainer, licence | Activity | Notes |
|---|---|---|---|
| [Wayfinder-Foundry/gdal-mcp](https://github.com/Wayfinder-Foundry/gdal-mcp) | Wayfinder Foundry; MIT | PyPI 1.1.3, **2026-02-01** | `uvx --from gdal-mcp gdal --transport stdio`. Tools `raster_info/convert/reproject/stats/query`, `vector_info/convert/reproject/clip/buffer/simplify/query` on Rasterio/pyogrio/Shapely. `GDAL_MCP_WORKSPACES` confines paths; **if unset all paths are allowed**. A "reflection middleware" forces the agent to justify CRS choices. Reads DXF only as flattened OGR features (same loss as GDAL's DXF driver, already in the notes). |
| [mahdin75/gis-mcp](https://github.com/mahdin75/gis-mcp) | individual; MIT | PyPI 0.16.0 "Beta", 2026-11-26; 212 stars | Shapely, PyProj, GeoPandas, Rasterio, PySAL tools incl. `transform_coordinates`, `project_geometry`, `read_file_gpd`. Also **downloads** from GADM, Copernicus, GBIF, OSM, STAC. HTTP mode has upload/download endpoints; authentication not described. |
| [jjsantos01/qgis_mcp](https://github.com/jjsantos01/qgis_mcp) | individual; no licence metadata (per a registry listing) | last commit **2025-10-01** | QGIS plug-in socket + MCP shim. Has `execute_code` ("Run arbitrary Python code in QGIS... be very cautious"). Needs QGIS Desktop running. Stale. |
| [nkarasiak/qgis-mcp](https://github.com/nkarasiak/qgis-mcp) | individual; plug-in GPL-2.0+, server MIT | not dated by me | 102 tools incl. `execute_code`, `execute_sql`. Socket has **no authentication by default** (localhost); optional `QGIS_MCP_TOKEN`. Needs QGIS 3.28+ running. |
| [sinus7722/qgis-mcp](https://github.com/sinus7722/qgis-mcp) | individual; MIT | PyPI/registry 0.2.1, **2026-12-15**, first release | Headless QGIS for cartography (OSM fetch, print layouts). Docker image. Not a survey reader. |

Assessment: none adds anything for reading a survey that `ezdxf` + `pyproj` + `shapely` inside the pipeline do not. A CRS transform is one `pyproj` call. **Skip.**

### 1.5 PDF and spreadsheets

| Server | Maintainer, licence | Activity | Notes |
|---|---|---|---|
| [pymupdf/pymupdf4llm-mcp](https://github.com/pymupdf/pymupdf4llm-mcp) | PyMuPDF org (Artifex); licence field empty on PyPI | PyPI 1.28.0, 2026-07-02 | `uvx pymupdf4llm-mcp@latest stdio`. Converts PDF to Markdown. **Text and tables only**; no vector-path tool. |
| [penny4nonsense/mcp-pymupdf](https://github.com/penny4nonsense/mcp-pymupdf) | individual; MIT | PyPI 0.1.1, 2026-06-22 | `read_pdf`, `get_page`, `get_metadata`. Text only; fetches URLs. |
| [rsp2k/mcp-pdf](https://github.com/rsp2k/mcp-pdf) | individual; MIT | PyPI 2026.9.22 | Search summary says it has `extract_vector_graphics` (export to SVG). **Tool not verified by me.** |
| [microsoft/markitdown](https://github.com/microsoft/markitdown) `markitdown-mcp` | Microsoft; MIT | PyPI 0.0.1a9 (alpha), 2026-12-03 | Any document to Markdown. Text only. |
| [docling-project/docling-mcp](https://github.com/docling-project/docling-mcp) | Docling project; MIT | PyPI/registry 3.5.1, 2026-11-23 | Layout-aware PDF conversion with OCR and table structure. Heavy (model downloads). Best of this group for **scanned tree schedules**, but still text/tables, not linework. |
| [haris-musa/excel-mcp-server](https://github.com/haris-musa/excel-mcp-server) | individual; MIT; 4.4k stars | PyPI 2.5.5, 2026-12-18 | `uvx excel-mcp-server stdio --allow-dir <dir>`; openpyxl, no Excel needed. `--read-only` offers only non-mutating tools (`describe_workbook`, `describe_sheet`, `read_range`, ...). **Without `--allow-dir`, stdio mode accepts any absolute path.** |
| [marekrost/mcp-server-spreadsheet](https://github.com/marekrost/mcp-server-spreadsheet) | individual; MIT | PyPI 0.3.3, 2026-08-11 | xlsx/csv/ods, DuckDB SQL; `MCP_SPREADSHEET_ROOT` confinement. Can write. |
| [melihbirim/csvql](https://github.com/melihbirim/csvql) | individual; licence not checked | registry 3.2.0, 2026-11-30 | "Read-only SQL on CSV files... No writes, no network; --root confines file access." |

Assessment: PDF MCP servers all target **text and tables**. None I verified extracts vector linework with coordinates, which is the hard part of a survey PDF. Spreadsheet servers duplicate `pandas`/`openpyxl`, which the pipeline can call in one line. **Skip all by default.**

### 1.6 Meshes: Blender, IFC, FreeCAD, Rhino

| Server | Maintainer, licence | Activity | Notes |
|---|---|---|---|
| **Blender MCP (official)** | Blender Lab (Blender Foundation). Listed in Claude's directory as "Blender", verified developer tier, "Listed April 2026", "An add-on is required" ([claude.com/connectors/blender](https://claude.com/connectors/blender)). Repository `projects.blender.org/lab/blender_mcp` and docs `lab.blender.org/mcp-server` per that page and third-party write-ups | — | **Primary pages returned 403 to me**, so licence, tool names, and whether it runs headless are **unverified**. Third-party summaries say it needs Blender 5.1+ and gives a natural-language interface to the Python API (i.e. code execution in Blender). |
| [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) (was blender-mcp) | individual; **GPL-3.0-or-later** (PyPI); renamed 2026-09-16 | PyPI `mcp-for-blender` 2.6.7, 2026-12-16 | Add-on socket on port 9876. `execute_blender_code` (arbitrary Python), asset downloads (Poly Haven, Sketchfab), AI generation services, **telemetry** (has `disable_telemetry`), daily PyPI update check. Far more surface than an inspector needs. |
| [ellmos-ai/ellmos-blender-use-mcp](https://github.com/ellmos-ai/ellmos-blender-use-mcp) | community; MIT | registry 0.1.0-alpha.10, 2026-11-13 | Stateless `blender --background` runs, no add-on or socket; FBX-oriented QA. Alpha. Executes generated Python. |
| `@three-ws/blender-mcp` ([nirholas/three.ws](https://github.com/nirholas/three.ws)) | community | registry 0.5.0, 2026-09-30 | "Drive a local Blender headlessly: inspect, convert, render and script 3D files"; `BLENDER_MCP_ALLOW_PYTHON` gate. Not inspected. |
| [flinker-app/ifc-mcp](https://github.com/flinker-app/ifc-mcp) | Flinker; **Apache-2.0** | registry 0.5.0, 2026-12-09; 39 commits | `npx -y ifc-mcp`. IfcOpenShell in **Pyodide**; `run-python` executes in a sandbox (Landlock on Linux; network blocked; private copy of each file; only `.ifc`/`.ifczip` accepted) plus a local viewer. |
| `ifc-mcp` on PyPI ([imants/ifc-mcp](https://github.com/imants/ifc-mcp)) | individual; MIT | PyPI 0.2.12, 2026-11-04 | "MCP server for querying IFC building model files". README not retrieved (404 on HEAD). |
| [JotaDeRodriguez/Bonsai_mcp](https://github.com/JotaDeRodriguez/Bonsai_mcp) | individual | not dated | Fork of blender-mcp with 11 IFC tools; needs Blender 4+ and the Bonsai add-on running; keeps the execute-code tool. |
| [neka-nat/freecad-mcp](https://github.com/neka-nat/freecad-mcp) | individual; MIT | PyPI 0.1.34, 2026-12-14 | Add-on RPC server in a running FreeCAD; runs Python scripts. FreeCAD can open DXF, but this is a modelling bridge. |
| [jingcheng-chen/rhinomcp](https://github.com/jingcheng-chen/rhinomcp) | individual; MIT | PyPI 0.5.2, 2026-12-02 | Needs Rhino running with a plug-in. No official McNeel server found. |

Assessment: for OBJ/DAE/glTF/IFC the evaluator needs numbers (bounds, face counts, watertightness, normals, per-object names), which **`trimesh`** (MIT, 5.2.5, 2026-12-12) and **`ifcopenshell`** (LGPL-3.0-or-later, 0.9.0.post1, 2026-10-15) give without any server. trimesh loads GLB/glTF, STL, PLY, OBJ with no extras, and DAE with `pycollada` + `lxml` + `PIL`; it does not load `.skp` or `.ifc` ([trimesh formats](https://trimesh.org/formats.html)). Blender is useful only for **rendering** views headlessly (`blender --background --python ...`), and note that **Blender 5.0 removed built-in COLLADA import/export** ([devtalk thread](https://devtalk.blender.org/t/moving-collada-i-o-to-legacy-status/34621/79); 4.5 LTS is the last with it), so DAE files should go through trimesh, not Blender 5.x.

### 1.7 SketchUp servers not already covered

| Server | Maintainer, licence | Activity | Notes |
|---|---|---|---|
| [2ez4gcx/sketchup-mcp](https://github.com/2ez4gcx/sketchup-mcp) | Khuong Doan; **MIT** | first public commit 2026-10-10, last 2026-12-08; registry 1.9.0, 2026-12-08 | Node server (`.mcpb` bundle, or `claude mcp add sketchup --scope user -- node .../server/index.mjs`) + Ruby bridge on `127.0.0.1:9876`. **38 tools** in millimetres. Read group: `ping`, `model_info`, `list_tags`, `list_components`, `list_materials`, `selection_info`, `quantity_takeoff`, `interior_takeoff`, `check_model`, `check_design`. Views: `set_view`, `screenshot` (returned as an MCP image, camera restored), `export_png`, `export_file`, `open_model`, `save_model`. Also `run_ruby` (arbitrary Ruby). **Hardening**: per-start access token in a user-only file; `run_ruby` can be removed with `SKETCHUP_MCP_RUN_RUBY=false` or a SketchUp menu toggle; localhost only. Tested on **Windows; macOS untested**; measuring engine tested on SketchUp 2023 for Windows only. Interior-design oriented (rooms, furniture, finish schedules). |
| Trimble SketchUp connector | Trimble; verified developer | listed April 2026; help page updated 2026-08-21 | Unchanged from the notes: **create-only**. "Claude can only create .skp files and cannot edit or render an existing `.skp` file." ([help page](https://help.sketchup.com/en/sketchup-claude-connector)). The directory page gives the endpoint `https://api.sketchup.com/mcp/v1/sketchup/mcp` and lists tools `build_model`, `get_docs`, `save_model` ([claude.com/connectors/sketchup](https://claude.com/connectors/sketchup)), while the help page names `get_docs`, `evaluate_py`, `save_model`. The two pages disagree on one tool name; I did not connect to check. |

No official Trimble Connect MCP server was found (community ones exist; none inspected). Registry search for `trimble`: 0.

Assessment: 2ez4gcx/sketchup-mcp is the first community SketchUp server whose **read** tools (`model_info`, `list_tags`, `check_model`, `quantity_takeoff`, `screenshot`) map onto what an evaluator wants, and it can run with Ruby evaluation off. It is two months old, single-maintainer and Windows-tested only. It does not replace the project-owned typed extension the notes already recommend, but it is the best **opt-in** stopgap for a desktop evaluator until `sketchup/` has its own `report_model_stats` and `capture_view`.

---

## 2. Claude skills

### 2.1 Anthropic skills (already enabled on this account)

[anthropics/skills](https://github.com/anthropics/skills) README (fetched 2026-12-19) says the docx/pdf/pptx/xlsx skills "are also open source (Apache 2.0)"; each `SKILL.md` front matter says `license: Complete terms in LICENSE.txt`. In this session they appear as `anthropic-skills:pdf`, `anthropic-skills:xlsx`, etc. (synced from the claude.ai account).

| Skill | What it actually does | Limit for this framework |
|---|---|---|
| `pdf` ([SKILL.md](https://raw.githubusercontent.com/anthropics/skills/HEAD/skills/pdf/SKILL.md), [REFERENCE.md](https://raw.githubusercontent.com/anthropics/skills/HEAD/skills/pdf/REFERENCE.md)) | Recipes for `pypdf` (merge/split/metadata), **`pdfplumber`** (`extract_text`, `extract_tables`, text with coordinates), `reportlab` (create), `pypdfium2` (render pages to images), `pdftotext`/`pdftoppm`/`pdfimages`/`qpdf` CLIs, `pytesseract` + `pdf2image` for OCR of scans, forms | Good for **tree schedules and survey reports** (text and tables) and for **rendering pages to PNG**. It does **not mention PyMuPDF, `get_drawings`, or vector path extraction**; nothing about recovering linework, scale or layers from a drawing sheet. It will not turn a vector survey PDF into geometry. |
| `xlsx` ([SKILL.md](https://raw.githubusercontent.com/anthropics/skills/HEAD/skills/xlsx/SKILL.md)) | `pandas` (`read_excel`) for bulk data, `openpyxl` for cell-level work, a `recalc.py` LibreOffice step for formulas; covers `.xlsx/.xlsm/.csv/.tsv` and messy headers | Fine for reading BS 5837 schedules and point files ad hoc. Its description says it triggers when "the deliverable must be a spreadsheet file", so it is aimed at producing spreadsheets, not at feeding a pipeline. Reading a point file into the pipeline is plain `pandas` and needs no skill. |
| `docx` | Word documents | Only if a survey report arrives as .docx. |

### 2.2 Public CAD/GIS skills

| Skill source | Licence | What it is | Use here |
|---|---|---|---|
| [LorchZachery/dwg-to-pdf-converter](https://github.com/LorchZachery/dwg-to-pdf-converter) | MIT | DWG/DXF viewer-converter skill, pure Python, no CAD app (see 1.3) | Possible DWG **preview** route on Linux; one day old; unverified fidelity. |
| [chuongmep/bim-skills](https://github.com/chuongmep/bim-skills) | MIT | "140+ AI agent skills for BIM, AEC"; includes `ifc` and (per skills directories) an `autocad` skill with a DXF audit script. `npx skills add chuongmep/bim-skills --skill ifc` or `/plugin marketplace add chuongmep/bim-skills` | Reference material for an IFC or CAD-standards check; individual skills not read by me. |
| [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad) | MIT | Mechanical CAD generation (build123d), renders with Blender, DXF checks only against a laser-cutting service guide. A `dxf` skill listed by aggregators returned 404 at `skills/dxf/SKILL.md` on HEAD | Not relevant (generates parts; does not read surveys). |
| [datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction](https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction) | Skills MIT | `dwg-to-excel`, `ifc-to-excel` etc. built on DDC's own converters | Not inspected; converter binaries are a separate dependency. |
| [isaaccorley/geospatial-skills](https://github.com/isaaccorley/geospatial-skills) | not checked | `gdal` skill = GDAL command-line workflows; others are raster/remote-sensing | Marginal. |
| [znlgis/opengis-skills](https://github.com/znlgis/opengis-skills) | MIT per a directory listing | 56 skills (GIS, CAD, C#), Chinese-language | Not inspected. |
| "architectural-dxf-extraction" in [benchflow-ai/skillsbench](https://github.com/benchflow-ai/skillsbench) | Apache-2.0 | A benchmark task skill, not a maintained tool | Reference only. |
| Directory plugins: **Ifc Skills**, **Architecture & Built Environment Academy** | community | see 1.1 | Not inspected. |

Assessment: **no public skill reads a topographic survey into classified geometry.** The useful move is a small **project skill** (e.g. `.claude/skills/survey-file-reading/SKILL.md`) that records, per file type, the exact commands the agents should run (section 6). That keeps the knowledge in the repository, loads in cloud sessions, and can be preloaded into both subagents with `skills:`.

### 2.3 Current Claude Code syntax (quoted from code.claude.com/docs, fetched 2026-12-19)

**Project skills** ([skills](https://code.claude.com/docs/en/skills)):

> | Project | `.claude/skills/<skill-name>/SKILL.md` | Sessions in this repository. For a project's cloud threads, check which threads load it. Commit it so your team gets it too |

> Every skill needs a `SKILL.md` file with two parts: YAML frontmatter between `---` markers that tells Claude when to use the skill, and markdown content with the instructions Claude follows when the skill runs. The directory name, or the frontmatter `name` when you set one, becomes the command you type

```yaml
---
name: my-skill
description: What this skill does
disable-model-invocation: true
allowed-tools: Read Grep
---
```

> All fields are optional. Only `description` is recommended ... Field names use lowercase words separated by hyphens, except `when_to_use`.

Other fields in the reference table: `when_to_use`, `argument-hint`, `arguments`, `user-invocable`, `disallowed-tools`, `model`, `effort`, `context` (`fork`), `agent`, `background`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`. Security note in the same page: "Claude Code applies a project skill's `allowed-tools` even in a `-p` run in a folder you've never trusted."

Cloud behaviour: personal `~/.claude/skills/` are **not** read in cloud sessions; "For cloud sessions, you can instead commit the skill to the repository's `.claude/skills/`"; skills enabled on the claude.ai account are synced in.

**Project MCP servers** ([mcp](https://code.claude.com/docs/en/mcp)):

> | Local | Current project only | No | `~/.claude.json` |
> | Project | Current project only | Yes, via version control | `.mcp.json` in project root |
> | User | All your projects | No | `~/.claude.json` |

> Local scope is the default.

```bash
claude mcp add [options] <name> -- <command> [args...]
claude mcp add --transport http shared-server --scope project https://example.com/mcp
claude mcp add --env KEY=value --transport stdio myserver -- python server.py --port 8080
claude mcp add-json local-weather '{"type":"stdio","command":"/path/to/weather-cli","args":["--api-key","abc123"],"env":{"CACHE_DIR":"/tmp"}}'
```

`.mcp.json` shape (docs' own examples):

```json
{
  "mcpServers": {
    "shared-server": {
      "type": "http",
      "url": "https://example.com/mcp"
    }
  }
}
```

```json
{
  "mcpServers": {
    "example": {
      "command": "npx",
      "args": ["-y", "<MCP_SERVER_PACKAGE>"]
    }
  }
}
```

> Claude Code reads an entry with no `type` as a stdio server, so a `url` entry without a `type` fails.

A stdio entry may carry `"type": "stdio"`, `"command"`, `"args"`, `"env"`. Types: `stdio`, `http`, `sse`, `ws`. Server names: letters, numbers, hyphens, underscores. Expansion: "`${VAR}`" and "`${VAR:-default}`" in `command`, `args`, `env`, `url`, `headers`; `CLAUDE_PROJECT_DIR` is set in the server's environment, so in `.mcp.json` use `${CLAUDE_PROJECT_DIR:-.}`.

Approval:

> For security reasons, Claude Code prompts for approval in interactive sessions before using project-scoped servers from `.mcp.json` files. To reset those approval choices, run `claude mcp reset-project-choices`.

> In `claude -p` runs, Agent SDK sessions, and cloud sessions outside a project's threads, Claude Code can't show that prompt: it loads project-scoped servers without asking.

> A cloned repository can't approve its own servers: `enableAllProjectMcpServers` or `enabledMcpjsonServers` committed to the project's `.claude/settings.json` is ignored in an untrusted folder, and the server stays at `⏸ Pending approval`

Settings ([settings reference](https://code.claude.com/docs/en/settings-reference)): `"enabledMcpjsonServers": ["memory", "github"]`, `"enableAllProjectMcpServers": true`, `"disabledMcpjsonServers": ["filesystem"]` ("A rejection in any settings file applies, including a project `.claude/settings.json` checked into the repository"). To keep project servers out of a headless run: `disabledMcpjsonServers`, `--setting-sources`, or `--strict-mcp-config`.

Cloud ([cloud environments](https://code.claude.com/docs/en/cloud-environments), [projects](https://code.claude.com/docs/en/claude-projects)): "Your repo's `.mcp.json` MCP servers | Yes, in a session with one repository"; but in a project's cloud threads "MCP servers in `.mcp.json` | Not loaded. Use the connectors on your claude.ai account instead".

Precedence when a name is defined twice: local, project, user, plugin-provided, claude.ai connectors.

**Subagent tool and MCP access** ([sub-agents](https://code.claude.com/docs/en/sub-agents)):

> | `tools` | No | Tools the subagent can use, as a comma-separated string such as `Read, Grep, Bash` or a YAML list. Inherits every tool available to subagents if omitted. ... |
> | `disallowedTools` | No | Tools to deny, removed from inherited or specified list. Same format as `tools`. ... |
> | `mcpServers` | No | MCP servers to add to any that this subagent inherits. Each entry is the name of an already-configured server, such as `"slack"`, or an inline definition with the server name as key and a full MCP server config as value. Ignored for plugin subagents |
> | `skills` | No | Skills to preload into the subagent's context at startup. ... |

> | Give the subagent every tool from one server | `tools` | `mcp__github__*` |
> | Withhold one server's tools | `disallowedTools` | `mcp__github` or `mcp__github__*` |
> | Withhold every MCP tool from any server | `disallowedTools` | `mcp__*` |

```yaml
---
name: browser-tester
description: Tests features in a real browser using Playwright
mcpServers:
  # Inline definition: scoped to this subagent only
  - playwright:
      type: stdio
      command: npx
      args: ["-y", "@playwright/mcp@latest"]
  # Reference by name: reuses an already-configured server
  - github
---
```

> Inline definitions use the same schema as `.mcp.json` server entries, keyed by the server name, and support the `stdio`, `http`, `sse`, and `ws` types.

> To keep an MCP server out of the main conversation entirely and avoid its tool descriptions consuming context there, define it inline here rather than in `.mcp.json`.

> Claude Code loads an inline MCP server from an agent file in your project's `.claude/agents/` directory ... only after you trust the folder the agent file came from.

Tool naming ([permissions](https://code.claude.com/docs/en/permissions)): "To match every tool from an MCP server, write `mcp__<server>__*`. To match one tool, write its full name, `mcp__<server>__<tool>`." Plugin servers: `mcp__plugin_<plugin-name>_<server-name>__<tool-name>`. Connectors: `mcp__claude_ai_<server>__<tool>`. Multi-word subagent fields are camelCase (`disallowedTools`, `mcpServers`); "Claude Code ignores a field it doesn't recognize without reporting an error."

**Consequences for this repository's agent files** (both currently set `tools: Read, Grep, Glob, Bash, Write[, Edit]`):

- With an explicit `tools:` list, a subagent gets **no MCP tools** unless they are listed, e.g. `tools: Read, Grep, Glob, Bash, Write, mcp__sketchup__model_info`. Listing single tools (not `mcp__sketchup__*`) is how to grant read tools while withholding an eval tool.
- With an explicit `tools:` list that omits `Skill`, the subagent **cannot invoke skills** ("To prevent a subagent from invoking skills entirely, omit `Skill` from the `tools` list"). To give the builder and evaluator the file-reading instructions, either add `Skill` to `tools` or preload with `skills: [survey-file-reading]`.
- The evaluator can be given a server the builder never sees by defining it inline under the evaluator's `mcpServers:`.

---

## 3. Claude's native file reading

From the [tools reference, "Read tool behavior"](https://code.claude.com/docs/en/tools-reference) (fetched 2026-12-19):

| Type | Behaviour | Limit |
|---|---|---|
| Images | "PNG, JPEG, GIF, and WebP files are returned as visual content" | "Claude Code resizes and recompresses large images to fit the model's image size limits before sending them, so Claude may see a downscaled version". Refuses files over 128 MB. Docs' own fallback: "crop the region you care about, such as with ImageMagick via Bash, and then read the crop." |
| PDF | "Claude reads short `.pdf` files whole. For PDFs longer than 10 pages, it reads in ranges with a `pages` parameter, such as `"1-5"`, up to 20 pages at a time." | "Page-range reads render pages with `pdftoppm` from poppler-utils"; without it "a page-range read fails with `pdftoppm is not installed`". |
| Notebooks | `.ipynb` cells with outputs | 256 KB of cells or the token limit |
| Text (DXF ASCII, CSV, LandXML, OBJ, DAE, glTF JSON, IFC STEP text) | read with line numbers | Token limit per call (`CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS`), paging with `offset`/`limit`, `allow_large: true` from v2.1.296 |
| Binary | "Read refuses a file whose extension it treats as binary, such as `.xlsx`, `.parquet`, `.heic`, or `.zip`. ... the error suggests a skill for that file type if one is available, or else a shell command or script that reads the format." | `.dwg`, `.skp`, `.glb` are not named in the docs; they are binary and have no native reader. **Not tested by me.** |

Resolution limits behind the image and PDF paths ([vision docs](https://platform.claude.com/docs/en/build-with-claude/vision), fetched 2026-12-19): maximum 8000x8000 px per image; images are downscaled to a "Max long edge" of **2,576 px** (4,784 visual tokens) on "Claude 4.7 and later models", 1,568 px on others. Stated limitations: "Claude's coordinate and localization outputs are approximate", and "Claude can give approximate counts of objects in an image but might not always be precisely accurate, especially with large numbers of small objects." PDF support "relies on Claude's vision capabilities" with "600 [pages] (100 when the request's context window is under 1M tokens)" and 128 MB per request ([pdf support](https://platform.claude.com/docs/en/build-with-claude/pdf-support)).

What this means for survey sheets (my arithmetic, not a sourced claim): an A1 sheet is 841 mm on its long edge, so a whole-page view at 2,576 px is about 3 px per mm, roughly 78 dpi. Spot-level text plotted 1.8 mm high is about 5 px tall, which is not reliably legible; A0 is worse (about 55 dpi). A whole-sheet read is therefore good for layout, title block, legend location and gross checks only.

**Right fallback, in order:**

1. **Ask what kind of PDF it is** with code, not by looking: count vector paths and embedded images per page (`pdfplumber` exposes `.lines`, `.rects`, `.curves`, `.images`, `.chars`; PyMuPDF `page.get_drawings()` / `get_images()`).
2. **Vector PDF**: extract linework and text with coordinates in code (PyMuPDF `get_drawings()` as in the notes, or `pdfplumber` objects). The agent reads the resulting JSON summary, not the page.
3. **To look at a region**: render tiles at a real resolution and Read each tile, e.g. `pdftoppm -r 200 -x X -y Y -W 2400 -H 2400 -png sheet.pdf tile` (poppler-utils is present in this container) or `pypdfium2` `page.render(scale=...)` then crop with PIL. Keep each tile under about 2,500 px so it is not downscaled.
4. **Scanned PDF / scanned sheet image**: OCR as an aid (`ocrmypdf` MPL-2.0, or `pytesseract`; neither `tesseract` nor these packages are installed here), but as the notes already conclude, treat it as tracing input for a person, not as an automated source.
5. **Text PDFs** (tree schedules, reports): Read directly, or `pdfplumber.extract_tables()` when rows must be exact.

Licence note that is new relative to the notes: **PyMuPDF is "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License"** (PyPI metadata, version 2.3, 2026-12-18). `pdfplumber` (MIT, 0.11.11) and `pypdfium2` (BSD-3-Clause/Apache-2.0, 5.15.2) are permissive and are already installed here; PyMuPDF is not.

---

## 4. Reading `.skp` without desktop SketchUp

| Route | Status | Evidence |
|---|---|---|
| SketchUp C SDK | Windows and macOS binaries only. No Linux build; requested since 2017, no staff reply in the thread | Notes section 4; [forum thread](https://forums.sketchup.com/t/linux-version-of-the-sketchup-c-sdk/37842) (posts Jan–Apr 2017; only workaround offered is a Windows VM) |
| Blender SketchUp importer ([RedHaloStudio/Sketchup_Importer](https://github.com/RedHaloStudio/Sketchup_Importer), pyslapi) | Wraps the C SDK. README: "**Linux Support**: Not available due to limitations in the SketchUp SDK which doesn't provide Linux libraries." Files up to 2025.1, Blender 4.x | README; last commit 2026-01-26 |
| Trimble SketchUp connector | Cannot open an existing `.skp` (section 1.7) | [help page](https://help.sketchup.com/en/sketchup-claude-connector), updated 2026-08-21 |
| Trimble Connect / 3D Warehouse API | No documented `.skp` conversion endpoint found | one web search, 2026-12-19; **not verified against Trimble's developer docs** |
| **OpenSkp** ([iamahsanmehmood/openskp](https://github.com/iamahsanmehmood/openskp), [PyPI](https://pypi.org/project/openskp/)) | **Works on Linux by design**: pure reverse-engineered parser, MIT, Python >=3.10, v**1.11.0 released 2026-12-16** (15 releases since 2026-06-18), 1,139 commits, 233 stars, 20 open issues. "not affiliated with or endorsed by Trimble" | README, PyPI, repo page |
| **skppy** ([dantedex/skppy](https://github.com/dantedex/skppy), [PyPI](https://pypi.org/project/skppy/)) | Second independent pure-Python reader, MIT, Python >=3.11, v0.10.0 (2026-08-23, 3 releases). Reads ZIP/VFF (2021+) and older CArchive files; README concedes "semantic coverage still varies by class and version"; a Blender Artists post says it was AI-assisted | README, PyPI |

What OpenSkp claims that matters to an evaluator (README and [LANGUAGE_PARITY.md](https://github.com/iamahsanmehmood/openskp/blob/main/docs/LANGUAGE_PARITY.md), fetched 2026-12-19):

- Reads SketchUp 2021+ files (header `{21.*}`–`{27.*}`, test fixtures include `definition_attribute_dictionaries_2026.skp` and `text_labels_2027.skp`) and classic files from SketchUp 3 to 2020.
- Reads geometry, materials, components, groups, **tags**, scenes, and **attribute dictionaries** on instances, faces, definitions and the model, with all nine value types. That covers the `survey_source` dictionary the builder writes, if it is attached to instances/definitions.
- Python CLI: `openskp info [--health] [--json] file.skp` (solids, open/stray/non-manifold edges, unused definitions/materials/tags, broken references), `openskp quantities model.skp --by tag --output q.csv` (face areas, solid volumes, instance counts per tag/component/material), `openskp diff a.skp b.skp`, `openskp convert model.skp out.glb` (also OBJ, STL, PLY, DAE, DXF 3D, IFC4, JSON).
- Its real-file evidence is one 5 MB, 146-definition project saved in 15 versions, plus synthetic and SDK-written fixtures.

**Realistic position for Linux:**

- There is still **no official** way to read a `.skp` on Linux. CLAUDE.md's rule ("Anything that needs a `.skp` file built or audited cannot run in a Linux container") stays correct for anything the evaluator must be able to stand behind.
- OpenSkp makes an **unofficial, independent second reading** possible on Linux: tag list, instance counts per tag, names, attribute dictionaries, bounds, solid/manifold checks, and a GLB for mesh metrics and rendering. Because it is a different codebase from the builder's extension, agreement between the two is real evidence; disagreement is a flag.
- It should not be the sole basis for a `pass` until it has been calibrated: build one fixture model in desktop SketchUp, dump the same facts from the Ruby API, and compare with `openskp info --json` / `quantities`. Whether OpenSkp evidence counts as `pass`, `provisional` or `unknown` is a decision for `specs/evaluator-spec.md`, not for a tool.
- The dependable Linux path remains **sidecar artefacts produced on the desktop**: at save time the SketchUp extension writes a model report (JSON), exported mesh (glTF/DAE) and rendered views (PNG) next to `model.skp`, and the Linux evaluator reads those with trimesh and the Read tool. The spec then has to say that sidecars generated by builder-side code are claims unless the evaluator's own script produced them.

---

## 5. Recommendation

Two principles drive the table. (1) Geometry and measurements come from code the repository owns, so an agent "reads" a survey by running a pipeline command and reading its JSON, not by calling a third-party MCP tool whose output shape nobody here controls. (2) Per the Claude Code docs, a committed `.mcp.json` is loaded **without an approval prompt** in `claude -p`, Agent SDK and single-repository cloud sessions, so every entry in it is code that runs on other people's machines and in cloud containers on clone.

### 5.1 DXF

| | (a) Cloud Linux | (b) Windows/macOS desktop |
|---|---|---|
| Best route | `pipeline/` CLI on ezdxf; `ezdxf info` / `ezdxf audit` for a first look; `ezdxf draw -o preview.png` (needs matplotlib) then Read tiles of the PNG | Same. AutoCAD is not needed for DXF. |
| Default | **Yes**: ezdxf (MIT). Add matplotlib as an optional extra for previews. | same |
| Opt-in | none recommended | none recommended |
| Why not MCP | OmniZenRaj/dxf-mcp and Codemod3/cad-mcp are days old and expose less than the pipeline. | |

### 5.2 DWG

| | (a) Cloud Linux | (b) Windows/macOS desktop |
|---|---|---|
| Best route | Ask for DXF. Otherwise ODA File Converter through `ezdxf.addons.odafc` (as in the notes), else LibreDWG `dwg2dxf` | If AutoCAD is installed: the user runs `DXFOUT` (or `SAVEAS` DXF). Otherwise ODA File Converter. |
| Default | Conversion code path in the pipeline that **detects** a converter and stops with a clear message if none is present. No converter bundled. | same |
| Opt-in | ODA File Converter (user installs; redistribution terms per the notes). LibreDWG (GPL-3.0, beta). `dwg-mcp-server` (GPL-3.0, LibreDWG, read-only, root-confined, downloads a binary on first run) for **inspecting** a DWG before conversion. LorchZachery skill for a PNG **preview** only. | `bimwright/dwg-mcp` in `--read-only` mode (Apache-2.0) if the user wants the agent to query the drawing in their own AutoCAD. |
| Avoid | remote DWG services (`aicadapp`, `aecomcps`, the remote variant of `drawing-mcp-server`): they upload client drawings to unknown operators | `erik-blasko/autocad-mcp` (closed source, `run_lisp`); `aecomcps` (remote relay, unidentified publisher) |

### 5.3 PDF (survey drawings, tree schedules, reports)

| | (a) Cloud Linux | (b) Desktop |
|---|---|---|
| Text/tables | Read tool (10 pages whole, 20 per ranged call); `pdfplumber.extract_tables()` when rows must be exact; the `pdf` skill documents both | same |
| Vector drawing | Classify vector vs raster in code; extract paths and text with coordinates in the pipeline (`pdfplumber` objects, or PyMuPDF `get_drawings()`); render tiles with `pdftoppm -r 200 -x -y -W -H` and Read them for visual checks | same |
| Scanned | Tile and Read for a human-assisted trace; OCR (`ocrmypdf`/`tesseract`) only to find labels. Report as degraded input. | same |
| Default | **Yes**: Read tool, poppler-utils (required for ranged PDF reads; add to environment setup), `pdfplumber` (MIT), `pypdfium2` (BSD/Apache). | same |
| Opt-in | **PyMuPDF** (AGPL-3.0 or commercial: a licence decision for a shared template). `tesseract`/`ocrmypdf`. `docling-mcp` for hard scanned schedules. | same |
| Why not MCP | Every PDF MCP server verified is text/table only. | |

### 5.4 CSV / XLSX

| | (a) Cloud Linux | (b) Desktop |
|---|---|---|
| Best route | `pandas` / `openpyxl` in the pipeline; Read tool for a small CSV; the `xlsx` skill for ad hoc inspection (Read refuses `.xlsx`) | same |
| Default | **Yes**: pandas, openpyxl (MIT/BSD). | same |
| Opt-in | `excel-mcp-server --read-only --allow-dir <jobs dir>` only if someone wants cell-level browsing; never without `--allow-dir`. | same |

### 5.5 LandXML and other surveyor exports

| | (a) Cloud Linux | (b) Desktop |
|---|---|---|
| Best route | A small reader in the pipeline on `lxml` (BSD-3-Clause) for `CgPoints`, `Surfaces/Surface/Definition` (`Pnts`, `Faces`), `PlanFeatures`. LandXML 1.2 is plain XML; the Read tool can open a small file directly. | Same; if the user has Civil 3D they can also re-export DXF with 3D polylines. |
| Default | **Yes**: lxml. | same |
| Opt-in | none | `com.aecomcps/civil3d-mcp` exists but is uninspected and remote; not recommended |
| Not recommended | `@mrfentmen/landxml-mcp` (one of dozens of format servers published in bulk from one "awesome-servers" repository on 2026-11-13; not inspected). No maintained LandXML package found on PyPI (`landxml`, `pylandxml`: 404). | |

### 5.6 SKP, and exported OBJ / DAE / glTF / IFC

| | (a) Cloud Linux | (b) Desktop with SketchUp |
|---|---|---|
| SKP, authoritative | **Not possible.** Report `unknown`, as the evaluator definition already requires. | The project's own extension with typed read tools (`report_model_stats`, `capture_view`) run by the evaluator's own script; arbitrary Ruby off. |
| SKP, advisory | **OpenSkp** (`openskp info --health --json`, `openskp quantities --by tag`, `openskp convert model.skp model.glb`), cross-checked against desktop-generated sidecars | OpenSkp as an independent cross-check of the extension's report |
| Meshes | `trimesh` for GLB/glTF/OBJ/STL/PLY; add `pycollada` for DAE; `ifcopenshell` for IFC. Emit a JSON metrics file; agent reads the JSON. | same |
| Rendered views | If Blender is installed: `blender --background --python render.py` on the glTF (use 4.5 LTS if DAE import is needed; 5.x dropped COLLADA). Otherwise an offscreen trimesh/pyrender render (not verified here). | SketchUp's own `capture_view`, or the 2ez4gcx `screenshot` tool |
| Default | **Yes**: trimesh (MIT), pycollada (BSD). ifcopenshell (LGPL) only if IFC is actually exported. | **Yes**: project extension. |
| Opt-in | **OpenSkp** (MIT; safe to install, but unofficial and reverse-engineered, so opt-in until calibrated on a fixture and until the spec says how its evidence counts). skppy as a third reading. Blender (GPL app, not bundled). `flinker-app/ifc-mcp` (sandboxed; only if IFC browsing is wanted). | `2ez4gcx/sketchup-mcp` with `SKETCHUP_MCP_RUN_RUBY=false`, granting the evaluator only named read tools (e.g. `mcp__sketchup__model_info`, `mcp__sketchup__list_tags`, `mcp__sketchup__check_model`, `mcp__sketchup__screenshot`). Blender official MCP / mcp-for-blender: not needed; both execute Python in Blender. |
| Avoid | Blender SKP importers (need the C SDK; no Linux) | Any SketchUp MCP with Ruby evaluation left on (conflicts with CLAUDE.md) |

### 5.7 Images (rendered views, scanned sheets)

| | (a) Cloud Linux | (b) Desktop |
|---|---|---|
| Best route | Read tool on PNG/JPEG. Render views at no more than about 2,500 px on the long edge so nothing is downscaled; for sheets, crop tiles with PIL/ImageMagick and Read each tile. Use images for gross checks and for choosing which code check to run, never for dimensions or counts. | same |
| Default | **Yes**: built in. Pillow already present. | same |
| Opt-in | none | Claude's computer-use or browser tools are not needed for this |

### 5.8 Safe by default versus opt-in, in one place

**Safe to enable by default in the shared repository**

- A project skill under `.claude/skills/` that tells both agents which command reads which file type, preloaded with `skills:` in the two agent files. Instructions only; no third-party code.
- Permissive Python libraries declared in `pipeline/pyproject.toml`: ezdxf, pdfplumber, pypdfium2, pandas, openpyxl, lxml, trimesh, pycollada.
- poppler-utils in the environment setup (the Read tool's ranged PDF reads depend on `pdftoppm`).
- **No third-party server in `.mcp.json`.** Reasons: it auto-loads without a prompt in headless and single-repository cloud sessions; `npx -y`/`uvx` entries fetch unpinned code at start; the candidates are weeks old or single-maintainer; cloud project threads do not load `.mcp.json` at all, so nothing can depend on it; and every default route above already works through Bash and the Read tool.

**Optional, user must opt in** (document under `docs/`, ideally with a non-loaded example file such as `.mcp.example.json`, added by the user with `claude mcp add --scope local`)

| Item | Why opt-in |
|---|---|
| OpenSkp, skppy | Unofficial reverse-engineered readers; accuracy unproven for this project's models; evidential weight is a spec decision |
| PyMuPDF | AGPL-3.0 or commercial licence |
| ODA File Converter | Proprietary; user must download; redistribution limits |
| LibreDWG, dwg-mcp-server | GPL-3.0; beta coverage; binary download on first run |
| bimwright/dwg-mcp (read-only) | Needs Windows + licensed AutoCAD; has a code-execution toolset outside read-only mode |
| 2ez4gcx/sketchup-mcp, zinin/sketchup-mcp2, supex | Desktop SketchUp required; Ruby evaluation must be switched off; young projects |
| Blender, Blender MCP servers, QGIS MCP servers, FreeCAD/Rhino MCP | Desktop apps; all expose arbitrary Python |
| Trimble SketchUp connector | Trimble ID; create-only; cloud; 30-model free limit |
| Autodesk Product Help MCP | Harmless (public, read-only docs) but remote and off-topic |
| docling-mcp, excel-mcp-server, gdal-mcp, gis-mcp | Redundant with libraries; some default to unrestricted paths or network downloads |
| tesseract / ocrmypdf | System dependency; only for scanned input |

---

## 6. Things I could not verify

1. **`SearchMcpRegistry`, `ListConnectors`, `SuggestConnectors`** were not available in this session, so I could not list connectors on the account or search Anthropic's connector directory programmatically. I used the public MCP Registry API and two `claude.com/connectors/*` pages instead.
2. **Official Blender MCP server**: `blender.org/lab/mcp-server`, `lab.blender.org/mcp-server` and `projects.blender.org/lab/blender_mcp` all returned 403. Licence, tool names, required Blender version (third parties say 5.1+) and headless capability are unverified.
3. **Autodesk's MCP server list page** returned 403. That no AutoCAD/DWG server exists is inferred from the registry (3 hits), the `Autodesk/ai-integrations` repository (two integrations) and a search summary, not from the page itself.
4. **Last-commit dates** were fetched only for: Codemod3/cad-mcp, OmniZenRaj/dxf-mcp, dimitrovakulenko/dwg-mcp-server, autodesk-platform-services/aps-mcp-server-nodejs, RedHaloStudio/Sketchup_Importer, jjsantos01/qgis_mcp, 2ez4gcx/sketchup-mcp. For all others the date is a PyPI upload or registry `updatedAt`. Licences of puran-water/autocad-mcp, melihbirim/csvql, isaaccorley/geospatial-skills, nkarasiak's commit date, and JotaDeRodriguez/Bonsai_mcp's licence and date were not checked.
5. **Not inspected beyond the registry entry**: `net.dmytro-prototypes/drawing-mcp-server`, `com.aecomcps/*`, `com.aicadapp/aicad`, `@three-ws/blender-mcp`, `io.github.j03rul4nd/ifc-viewer-mcp`, `io.github.blwfish/freecad-mcp`, `imants/ifc-mcp` (README 404), `rsp2k/mcp-pdf` (`extract_vector_graphics` claimed by a search summary only), `@mrfentmen/landxml-mcp`, `@mrfentmen/collada-mcp`, community Trimble Connect servers, and the contents of every Anthropic-directory plugin named in 1.1.
6. **No server was installed or run.** All tool lists, sandboxing, path-confinement and "no network" statements are the projects' own.
7. **OpenSkp and skppy accuracy** on models like this project's (terrain TIN of tens of thousands of faces, nested groups, tags, `survey_source` attribute dictionaries on groups, SketchUp 2026/2027 saves) is untested. OpenSkp's own real-file evidence is one project. Whether dictionaries attached to **groups** (as opposed to component instances and definitions) are surfaced was not confirmed.
8. **Read tool on `.dwg`, `.skp`, `.glb`**: the docs name `.xlsx`, `.parquet`, `.heic`, `.zip` as refused binary extensions; behaviour for these three was not tested.
9. **Subagent `tools:` plus inline `mcpServers:`**: the docs do not say whether tools from an inline server must also be listed when `tools:` is an explicit allowlist. I assume they must (the allowlist is described as restricting the pool); test before relying on it.
10. **Preloading a claude.ai-synced skill by name** (`skills: [pdf]` or `anthropic-skills:pdf`) in a project subagent: not documented on the pages read; a project-owned skill avoids the question.
11. **Trimble Connect or 3D Warehouse `.skp` conversion endpoints**: one web search found none; Trimble's developer documentation was not read.
12. **The Trimble connector's tool names**: directory page says `build_model`, `get_docs`, `save_model`; help page says `get_docs`, `evaluate_py`, `save_model`. Not resolved.
13. **GDAL LandXML driver**: a search found no such driver in the driver lists; I did not read the full GDAL vector driver index.
14. **Headless rendering of glTF without Blender** (trimesh/pyrender offscreen in a container without a GPU) was not researched.
15. **`ezdxf draw` output quality** on real survey drawings (text, hatches, large coordinates) was not tested; matplotlib is not installed here.
16. The whole-sheet legibility estimate in section 3 is my arithmetic from the documented 2,576 px limit, not a measured result.
