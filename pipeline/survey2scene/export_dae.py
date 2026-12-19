"""Write a scene file as a COLLADA model, which SketchUp imports (File > Import).

The model holds what the 3D drawing holds (`drawing.py`), arranged for
carrying on by hand in SketchUp:

- It is in metres and in the scene's own coordinates, so the site sits at
  SketchUp's origin and not hundreds of kilometres from it, where SketchUp
  loses precision. `origin_offset` in the scene file, which this export
  reports, turns a model coordinate back into a survey coordinate.
- Each layer of the drawing is one group, named as the layer is. A group per
  feature would bring thousands of component definitions into the model.
- The terrain is one group and one connected surface. Ground interpolated
  across a gap in the survey is part of that surface and carries a material
  of its own, so it is never taken for surveyed ground and can still be
  selected and removed.
- A surveyed point (a tree trunk, a cover) has no counterpart in a SketchUp
  import, so it is drawn as a small flat cross on the terrain.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from . import __version__
from .drawing import ASSUMED, items

NS = "http://www.collada.org/2005/11/COLLADASchema"
TERRAIN = "3D-TERRAIN"
# half the width of the cross that marks a surveyed point; a drawing choice, not a tolerance
CROSS_M = 0.15
# red, green, blue of each layer's material; a layer not listed is mid grey
RGB = {"3D-TERRAIN": (0.62, 0.68, 0.55), "3D-TERRAIN-INTERPOLATED": (0.93, 0.72, 0.36),
       "3D-WALL": (0.72, 0.45, 0.36), "3D-RETAINING-WALL": (0.66, 0.42, 0.36), "3D-FENCE": (0.55, 0.42, 0.28), "3D-HEDGE": (0.33, 0.52, 0.30),
       "3D-BUILDING-GROUND": (0.75, 0.75, 0.78)}
GREY = (0.6, 0.6, 0.6)


class _Group:
    """The geometry of one group: shared corner points, faces by material, and line segments."""

    def __init__(self) -> None:
        self.index: dict[tuple[int, int, int], int] = {}
        self.positions: list[tuple[float, float, float]] = []
        self.triangles: dict[str, list[int]] = {}
        self.lines: list[int] = []

    def point(self, p) -> int:
        key = (round(p[0] * 1e6), round(p[1] * 1e6), round(p[2] * 1e6))
        i = self.index.get(key)
        if i is None:
            i = self.index[key] = len(self.positions)
            self.positions.append((p[0], p[1], p[2]))
        return i

    def face(self, material: str, pts) -> None:
        ids = [self.point(p) for p in pts]
        out = self.triangles.setdefault(material, [])
        for a, b, c in ((ids[0], ids[i], ids[i + 1]) for i in range(1, len(ids) - 1)):
            if len({a, b, c}) == 3:
                out += [a, b, c]

    def line(self, pts, closed: bool = False) -> None:
        ids = [self.point(p) for p in pts]
        for a, b in zip(ids, ids[1:] + (ids[:1] if closed else [])):
            if a != b:
                self.lines += [a, b]


def export(scene_path: Path, out_path: Path) -> dict:
    """Write `scene_path` as a COLLADA file at `out_path`. Returns what was written."""
    scene = json.loads(scene_path.read_text())
    groups: dict[str, _Group] = {}
    counts: Counter = Counter()
    for item in items(scene):
        counts[item.layer] += 1
        name = TERRAIN if item.layer.startswith(TERRAIN) else item.layer
        group = groups.setdefault(name, _Group())
        if item.kind == "face":
            group.face(item.layer, item.points)
        elif item.kind == "line":
            group.line(item.points, item.closed)
        else:
            x, y, z = item.points[0]
            group.line([(x - CROSS_M, y, z), (x + CROSS_M, y, z)])
            group.line([(x, y - CROSS_M, z), (x, y + CROSS_M, z)])

    ET.register_namespace("", NS)
    root = ET.Element(f"{{{NS}}}COLLADA", version="1.4.1")

    def sub(parent, tag: str, text: str | None = None, **attrib):
        e = ET.SubElement(parent, f"{{{NS}}}{tag}", attrib)
        if text is not None:
            e.text = text
        return e

    asset = sub(root, "asset")
    sub(sub(asset, "contributor"), "authoring_tool", f"survey2scene {__version__}")
    # no clock time: the same scene must give the same file
    sub(asset, "created", "2000-01-01T00:00:00Z")
    sub(asset, "modified", "2000-01-01T00:00:00Z")
    sub(asset, "unit", name="meter", meter="1")
    sub(asset, "up_axis", "Z_UP")

    materials = sorted({m for g in groups.values() for m in g.triangles})
    material_id = {m: f"material-{i}" for i, m in enumerate(materials)}
    effects = sub(root, "library_effects")
    library = sub(root, "library_materials")
    for m in materials:
        rgb = RGB.get(m.replace(ASSUMED, ""), GREY)
        lambert = sub(sub(sub(sub(effects, "effect", id=f"effect-{material_id[m]}"), "profile_COMMON"),
                          "technique", sid="common"), "lambert")
        sub(sub(lambert, "diffuse"), "color", " ".join(f"{c:g}" for c in rgb) + " 1")
        sub(sub(library, "material", id=material_id[m], name=m), "instance_effect", url=f"#effect-{material_id[m]}")

    geometries = sub(root, "library_geometries")
    visual = sub(sub(root, "library_visual_scenes"), "visual_scene", id="site", name="site")
    for n, name in enumerate(sorted(groups)):
        g = groups[name]
        gid = f"geometry-{n}"
        mesh = sub(sub(geometries, "geometry", id=gid, name=name), "mesh")
        source = sub(mesh, "source", id=f"{gid}-positions")
        sub(source, "float_array", " ".join(f"{v:.6f}" for p in g.positions for v in p),
            id=f"{gid}-positions-array", count=str(3 * len(g.positions)))
        accessor = sub(sub(source, "technique_common"), "accessor", source=f"#{gid}-positions-array",
                       count=str(len(g.positions)), stride="3")
        for axis in "XYZ":
            sub(accessor, "param", name=axis, type="float")
        sub(sub(mesh, "vertices", id=f"{gid}-vertices"), "input", semantic="POSITION", source=f"#{gid}-positions")
        for m in sorted(g.triangles):
            tri = sub(mesh, "triangles", material=material_id[m], count=str(len(g.triangles[m]) // 3))
            sub(tri, "input", semantic="VERTEX", source=f"#{gid}-vertices", offset="0")
            sub(tri, "p", " ".join(map(str, g.triangles[m])))
        if g.lines:
            lines = sub(mesh, "lines", count=str(len(g.lines) // 2))
            sub(lines, "input", semantic="VERTEX", source=f"#{gid}-vertices", offset="0")
            sub(lines, "p", " ".join(map(str, g.lines)))
        instance = sub(sub(visual, "node", id=f"node-{n}", name=name, type="NODE"), "instance_geometry", url=f"#{gid}")
        if g.triangles:
            technique = sub(sub(instance, "bind_material"), "technique_common")
            for m in sorted(g.triangles):
                sub(technique, "instance_material", symbol=material_id[m], target=f"#{material_id[m]}")
    sub(sub(root, "scene"), "instance_visual_scene", url="#site")

    ET.indent(root, space=" ")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="utf-8") + b"\n")
    return {
        "file": str(out_path),
        "units": "m",
        "origin_offset": scene["origin_offset"],
        "groups": {name: {"faces": sum(len(t) for t in g.triangles.values()) // 3, "lines": len(g.lines) // 2}
                   for name, g in sorted(groups.items())},
        "items_per_layer": dict(sorted(counts.items())),
    }
