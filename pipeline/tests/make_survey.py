"""Synthetic survey drawings with a known ground surface.

The ground is a valley: level rises with y and with distance from x = 40.
Contours are exact, so every test can compare the terrain with the truth.
"""

from __future__ import annotations

import math
from pathlib import Path

import ezdxf
import numpy as np

SITE_X, SITE_Y = 80.0, 60.0
INTERVAL = 0.25


def ground(x: float, y: float) -> float:
    return 50.0 + 0.06 * y + 0.004 * (x - 40.0) ** 2


def _contour_runs(h: float) -> list[list[tuple[float, float]]]:
    runs, run = [], []
    for x in np.arange(0.0, SITE_X + 1e-9, 0.5):
        y = (h - 50.0 - 0.004 * (x - 40.0) ** 2) / 0.06
        if 0.0 <= y <= SITE_Y:
            run.append((float(x), float(y)))
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)
    return [r for r in runs if len(r) >= 2]


def spot_positions() -> list[tuple[float, float]]:
    rng = np.random.default_rng(7)
    out = []
    for gx in np.arange(4.0, SITE_X - 2, 8.0):
        for gy in np.arange(4.0, SITE_Y - 2, 8.0):
            dx, dy = rng.uniform(-1.5, 1.5, 2)
            out.append((float(gx + dx), float(gy + dy)))
    return out


def make_survey(path: Path, *, shift=(0.0, 0.0), scale=1.0, insunits=6, levels="3d",
                broken=False, off_interval=False, extra_unknown=0, written_scale=None,
                contour_elevation=True, contour_labels=False, stage1=False, stray=None, gap=None,
                cable=False) -> dict:
    """Write a survey DXF. Returns facts the tests need (handles by role).

    `scale` multiplies the geometry and `written_scale` the numbers written as
    text or attributes (default: the same), so a plan in millimetres can carry
    levels in metres. `contour_elevation=False` draws the contours flat and
    `contour_labels` writes each contour's level beside it on its own layer.
    `stage1` adds a path with a level marked at every vertex, wall-top levels,
    a drain line, annotation with a fence height, and a path that runs far
    outside the survey. `stray` is a drawing position, not moved by `shift`,
    at which a short fence line is left behind, as a block or a title-block
    line is often left at the drawing origin of a survey on a national grid.
    `gap` is a box (x0, y0, x1, y1) with no spot levels in it, as under a
    shrubbery the surveyor could not walk through."""
    wscale = scale if written_scale is None else written_scale
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = insunits
    msp = doc.modelspace()
    info: dict = {"spots": {}, "contours": [], "features": {}}

    def P(x, y):
        return ((x + shift[0]) * scale, (y + shift[1]) * scale)

    def num(v: float) -> str:
        return f"{v * wscale:.3f}"

    tree = doc.blocks.new("TREE")
    tree.add_circle((0, 0), 0.2 * scale)
    for tag in ("NO", "HEIGHT", "SPREAD"):
        tree.add_attdef(tag, (0, 0))
    lvl = doc.blocks.new("LVL")
    lvl.add_line((-0.1 * scale, 0), (0.1 * scale, 0))
    lvl.add_attdef("LEVEL", (0, 0))
    doc.blocks.new("MH").add_circle((0, 0), 0.3 * scale)

    # contours
    h = 50.0 + INTERVAL
    while h < 60.0:
        major = abs(h - round(h)) < 1e-9
        layer = "V-TOPO-MAJR" if major else "V-TOPO-MINR"
        for run in _contour_runs(h):
            pieces = [run]
            if broken and major and len(run) > 12:
                mid = len(run) // 2
                pieces = [run[: mid - 2], run[mid + 2:]]   # a 2 m gap for a label
            for k, piece in enumerate(pieces):
                flat = levels == "none" or not contour_elevation
                e = msp.add_lwpolyline([P(x, y) for x, y in piece], dxfattribs={
                    "layer": layer, "elevation": 0.0 if flat else h * scale})
                info["contours"].append(e.dxf.handle)
                if contour_labels and k == 0:
                    # a whole line is labelled at its middle; a broken one in the break, on the line's own course
                    # the label is small and written along the line, as a surveyor draws it
                    m = len(piece) // 2
                    (ax, ay), (bx, by) = (piece[-2], piece[-1]) if len(pieces) > 1 else (piece[m - 1], piece[m])
                    step = math.hypot(bx - ax, by - ay)
                    lx, ly = (bx + 0.4 * (bx - ax) / step, by + 0.4 * (by - ay) / step) if len(pieces) > 1 else (bx, by)
                    t = msp.add_text(f"{h * wscale:.2f}", dxfattribs={
                        "layer": layer, "insert": P(lx, ly), "height": 0.2 * scale,
                        "rotation": math.degrees(math.atan2(by - ay, bx - ax))})
                    info.setdefault("contour_labels", []).append(t.dxf.handle)
        if major:
            msp.add_text(f"{h:.2f}", dxfattribs={"layer": "LEGEND-TEXT", "insert": P(40, (h - 50) / 0.06)})
        h = round(h + INTERVAL, 6)
    if off_interval:
        run = _contour_runs(53.13)[0]
        e = msp.add_lwpolyline([P(x, y) for x, y in run], dxfattribs={"layer": "V-TOPO-MINR", "elevation": 53.13 * scale})
        info["off_interval"] = e.dxf.handle

    # spot levels
    for x, y in spot_positions():
        if gap is not None and gap[0] < x < gap[2] and gap[1] < y < gap[3]:
            continue
        z = ground(x, y)
        if levels == "3d":
            e = msp.add_point((*P(x, y), z * scale), dxfattribs={"layer": "V-TOPO-SPOT"})
        elif levels == "attr":
            e = msp.add_blockref("LVL", P(x, y), dxfattribs={"layer": "V-TOPO-SPOT"})
            e.add_auto_attribs({"LEVEL": num(z)})
        else:
            e = msp.add_point((*P(x, y), 0.0), dxfattribs={"layer": "V-TOPO-SPOT"})
            if levels == "text":
                px, py = P(x + 0.15, y + 0.1)
                msp.add_text(num(z), dxfattribs={"layer": "V-TOPO-SPOT", "insert": (px, py), "height": 0.25 * scale})
        info["spots"][e.dxf.handle] = (x, y, z)

    def poly(points, layer, closed=False, **attribs):
        e = msp.add_lwpolyline([P(x, y) for x, y in points], close=closed, dxfattribs={"layer": layer, **attribs})
        return e.dxf.handle

    f = info["features"]
    f["building"] = poly([(10, 20), (22, 20), (22, 30), (10, 30)], "V-BLDG-OTLN", True)
    f["height_note"] = msp.add_text(f"H={6.5 * wscale:.2f}", dxfattribs={"layer": "V-BLDG-OTLN", "insert": P(15, 25)}).dxf.handle
    f["wall"] = poly([(50, 10), (70, 10), (70, 25)], "C-WALL", const_width=0.3 * scale)
    f["retaining_wall"] = poly([(5, 45), (30, 45)], "V-SITE-RTWL")
    f["fence"] = poly([(2, 2), (78, 2), (78, 58)], "V-SITE-FENC")
    f["hedge"] = poly([(30, 50), (60, 52)], "HEDGE")
    f["road"] = poly([(34, 0.5), (46, 0.5), (46, 35), (34, 35)], "V-ROAD-ASPH", True)
    f["kerb"] = poly([(33, 0.5), (33, 35)], "V-ROAD-CURB")
    # paving shares the building's east wall and has one curved side
    e = msp.add_lwpolyline([(*P(22, 22), 0, 0, 0), (*P(30, 22), 0, 0, 0.4), (*P(30, 26), 0, 0, 0), (*P(22, 26), 0, 0, 0)],
                           format="xyseb", close=True, dxfattribs={"layer": "V-SWLK"})
    f["paving"] = e.dxf.handle
    f["water"] = poly([(50, 3), (56, 3), (56, 7), (50, 7)], "V-SITE-EWAT", True, elevation=50.9 * scale)
    f["boundary"] = poly([(1, 1), (79, 1), (79, 59), (1, 59)], "V-PROP-LINE", True)
    t1 = msp.add_blockref("TREE", P(60, 40), dxfattribs={"layer": "V-NODE-TREE"})
    t1.add_auto_attribs({"NO": "T1", "HEIGHT": num(12.5), "SPREAD": num(7.0)})
    t2 = msp.add_blockref("TREE", P(65, 45), dxfattribs={"layer": "V-NODE-TREE"})
    t2.add_auto_attribs({"NO": "T2", "HEIGHT": "", "SPREAD": ""})
    f["tree_attr"], f["tree_schedule"] = t1.dxf.handle, t2.dxf.handle
    trunk = msp.add_circle(P(30, 15), 0.3 * scale, dxfattribs={"layer": "TREES-EXISTING"})
    canopy = msp.add_circle(P(30.05, 15), 3.5 * scale, dxfattribs={"layer": "TREES-EXISTING"})
    f["tree_circles"] = (trunk.dxf.handle, canopy.dxf.handle)
    f["service"] = msp.add_blockref("MH", P(40, 20), dxfattribs={"layer": "V-SSWR-MHOL"}).dxf.handle
    pts3 = [(x, 55 + 0.1 * (x - 10), ground(x, 55 + 0.1 * (x - 10))) for x in (10.0, 20.0, 30.0)]
    f["breakline"] = msp.add_polyline3d([(*P(x, y), z * scale) for x, y, z in pts3],
                                        dxfattribs={"layer": "V-BRKL-TOPB"}).dxf.handle
    msp.add_line(P(-5, -5), P(85, -5), dxfattribs={"layer": "TITLE-BLOCK"})
    f["unknown"] = [msp.add_line(P(3 + i, 3), P(4 + i, 4), dxfattribs={"layer": "MISC-STUFF"}).dxf.handle
                    for i in range(1 + extra_unknown)]

    if stage1:
        def level(x, y, z, layer, dx=0.4, dy=0.3):
            m = msp.add_point((*P(x, y), 0.0), dxfattribs={"layer": layer})
            msp.add_text(num(z), dxfattribs={"layer": layer, "insert": P(x + dx, y + dy), "height": 0.25 * scale})
            return m.dxf.handle

        # a path edge with a level marked on every vertex, 0.3 m above the true ground
        walk = [(60.0, 30.0), (66.0, 31.0), (72.0, 33.0), (76.0, 37.0)]
        f["path"] = poly(walk, "PATH-EDGE")
        info["path_levels"] = [(x, y, ground(x, y) + 0.3) for x, y in walk]
        for x, y, z in info["path_levels"]:
            level(x, y, z, "LEVELS-PATH")
        # wall-top levels; the first is written nearer to a path marker than that marker's own number
        info["top_levels"] = [(60.1, 30.1, ground(60.1, 30.1) + 2.0), (65.0, 10.0, ground(65.0, 10.0) + 2.0)]
        level(*info["top_levels"][0], "LEVELS-COPING", dx=0.05, dy=-0.05)
        level(*info["top_levels"][1], "LEVELS-COPING")
        f["drain"] = poly([(5, 8), (25, 12)], "DRAIN-RUN")
        f["fence_note"] = msp.add_text("CBF 1.25H", dxfattribs={"layer": "ANNOT", "insert": P(40, 2.6)}).dxf.handle
        f["plain_note"] = msp.add_text("GRASS", dxfattribs={"layer": "ANNOT", "insert": P(20, 40)}).dxf.handle
        f["stray_path"] = poly([(70, 50), (75, 55), (130, 110)], "PATH-EDGE")

    if cable:
        # a cable height surveyed on the ground-level layer at a pole, with its label; a cover level with
        # its label, which is ground; and a level well off the ground that nothing explains
        x, y = 22.3, 41.2
        z = round(ground(x, y) + 6.0, 2)
        info["cable"] = msp.add_point((*P(x, y), z * scale), dxfattribs={"layer": "V-TOPO-SPOT"}).dxf.handle
        msp.add_text(f"Overhead Cable={num(z)}m", dxfattribs={"layer": "ANNOT", "insert": P(x + 1.0, y + 0.5)})
        x, y = 44.3, 44.2
        z = round(ground(x, y), 2)
        info["cover"] = msp.add_point((*P(x, y), z * scale), dxfattribs={"layer": "V-TOPO-SPOT"}).dxf.handle
        msp.add_text(f"Cover Level={num(z)}m", dxfattribs={"layer": "ANNOT", "insert": P(x + 1.0, y + 0.5)})
        x, y = 60.3, 44.2
        info["unexplained"] = msp.add_point((*P(x, y), (ground(x, y) + 4.0) * scale),
                                            dxfattribs={"layer": "V-TOPO-SPOT"}).dxf.handle

    if stray is not None:
        sx, sy = stray
        f["stray"] = msp.add_lwpolyline([(sx * scale, sy * scale), ((sx + 5.0) * scale, sy * scale)],
                                        dxfattribs={"layer": "V-SITE-FENC"}).dxf.handle

    info["all_handles"] = [e.dxf.handle for e in msp]
    info["ignored"] = [e.dxf.handle for e in msp if e.dxf.layer in ("TITLE-BLOCK", "LEGEND-TEXT")]
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(path)
    return info
