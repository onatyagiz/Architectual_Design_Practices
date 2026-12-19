"""Describe any file an agent meets in a job, as JSON.

One entry point so an agent never has to guess how to open a survey
drawing, a schedule, a PDF sheet, a mesh or a model. Each reader reports
facts about the file; none of them is a measurement of a built model.
Optional libraries are imported only when their file type is asked for.
"""

from __future__ import annotations

import csv
import math
import xml.etree.ElementTree as ET
from pathlib import Path

MESH_TYPES = {".obj", ".dae", ".glb", ".gltf", ".stl", ".ply"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff"}
# Longest edge an image keeps when an agent looks at it; larger images are
# downscaled first, which makes small text on a drawing unreadable.
VIEW_LIMIT_PX = 2400


def _need(module: str, extra: str):
    try:
        return __import__(module)
    except ImportError as exc:
        raise RuntimeError(f"reading this file needs '{module}': pip install -e 'pipeline[{extra}]'") from exc


def describe_pdf(path: Path) -> dict:
    pdfplumber = _need("pdfplumber", "read")
    pages = []
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            vectors = len(page.lines) + len(page.curves) + len(page.rects)
            chars, images = len(page.chars), len(page.images)
            if vectors > 50:
                kind = "vector drawing"
            elif images and chars < 50:
                kind = "scanned image"
            elif chars:
                kind = "text"
            else:
                kind = "empty or unknown"
            width_mm, height_mm = page.width / 72 * 25.4, page.height / 72 * 25.4
            long_edge_mm = max(width_mm, height_mm)
            pages.append({
                "page": number,
                "size_mm": [round(width_mm), round(height_mm)],
                "kind": kind,
                "vector_paths": vectors, "characters": chars, "images": images,
                "whole_page_view_dpi": round(VIEW_LIMIT_PX / (long_edge_mm / 25.4)),
            })
    return {
        "type": "pdf", "pages": pages,
        "how_to_read": {
            "text": "Read the file directly, or use pdfplumber extract_tables() when rows must be exact.",
            "vector drawing": "Not a build input in this version. To look at detail, run "
                              "'survey2scene tiles <file> --page N' and Read the tiles; a whole sheet "
                              "is shown at whole_page_view_dpi, too coarse for levels.",
            "scanned image": "Degraded input: tile it and trace by hand with the user. Do not read "
                             "levels from it automatically.",
        },
    }


def describe_table(path: Path) -> dict:
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.reader(fh))
        sheets = {"csv": rows}
    else:
        openpyxl = _need("openpyxl", "read")
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheets = {ws.title: [[c for c in row] for row in ws.iter_rows(values_only=True)] for ws in book}
    out = {"type": "table", "sheets": {}}
    for name, rows in sheets.items():
        rows = [r for r in rows if any(c not in (None, "") for c in r)]
        out["sheets"][name] = {
            "rows": max(0, len(rows) - 1),
            "columns": [str(c) for c in rows[0]] if rows else [],
            "first_rows": [[None if c is None else str(c) for c in r] for r in rows[1:4]],
        }
    out["tree_schedule_columns"] = (
        "tree (or tree_no, number, no, ref, id), height_m, crown_diameter_m or crown_n_m crown_e_m "
        "crown_s_m crown_w_m, stem_diameter_mm or stem_diameter_m"
    )
    return out


def describe_mesh(path: Path) -> dict:
    trimesh = _need("trimesh", "read")
    scene = trimesh.load(path, force="scene")
    objects = []
    for name, geom in sorted(scene.geometry.items()):
        if not hasattr(geom, "faces"):
            continue
        objects.append({
            "name": name, "vertices": int(len(geom.vertices)), "faces": int(len(geom.faces)),
            "watertight": bool(geom.is_watertight), "winding_consistent": bool(geom.is_winding_consistent),
            "bounds": [[round(float(v), 4) for v in row] for row in geom.bounds],
        })
    return {"type": "mesh", "objects": objects,
            "totals": {"objects": len(objects), "faces": sum(o["faces"] for o in objects)},
            "note": "Units are whatever the exporter wrote; the file does not state them."}


def describe_landxml(path: Path) -> dict | None:
    root = ET.parse(path).getroot()
    if not root.tag.endswith("LandXML"):
        return None
    ns = root.tag[: root.tag.index("}") + 1] if root.tag.startswith("{") else ""
    surfaces = []
    for s in root.iter(f"{ns}Surface"):
        surfaces.append({"name": s.get("name"), "points": len(list(s.iter(f"{ns}P"))),
                         "faces": len(list(s.iter(f"{ns}F")))})
    units = next(iter(root.iter(f"{ns}Metric")), None)
    return {
        "type": "landxml", "version": root.get("version"),
        "linear_unit": None if units is None else units.get("linearUnit"),
        "cg_points": len(list(root.iter(f"{ns}CgPoint"))),
        "surfaces": surfaces,
        "note": "Not a build input in this version. Ask for DXF, or convert the surface to DXF 3D faces.",
    }


def describe_image(path: Path) -> dict:
    Image = _need("PIL.Image", "read").Image
    with Image.open(path) as im:
        w, h = im.size
    tiles = math.ceil(w / VIEW_LIMIT_PX) * math.ceil(h / VIEW_LIMIT_PX)
    return {"type": "image", "size_px": [w, h],
            "downscaled_when_read_whole": max(w, h) > VIEW_LIMIT_PX,
            "how_to_read": "Read it directly for an overview. For detail run 'survey2scene tiles <file>' "
                           f"({tiles} tile(s)) and Read each tile. Never take dimensions or counts from an image."}


def describe(path: Path) -> dict:
    suffix = path.suffix.lower()
    base = {"file": str(path), "bytes": path.stat().st_size}
    if suffix == ".skp":
        return base | {
            "type": "sketchup model",
            "readable_here": False,
            "how_to_read": "A .skp file can only be measured in desktop SketchUp through the project "
                           "extension. Without it, report the criterion as unknown; do not infer the "
                           "model from the scene file.",
        }
    if suffix == ".pdf":
        return base | describe_pdf(path)
    if suffix in (".csv", ".xlsx", ".xlsm"):
        return base | describe_table(path)
    if suffix in MESH_TYPES:
        return base | describe_mesh(path)
    if suffix in IMAGE_TYPES:
        return base | describe_image(path)
    if suffix == ".xml":
        found = describe_landxml(path)
        if found:
            return base | found
    return base | {"type": "unknown", "how_to_read": "No reader for this file type. Ask the user what it is."}


def tiles(path: Path, out_dir: Path, page: int = 1, dpi: int = 200) -> list[Path]:
    """Cut a PDF page or an image into tiles an agent can read at full detail."""
    Image = _need("PIL.Image", "read").Image
    if path.suffix.lower() == ".pdf":
        pdfium = _need("pypdfium2", "read")
        doc = pdfium.PdfDocument(str(path))
        image = doc[page - 1].render(scale=dpi / 72).to_pil()
        stem = f"{path.stem}-p{page}"
    else:
        image = Image.open(path).convert("RGB")
        stem = path.stem
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = image.size
    cols, rows = math.ceil(w / VIEW_LIMIT_PX), math.ceil(h / VIEW_LIMIT_PX)
    written = []
    for r in range(rows):
        for c in range(cols):
            box = (c * w // cols, r * h // rows, (c + 1) * w // cols, (r + 1) * h // rows)
            target = out_dir / f"{stem}-r{r + 1}c{c + 1}.png"
            image.crop(box).save(target)
            written.append(target)
    return written
