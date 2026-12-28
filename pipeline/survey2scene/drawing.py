"""What a scene looks like when it is drawn, whatever file it is drawn into.

A scene is turned into simple items on named layers, in the scene's own
coordinates (metres, local to `origin_offset`):

- the terrain as one triangle per face, with ground interpolated across a
  gap in the survey on a layer of its own;
- walls, fences and hedges as upright faces along their line, the top a
  fixed height above the ground. A height taken from a contract default is
  not a surveyed height, so those go on a layer ending `-ASSUMED-HEIGHT`;
- a building as its outline at the surveyed levels and a flat face inside it
  at the lowest of them. No building solid is made;
- paths, steps, banks and everything on a draped layer as lines and points
  lying on the terrain;
- levels surveyed on top of a feature (wall copings) as points at their level.

`export_dxf` writes these items as a 3D drawing and `export_dae` as a model
SketchUp imports, so the two files always hold the same things.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import shapely

# each feature class on a layer of its own (REQ-056)
UPRIGHT = {"wall": "3D-WALL", "retaining_wall": "3D-RETAINING-WALL", "fence": "3D-FENCE", "hedge": "3D-HEDGE"}
ASSUMED = "-ASSUMED-HEIGHT"

Point = tuple[float, float, float]


@dataclass
class Item:
    layer: str
    kind: str                 # "face" (3 or 4 corners), "line" (a run of points) or "point"
    points: list[Point]
    closed: bool = False      # a line that returns to its first point


def layer_name(text: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in text).upper()


def _triangles(polygon: shapely.Polygon) -> list:
    """Triangles filling a plan polygon."""
    if hasattr(shapely, "constrained_delaunay_triangles"):
        try:
            return list(shapely.constrained_delaunay_triangles(polygon).geoms)
        except Exception:   # an older GEOS without the constrained triangulator
            pass
    return [t for t in shapely.delaunay_triangles(polygon).geoms if polygon.contains(t.representative_point())]


def items(scene: dict) -> Iterator[Item]:
    def at(p, lift: float = 0.0) -> Point:
        return (p[0], p[1], p[2] + lift)

    # ground interpolated across a gap in the survey goes on a layer of its own
    vertices = scene["terrain"]["vertices"]
    guessed = set(scene["terrain"].get("interpolated_triangles", []))
    for i, (a, b, c) in enumerate(scene["terrain"]["triangles"]):
        layer = "3D-TERRAIN-INTERPOLATED" if i in guessed else "3D-TERRAIN"
        yield Item(layer, "face", [at(vertices[a]), at(vertices[b]), at(vertices[c])])

    for f in scene["features"]:
        cls, pts, dims = f["class"], f["geometry"]["points"], f.get("dimensions", {})
        gtype = f["geometry"]["type"]
        if cls in UPRIGHT and f["geometry"].get("tops"):
            # the top the labels beside the line state, point by point
            tops = f["geometry"]["tops"]
            for k, (p, q) in enumerate(zip(pts, pts[1:])):
                if p[:2] != q[:2]:
                    yield Item(UPRIGHT[cls], "face", [at(p), at(q), (q[0], q[1], tops[k + 1]), (p[0], p[1], tops[k])])
        elif cls in UPRIGHT:
            height = dims["height"]
            layer = UPRIGHT[cls] + (ASSUMED if height["provenance"] == "assumed" else "")
            for p, q in zip(pts, pts[1:]):
                if p[:2] != q[:2]:
                    yield Item(layer, "face", [at(p), at(q), at(q, height["value"]), at(p, height["value"])])
        elif cls == "building":
            yield Item("3D-BUILDING-OUTLINE", "line", [at(p) for p in pts], closed=True)
            level = dims["pad_level"]["value"]
            for tri in _triangles(shapely.Polygon([(p[0], p[1]) for p in pts])):
                ring = list(tri.exterior.coords)[:3]
                yield Item("3D-BUILDING-GROUND", "face", [(x, y, level) for x, y in ring])
        else:
            layer = f"3D-DRAPED-{layer_name(f['source']['layer'])}" if cls == "draped" else f"3D-{layer_name(cls)}"
            if gtype == "point":
                yield Item(layer, "point", [at(pts[0])])
                continue
            closed = gtype == "polygon"
            if len(pts) > 2 and pts[0] == pts[-1]:
                pts, closed = pts[:-1], True
            yield Item(layer, "line", [at(p) for p in pts], closed=closed)

    for top in scene.get("top_levels", []):
        yield Item("3D-TOP-LEVELS", "point", [at(top["point"])])
