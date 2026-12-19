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
                broken=False, off_interval=False, extra_unknown=0) -> dict:
    """Write a survey DXF. Returns facts the tests need (handles by role)."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = insunits
    msp = doc.modelspace()
    info: dict = {"spots": {}, "contours": [], "features": {}}

    def P(x, y):
        return ((x + shift[0]) * scale, (y + shift[1]) * scale)

    def num(v: float) -> str:
        return f"{v * scale:.3f}"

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
            for piece in pieces:
                e = msp.add_lwpolyline([P(x, y) for x, y in piece], dxfattribs={
                    "layer": layer, "elevation": 0.0 if levels == "none" else h * scale})
                info["contours"].append(e.dxf.handle)
        if major:
            msp.add_text(f"{h:.2f}", dxfattribs={"layer": "LEGEND-TEXT", "insert": P(40, (h - 50) / 0.06)})
        h = round(h + INTERVAL, 6)
    if off_interval:
        run = _contour_runs(53.13)[0]
        e = msp.add_lwpolyline([P(x, y) for x, y in run], dxfattribs={"layer": "V-TOPO-MINR", "elevation": 53.13 * scale})
        info["off_interval"] = e.dxf.handle

    # spot levels
    for x, y in spot_positions():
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
                msp.add_text(num(z), dxfattribs={"layer": "V-TOPO-SPOT", "insert": (px, py)})
        info["spots"][e.dxf.handle] = (x, y, z)

    def poly(points, layer, closed=False, **attribs):
        e = msp.add_lwpolyline([P(x, y) for x, y in points], close=closed, dxfattribs={"layer": layer, **attribs})
        return e.dxf.handle

    f = info["features"]
    f["building"] = poly([(10, 20), (22, 20), (22, 30), (10, 30)], "V-BLDG-OTLN", True)
    f["height_note"] = msp.add_text(f"H={6.5 * scale:.2f}", dxfattribs={"layer": "V-BLDG-OTLN", "insert": P(15, 25)}).dxf.handle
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

    info["all_handles"] = [e.dxf.handle for e in msp]
    info["ignored"] = [e.dxf.handle for e in msp if e.dxf.layer in ("TITLE-BLOCK", "LEGEND-TEXT")]
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(path)
    return info
