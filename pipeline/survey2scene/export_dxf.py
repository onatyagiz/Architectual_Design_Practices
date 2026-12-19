"""Write a scene file as a 3D drawing for ZWCAD or AutoCAD (stage 1 output).

The drawing is in the survey's own units and coordinates, so it lies exactly
over the 2D survey it came from. Everything goes on layers named `3D-...`:

- the terrain as one 3DFACE per triangle;
- walls, fences and hedges as upright faces along their line, the top a
  fixed height above the ground. A height taken from a contract default is
  not a surveyed height, so those go on a layer ending `-ASSUMED-HEIGHT`;
- a building as its outline at the surveyed levels and a flat face inside it
  at the lowest of them. No building solid is made;
- paths, steps, banks and everything on a draped layer as 3D polylines and
  points lying on the terrain;
- levels surveyed on top of a feature (wall copings) as points at their level.

Only simple entities are used (3DFACE, 3D POLYLINE, POINT), which ZWCAD,
AutoCAD and SketchUp's DWG and DXF import all read.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import ezdxf
import shapely

from .intake import UNIT_FACTORS

INSUNITS = {"in": 1, "ft": 2, "mm": 4, "cm": 5, "m": 6}
UPRIGHT = {"wall": "3D-WALL", "retaining_wall": "3D-WALL", "fence": "3D-FENCE", "hedge": "3D-HEDGE"}
COLOURS = {"3D-TERRAIN": 8, "3D-TERRAIN-INTERPOLATED": 150, "3D-WALL": 1, "3D-FENCE": 30, "3D-HEDGE": 3, "3D-BUILDING-OUTLINE": 5,
           "3D-BUILDING-GROUND": 4, "3D-PAVING": 6, "3D-ROAD": 6, "3D-STEP": 2, "3D-BANK": 2,
           "3D-TOP-LEVELS": 1}


def _layer_name(text: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in text).upper()


def _triangles(polygon: shapely.Polygon) -> list:
    """Triangles filling a plan polygon."""
    if hasattr(shapely, "constrained_delaunay_triangles"):
        try:
            return list(shapely.constrained_delaunay_triangles(polygon).geoms)
        except Exception:   # an older GEOS without the constrained triangulator
            pass
    return [t for t in shapely.delaunay_triangles(polygon).geoms if polygon.contains(t.representative_point())]


def export(scene_path: Path, out_path: Path, units: str | None = None) -> dict:
    """Write `scene_path` as a DXF at `out_path`. Returns counts per layer."""
    scene = json.loads(scene_path.read_text())
    units = units or scene["source"]["drawing_units"]
    k = 1.0 / UNIT_FACTORS[units]
    ox, oy, oz = scene["origin_offset"]

    def P(p, lift: float = 0.0):
        return ((p[0] + ox) * k, (p[1] + oy) * k, (p[2] + oz + lift) * k)

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = INSUNITS[units]
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    counts: Counter = Counter()

    def on(layer: str) -> dict:
        if layer not in doc.layers:
            base = layer.replace("-ASSUMED-HEIGHT", "")
            doc.layers.add(layer, color=COLOURS.get(base, 7))
        counts[layer] += 1
        return {"layer": layer}

    # terrain
    # ground interpolated across a gap in the survey goes on a layer of its own
    vertices = scene["terrain"]["vertices"]
    guessed = set(scene["terrain"].get("interpolated_triangles", []))
    for i, (a, b, c) in enumerate(scene["terrain"]["triangles"]):
        layer = "3D-TERRAIN-INTERPOLATED" if i in guessed else "3D-TERRAIN"
        msp.add_3dface([P(vertices[a]), P(vertices[b]), P(vertices[c])], dxfattribs=on(layer))

    for f in scene["features"]:
        cls, pts, dims = f["class"], f["geometry"]["points"], f.get("dimensions", {})
        gtype = f["geometry"]["type"]
        if cls in UPRIGHT:
            height = dims["height"]
            layer = UPRIGHT[cls] + ("-ASSUMED-HEIGHT" if height["provenance"] == "assumed" else "")
            for p, q in zip(pts, pts[1:]):
                if p[:2] != q[:2]:
                    msp.add_3dface([P(p), P(q), P(q, height["value"]), P(p, height["value"])], dxfattribs=on(layer))
        elif cls == "building":
            msp.add_polyline3d([P(p) for p in pts], close=True, dxfattribs=on("3D-BUILDING-OUTLINE"))
            level = dims["pad_level"]["value"]
            for tri in _triangles(shapely.Polygon([(p[0], p[1]) for p in pts])):
                ring = list(tri.exterior.coords)[:3]
                msp.add_3dface([P((x, y, level)) for x, y in ring], dxfattribs=on("3D-BUILDING-GROUND"))
        elif gtype == "point":
            layer = f"3D-DRAPED-{_layer_name(f['source']['layer'])}" if cls == "draped" else f"3D-{_layer_name(cls)}"
            msp.add_point(P(pts[0]), dxfattribs=on(layer))
        else:
            layer = f"3D-DRAPED-{_layer_name(f['source']['layer'])}" if cls == "draped" else f"3D-{_layer_name(cls)}"
            closed = gtype == "polygon"
            if len(pts) > 2 and pts[0] == pts[-1]:
                pts, closed = pts[:-1], True
            msp.add_polyline3d([P(p) for p in pts], close=closed, dxfattribs=on(layer))

    for top in scene.get("top_levels", []):
        msp.add_point(P(top["point"]), dxfattribs=on("3D-TOP-LEVELS"))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(out_path)
    return {"file": str(out_path), "units": units, "entities_per_layer": dict(sorted(counts.items()))}
