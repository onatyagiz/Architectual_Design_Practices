"""Write a scene file as a 3D drawing for ZWCAD or AutoCAD (stage 1 output).

The drawing is in the survey's own units and coordinates, so it lies exactly
over the 2D survey it came from. Everything goes on layers named `3D-...`;
`drawing.py` says what is drawn and on which layer.

Only simple entities are used (3DFACE, 3D POLYLINE, POINT), which ZWCAD,
AutoCAD and SketchUp's DWG and DXF import all read.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import ezdxf

from .drawing import ASSUMED, items
from .intake import UNIT_FACTORS

INSUNITS = {"in": 1, "ft": 2, "mm": 4, "cm": 5, "m": 6}
COLOURS = {"3D-TERRAIN": 8, "3D-TERRAIN-INTERPOLATED": 150, "3D-WALL": 1, "3D-RETAINING-WALL": 1, "3D-FENCE": 30, "3D-HEDGE": 3, "3D-BUILDING-OUTLINE": 5,
           "3D-BUILDING-GROUND": 4, "3D-PAVING": 6, "3D-ROAD": 6, "3D-STEP": 2, "3D-BANK": 2,
           "3D-TOP-LEVELS": 1}


def export(scene_path: Path, out_path: Path, units: str | None = None) -> dict:
    """Write `scene_path` as a DXF at `out_path`. Returns counts per layer."""
    scene = json.loads(scene_path.read_text())
    units = units or scene["source"]["drawing_units"]
    k = 1.0 / UNIT_FACTORS[units]
    ox, oy, oz = scene["origin_offset"]

    def P(p):
        return ((p[0] + ox) * k, (p[1] + oy) * k, (p[2] + oz) * k)

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = INSUNITS[units]
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    counts: Counter = Counter()

    def on(layer: str) -> dict:
        if layer not in doc.layers:
            doc.layers.add(layer, color=COLOURS.get(layer.replace(ASSUMED, ""), 7))
        counts[layer] += 1
        return {"layer": layer}

    for item in items(scene):
        pts = [P(p) for p in item.points]
        if item.kind == "face":
            msp.add_3dface(pts, dxfattribs=on(item.layer))
        elif item.kind == "point":
            msp.add_point(pts[0], dxfattribs=on(item.layer))
        else:
            msp.add_polyline3d(pts, close=item.closed, dxfattribs=on(item.layer))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(out_path)
    return {"file": str(out_path), "units": units, "entities_per_layer": dict(sorted(counts.items()))}
