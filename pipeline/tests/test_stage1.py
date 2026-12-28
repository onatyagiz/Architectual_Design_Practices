"""Tests for the decisions recorded in docs/tasks.md on 19 December 2026:
units of written values, roles of level layers, lines fixed by the levels
marked on them, buildings as outlines, draped layers, height notes, the limit
of the terrain, contours read from labels, and the 3D drawing."""

from __future__ import annotations

import math

import ezdxf
import numpy as np
import pytest
import shapely

from make_survey import ground
from survey2scene.cli import main
from survey2scene.intake import Entity
from survey2scene.levels import _pair
from test_pipeline import by_class, edge_set, indoors, sampler, vertex_index

ROLES = ("MISC-STUFF=ignore", "LEVELS-PATH=spot_level", "LEVELS-COPING=top_level", "DRAIN-RUN=draped")


@pytest.fixture
def stage1(make_job):
    job = make_job(stage1=True, levels="text", assign=ROLES)
    assert job.build() == 0
    return job, job.scene(), job.log()


# ---- units ---------------------------------------------------------------------

def test_plan_in_millimetres_with_levels_in_metres(make_job):
    metres = make_job("m", levels="text")
    mixed = make_job("mixed", levels="text", scale=1000.0, insunits=4, written_scale=1.0)
    assert metres.build() == 0 and mixed.build() == 0
    a, b = metres.scene(), mixed.scene()
    assert (b["source"]["drawing_units"], b["source"]["written_units"]) == ("mm", "m")
    assert np.allclose(np.array(a["terrain"]["vertices"]), np.array(b["terrain"]["vertices"]), atol=1e-5)
    tree = lambda scene: sorted(f["dimensions"]["height"]["value"] for f in by_class(scene, "tree"))
    assert tree(a) == tree(b)


def test_unstated_written_units_stop_a_build_that_is_not_in_metres(make_job):
    job = make_job(scale=1000.0, insunits=4, written_scale=1.0, contract={"survey.written_units": None})
    assert job.build() == 2
    stopped = job.log()["stopped"]
    assert stopped["stage"] == "intake" and "written_units" in stopped["action"]


# ---- level layers ----------------------------------------------------------------

def test_a_layer_of_levels_without_a_role_stops_the_build(make_job):
    job = make_job(stage1=True, levels="text", assign=("MISC-STUFF=ignore",))
    assert job.build() == 2
    stopped = job.log()["stopped"]
    assert stopped["stage"] == "classification"
    assert "LEVELS-PATH" in stopped["reason"] and "LEVELS-COPING" in stopped["reason"]


def test_levels_on_top_of_a_feature_never_shape_the_ground(stage1):
    job, scene, log = stage1
    z = sampler(scene)
    tops = sorted(tuple(t["point"]) for t in scene["top_levels"])
    assert len(tops) == 2 and next(s for s in log["stages"] if s["stage"] == "levels")["top_levels"] == 2
    for (x, y, level), (tx, ty, tz) in zip(sorted(job.info["top_levels"]), tops):
        assert (round(tx, 3), round(ty, 3)) == (x, y) and abs(tz - level) <= 0.001
        assert abs(z(x, y) - level) > 1.0          # the ground stays two metres below the wall top


def test_a_number_goes_to_a_marker_on_its_own_layer(stage1):
    job, scene, _log = stage1
    # a wall-top number is written nearer to the first path marker than that marker's own number
    x, y, level = job.info["path_levels"][0]
    assert abs(sampler(scene)(x, y) - level) <= 0.001


def test_pairing_finds_the_most_pairs_not_the_nearest_first():
    def ent(handle, kind, x, y, text=None):
        e = Entity(handle, kind, "L", [(x, y, 0.0)], text=text)
        e.anchors = [(x, y)]
        return e

    markers = [ent("A", "POINT", 0.0, 0.0), ent("B", "POINT", 1.5, 0.0)]
    texts = [ent("T1", "TEXT", 0.9, 0.0, "1.00"), ent("T2", "TEXT", 3.0, 0.0, "2.00")]
    # nearest first gives B the number T1 and leaves A more than 2 m from T2
    pairs = {(m.handle, t.handle) for m, t in _pair(markers, texts, 2.0)}
    assert pairs == {("A", "T1"), ("B", "T2")}


# ---- lines fixed by the levels marked on them ---------------------------------------

def test_a_path_takes_the_levels_marked_on_it(stage1):
    job, scene, log = stage1
    path = next(f for f in by_class(scene, "paving") if job.info["features"]["path"] in f["source"]["handles"])
    marked = job.info["path_levels"]
    chain = np.cumsum([0.0] + [math.dist(a[:2], b[:2]) for a, b in zip(marked, marked[1:])])
    line = shapely.LineString([m[:2] for m in marked])
    edges, index = edge_set(scene), vertex_index(scene)
    ids = []
    for x, y, level in path["geometry"]["points"]:
        at = line.project(shapely.Point(x, y))     # between two marked levels the line rises evenly
        assert abs(level - float(np.interp(at, chain, [m[2] for m in marked]))) <= 0.001
        ids.append(index[(round(x, 4), round(y, 4))])
    assert all((min(a, b), max(a, b)) in edges for a, b in zip(ids, ids[1:]) if a != b)
    for x, y, level in marked:                 # 0.3 m above the true ground, and the terrain follows
        assert abs(sampler(scene)(x, y) - level) <= 0.001 and abs(level - ground(x, y) - 0.3) < 1e-6
    assert next(s for s in log["stages"] if s["stage"] == "terrain")["lines_fixed_by_surveyed_levels"] == 1


def test_a_line_beyond_the_survey_does_not_stretch_the_terrain(stage1):
    job, scene, log = stage1
    v = np.array(scene["terrain"]["vertices"])
    assert v[:, 0].max() <= 80.5 and v[:, 1].max() <= 60.5
    stray = next(f for f in by_class(scene, "paving") if job.info["features"]["stray_path"] in f["source"]["handles"])
    assert max(p[0] for p in stray["geometry"]["points"]) == 130.0    # the feature keeps its full length
    assert any(stray["id"] in p and "beyond the surveyed ground" in p for p in log["problems"])


# ---- buildings, draped layers, notes ----------------------------------------------

def test_a_building_is_an_outline_with_flat_ground_inside(stage1):
    _job, scene, log = stage1
    building = by_class(scene, "building")[0]
    lowest = min(p[2] for p in building["geometry"]["points"])
    assert scene["terrain"]["cutouts"] == [{"feature": building["id"], "level": building["dimensions"]["pad_level"]["value"]}]
    assert abs(building["dimensions"]["pad_level"]["value"] - lowest) < 1e-6
    v = np.array(scene["terrain"]["vertices"])
    centres = v[np.array(scene["terrain"]["triangles"])].mean(axis=1)
    assert not any(indoors(x, y) for x, y, _z in centres)
    terrain = next(s for s in log["stages"] if s["stage"] == "terrain")
    assert terrain["triangles_cut_for_buildings"] > 0 and terrain["levels_inside_buildings"] > 0
    reasons = {e["reason"] for e in scene["excluded_outliers"]}
    assert any("inside a building footprint" in r for r in reasons)


def test_draped_layers_lie_on_the_terrain_and_notes_are_read(stage1):
    job, scene, log = stage1
    f = job.info["features"]
    z = sampler(scene)
    drain = by_class(scene, "draped")[0]
    assert drain["source"]["handles"] == [f["drain"]] and drain["tag"] == "Draped"
    for x, y, level in drain["geometry"]["points"]:
        assert abs(z(x, y) - level) <= 0.001
    # the note beside the fence states its height: the top stands that far above the foot, all along it
    fence = by_class(scene, "fence")[0]
    assert "height" not in fence["dimensions"]
    assert [(m["handle"], m["kind"], m["value"]) for m in fence["height_marks"]] == [(f["fence_note"], "height", 1.25)]
    assert all(abs(top - p[2] - 1.25) < 1e-6 for top, p in zip(fence["geometry"]["tops"], fence["geometry"]["points"]))
    assert scene["not_modelled"] == [{"layer": "ANNOT", "count": 1, "handles": [f["plain_note"]], "reason": "annotation"}]
    assert "ANNOT" not in [u["layer"] for u in scene["unclassified"]]
    assert "DRAIN-RUN" not in [u["layer"] for u in log["unclassified"]]


# ---- contours ----------------------------------------------------------------------

def test_flat_contours_take_their_level_from_labels(make_job):
    job = make_job(contour_elevation=False, contour_labels=True, broken=True)
    assert job.build() == 0
    scene, levels = job.scene(), next(s for s in job.log()["stages"] if s["stage"] == "levels")
    # every labelled piece is levelled, and so is a piece broken from one across a short gap
    labels = set(job.info["contour_labels"])
    assert levels["contours_levelled_from_labels"] > len(labels) and levels["contours_joined"] > 0
    # a piece left across a gap wider than the label gap gets no level: it is reported, never guessed
    unlevelled = {e["handle"] for e in scene["excluded_outliers"] if e["reason"] == "contour has no recoverable level"}
    used = set(scene["terrain"]["inputs"]["contours"])
    assert labels <= used and not unlevelled & used and used | unlevelled == set(job.info["contours"]) | labels
    assert levels["contours_levelled_from_labels"] == len(job.info["contours"]) - len(unlevelled)
    z = sampler(scene)
    errors = [z(40.0, y) - ground(40.0, y) for y in np.arange(5.0, 55.0, 1.7)]
    assert max(abs(e) for e in errors) < 0.125


def test_contours_can_check_a_terrain_built_without_them(make_job):
    job = make_job(contour_elevation=False, contour_labels=True, contract={"survey.contours_use": "check"})
    assert job.build() == 0
    scene, log = job.scene(), job.log()
    assert scene["terrain"]["inputs"]["contours"] == []
    assert set(scene["terrain"]["check_contours"]) == set(job.info["contours"]) | set(job.info["contour_labels"])
    check = log["contour_check"]
    assert check["points"] > 100 and check["rmse_m"] < 0.1 and check["share_within_half_interval"] > 0.9


# ---- the 3D drawing ------------------------------------------------------------------

def test_the_3d_drawing_is_in_survey_units_and_coordinates(make_job):
    job = make_job("mm", stage1=True, levels="text", assign=ROLES, scale=1000.0, insunits=4, written_scale=1.0)
    assert job.build() == 0
    assert main(["export-dxf", "--job", str(job.path), "--round", "1"]) == 0
    scene = job.scene()
    doc = ezdxf.readfile(job.path / "round-1" / "build" / "model.dxf")
    msp = doc.modelspace()
    assert doc.header["$INSUNITS"] == 4 and len(doc.audit().errors) == 0
    assert len(msp.query('3DFACE[layer=="3D-TERRAIN"]')) == len(scene["terrain"]["triangles"])
    layers = {e.dxf.layer for e in msp}
    assert {"3D-FENCE", "3D-WALL-ASSUMED-HEIGHT", "3D-RETAINING-WALL-ASSUMED-HEIGHT", "3D-BUILDING-OUTLINE", "3D-BUILDING-GROUND",
            "3D-PAVING", "3D-DRAPED-DRAIN-RUN", "3D-TOP-LEVELS"} <= layers
    assert "3D-BUILDING" not in layers
    # millimetres in plan and in height, at the survey's own coordinates
    x, y, level = job.info["path_levels"][0]
    near = [e for e in msp.query('3DFACE[layer=="3D-TERRAIN"]')
            if any(abs(p.x - x * 1000) < 0.5 and abs(p.y - y * 1000) < 0.5 for p in (e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx2))]
    assert near
    p = next(p for p in (near[0].dxf.vtx0, near[0].dxf.vtx1, near[0].dxf.vtx2) if abs(p.x - x * 1000) < 0.5)
    assert abs(p.z - level * 1000) < 1.0
    ground_faces = msp.query('3DFACE[layer=="3D-BUILDING-GROUND"]')
    pad = by_class(scene, "building")[0]["dimensions"]["pad_level"]["value"]
    assert {round(q.z, 3) for e in ground_faces for q in (e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx2)} == {round(pad * 1000, 3)}
