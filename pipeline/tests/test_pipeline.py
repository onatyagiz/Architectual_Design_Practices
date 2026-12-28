"""End-to-end tests on synthetic surveys with a known ground surface."""

from __future__ import annotations

import json
import math

import jsonschema
import numpy as np
import pytest
import yaml
from scipy.spatial import Delaunay

from conftest import ROOT
from make_survey import ground, spot_positions

SCHEMA = json.loads((ROOT / "contracts" / "schemas" / "scene.schema.json").read_text())


def indoors(x, y):
    """Inside the fixture's building footprint, where the terrain is cut away."""
    return 10 < x < 22 and 20 < y < 30


def sampler(scene):
    """Level of the scene's terrain mesh at a plan position (None outside)."""
    v = np.array(scene["terrain"]["vertices"])
    t = np.array(scene["terrain"]["triangles"])

    def z(x, y):
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        w0 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / det
        w1 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / det
        w2 = 1 - w0 - w1
        hit = np.nonzero((w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9))[0]
        if not len(hit):
            return None
        i = hit[0]
        return float(w0[i] * a[i, 2] + w1[i] * b[i, 2] + w2[i] * c[i, 2])

    return z


def edge_set(scene):
    t = np.sort(np.array(scene["terrain"]["triangles"]), axis=1)
    return {tuple(e) for e in np.concatenate([t[:, [0, 1]], t[:, [0, 2]], t[:, [1, 2]]]).tolist()}


def vertex_index(scene):
    return {(round(x, 4), round(y, 4)): i for i, (x, y, _z) in enumerate(scene["terrain"]["vertices"])}


def by_class(scene, cls):
    return [f for f in scene["features"] if f["class"] == cls]


def main_export(job, round_no=1) -> int:
    from survey2scene.cli import main

    return main(["export-dxf", "--job", str(job.path), "--round", str(round_no)])


@pytest.fixture
def built(make_job):
    job = make_job()
    assert job.build() == 0
    return job, job.scene(), job.log()


def test_scene_validates_and_is_near_the_origin(built):
    _job, scene, log = built
    jsonschema.validate(scene, SCHEMA)
    assert scene["origin_offset"] == [0.0, 0.0, 0.0]
    assert scene["source"]["elevation_encoding"] == "elevation-property"
    assert scene["source"]["drawing_units"] == "m"
    assert log["status"] == "ok" and log["degraded"] is False


def test_every_entity_is_accounted_for_exactly_once(built):
    job, scene, _log = built
    seen = []
    for f in scene["features"]:
        seen += f["source"]["handles"]
    seen += scene["terrain"]["inputs"]["contours"] + scene["terrain"]["inputs"]["spot_levels"]
    seen += scene["withheld_levels"] + [e["handle"] for e in scene["excluded_outliers"]]
    for u in scene["unclassified"]:
        assert u["count"] == len(u["handles"])
        seen += u["handles"]
    breakline_handles = {h for b in scene["terrain"]["breaklines"] for h in b["source_handles"]}
    feature_handles = {h for f in scene["features"] for h in f["source"]["handles"]}
    seen += sorted(breakline_handles - feature_handles)
    assert len(seen) == len(set(seen)), "a handle is listed twice"
    expected = set(job.info["all_handles"]) - set(job.info["ignored"]) - set(job.info["features"]["unknown"])
    assert set(seen) == expected


def test_terrain_passes_through_every_level_used(built):
    job, scene, _log = built
    z = sampler(scene)
    for x, y, level in job.info["spots"].values():
        if indoors(x, y):
            assert z(x, y) is None   # flat ground inside a building is not terrain
        else:
            assert abs(z(x, y) - level) <= 0.001
    for b in scene["terrain"]["breaklines"]:
        for x, y, level in b["points"]:
            assert abs(z(x, y) - level) <= 0.001


def test_terrain_is_single_valued_and_faces_up(make_job):
    job = make_job(contract={"terrain.max_level_gap_m": 1000})   # keep every triangle of the hull
    assert job.build("delivery", 1) == 0
    scene = job.scene()
    v = np.array(scene["terrain"]["vertices"])
    t = np.array(scene["terrain"]["triangles"])
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    area2 = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    assert (area2 > 0).all()
    # the triangles tile the plan without overlap: their area equals the hull area
    hull = Delaunay(v[:, :2])
    hp = v[hull.simplices]
    hull_area = np.abs((hp[:, 1, 0] - hp[:, 0, 0]) * (hp[:, 2, 1] - hp[:, 0, 1])
                       - (hp[:, 2, 0] - hp[:, 0, 0]) * (hp[:, 1, 1] - hp[:, 0, 1])).sum() / 2
    assert abs(area2.sum() / 2 - (hull_area - 12 * 10)) < 1e-3   # less the building footprint


def test_the_contract_sets_the_limit_and_an_older_contract_leaves_it_to_the_parameters(make_job, tmp_path):
    wide = make_job("wide", contract={"terrain.max_level_gap_m": 1000})
    assert wide.build("delivery", 1) == 0
    older = make_job("older")
    path = older.path / "contract.yaml"
    data = yaml.safe_load(path.read_text())
    del data["terrain"]
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    params = tmp_path / "params.yaml"
    params.write_text("terrain_max_edge_m: 1000\n")
    assert older.build("delivery", 1, "--params", str(params)) == 0
    assert older.scene()["terrain"]["triangles"] == wide.scene()["terrain"]["triangles"]
    narrow = make_job("narrow")
    assert narrow.build("delivery", 1) == 0
    assert len(narrow.scene()["terrain"]["triangles"]) < len(wide.scene()["terrain"]["triangles"])


def test_the_contract_sets_what_is_flat_and_how_far_a_level_reaches_a_line(make_job):
    def terrain(name, **contract):
        job = make_job(name, contract=contract)
        assert job.build("delivery", 1) == 0
        return next(s for s in job.log()["stages"] if s["stage"] == "terrain")

    plain = terrain("plain")
    # a level marker has to be this close to a line to give the line its level
    far = terrain("far", **{"survey.line_level_reach_m": 3.0})
    assert far["lines_fixed_by_surveyed_levels"] > plain["lines_fixed_by_surveyed_levels"]
    # with every slope counted as flat, the flat triangles are no longer none
    steep = terrain("steep", **{"tolerances.flat_gradient": 10})
    flat = lambda t: t["flat_triangles_not_repaired"] + t["level_area_triangles"]   # noqa: E731
    assert flat(plain) == 0 and flat(steep) > 0


def test_no_flat_triangles_outside_level_areas(built):
    _job, scene, log = built
    v = np.array(scene["terrain"]["vertices"])
    t = np.array(scene["terrain"]["triangles"])
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    flat = int((np.hypot(n[:, 0], n[:, 1]) <= 0.001 * np.abs(n[:, 2])).sum())
    terrain = next(s for s in log["stages"] if s["stage"] == "terrain")
    assert terrain["repair_points"] > 0, "the valley fixture must produce flat triangles to repair"
    assert flat == 0 and scene["terrain"]["level_areas"] == []
    assert terrain["flat_triangles_not_repaired"] == 0
    assert terrain["extrapolated_points"] > 0   # the valley floor below the lowest contour
    # very small sloping triangles still fall within the level-match tolerance; they are reported
    z = p[:, :, 2]
    assert terrain["triangles_within_level_match"] == int((z.max(axis=1) - z.min(axis=1) <= 0.001).sum())


def test_repaired_valley_follows_the_true_ground(built):
    _job, scene, _log = built
    z = sampler(scene)
    errors = [z(40.0, y) - ground(40.0, y) for y in np.arange(5.0, 55.0, 1.7)]
    assert max(abs(e) for e in errors) < 0.125      # half the contour interval


def test_stitched_outlines_are_terrain_edges(built):
    _job, scene, _log = built
    edges, index = edge_set(scene), vertex_index(scene)

    def chain_ok(points, closed):
        ids = [index[(round(x, 4), round(y, 4))] for x, y, _ in points]
        for (x, y, z), i in zip(points, ids):
            assert abs(scene["terrain"]["vertices"][i][2] - z) <= 0.001
        seq = ids + [ids[0]] if closed else ids
        return all((min(a, b), max(a, b)) in edges for a, b in zip(seq, seq[1:]) if a != b)

    for cls in ("building", "road", "paving"):
        for f in by_class(scene, cls):
            assert chain_ok(f["geometry"]["points"], f["geometry"]["type"] == "polygon"), f["id"]
    assert len(scene["terrain"]["breaklines"]) == 1 + 2   # survey breakline; the retaining wall's two faces
    for b in scene["terrain"]["breaklines"]:
        assert chain_ok(b["points"], False)


def test_wall_and_kerb_faces_go_into_the_terrain_only_when_asked(built, make_job, tmp_path):
    _job, light, _log = built
    job = make_job("faces")
    params = tmp_path / "faces.yaml"
    params.write_text("wall_faces_in_terrain: true\n")
    assert job.build("delivery", 1, "--params", str(params)) == 0
    heavy = job.scene()
    assert len(heavy["terrain"]["breaklines"]) == 1 + 2 * 3   # and the wall's and the kerb's
    assert len(light["terrain"]["triangles"]) < len(heavy["terrain"]["triangles"])
    # the ground is the same either way, and the wall stands on it
    z_light, z_heavy = sampler(light), sampler(heavy)
    for x, y in [(52.0, 12.0), (60.0, 10.4), (69.0, 20.0), (34.0, 20.0), (20.0, 20.0)]:
        if z_light(x, y) is not None and z_heavy(x, y) is not None:
            assert abs(z_light(x, y) - z_heavy(x, y)) <= 0.01
    for scene, z in ((light, z_light), (heavy, z_heavy)):
        for f in by_class(scene, "wall") + by_class(scene, "kerb"):
            for x, y, level in f["geometry"]["points"]:
                assert abs(z(x, y) - level) <= 0.001, f["id"]


def test_retaining_wall_has_two_hard_breaklines_at_different_levels(built):
    job, scene, _log = built
    handle = job.info["features"]["retaining_wall"]
    pair = [b for b in scene["terrain"]["breaklines"] if b["kind"] == "hard" and handle in b["source_handles"]]
    assert len(pair) == 2
    assert abs(pair[0]["points"][0][2] - pair[1]["points"][0][2]) > 0.001


def test_dimensions_say_where_they_came_from(built):
    job, scene, log = built
    f = job.info["features"]
    feats = {x["id"]: x for x in scene["features"]}
    b = feats[f"building-{f['building']}"]   # an outline with flat ground inside: no height
    assert set(b["dimensions"]) == {"pad_level"} and b["dimensions"]["pad_level"]["provenance"] == "derived"
    assert abs(b["dimensions"]["pad_level"]["value"] - min(p[2] for p in b["geometry"]["points"])) < 1e-6
    assert f["height_note"] in [h for u in scene["unclassified"] for h in u["handles"]]
    wall = feats[f"wall-{f['wall']}"]["dimensions"]
    assert wall["thickness"]["provenance"] == "measured" and wall["thickness"]["value"] == 0.3
    assert wall["height"] == {"value": 1.8, "provenance": "assumed", "source": "contract:defaults.wall_height_m"}
    t1 = feats[f"tree-{f['tree_attr']}"]["dimensions"]
    assert (t1["height"]["value"], t1["crown_diameter"]["value"]) == (12.5, 7.0)
    t2 = feats[f"tree-{f['tree_schedule']}"]["dimensions"]
    assert t2["height"] == {"value": 9.0, "provenance": "measured", "source": "schedule:T2:height_m"}
    assert t2["crown_diameter"]["value"] == 5.0 and t2["stem_diameter"]["value"] == 0.45
    trunk, canopy = f["tree_circles"]
    t3 = feats[f"tree-{trunk}"]
    assert set(t3["source"]["handles"]) == {trunk, canopy}
    assert t3["dimensions"]["stem_diameter"]["value"] == 0.6 and t3["dimensions"]["crown_diameter"]["value"] == 7.0
    assert t3["dimensions"]["height"]["provenance"] == "assumed"
    assumed = {f"{x['id']}:{d}" for x in scene["features"] for d, v in x["dimensions"].items() if v["provenance"] == "assumed"}
    assert set(log["assumed_dimensions"]) == assumed and f"tree-{trunk}:height" in assumed


def test_features_sit_on_the_terrain_and_water_is_level(built):
    _job, scene, _log = built
    z = sampler(scene)
    for f in scene["features"]:
        if f["class"] in ("water", "retaining_wall"):
            continue
        for x, y, level in f["geometry"]["points"]:
            ground_level = z(x, y)
            assert ground_level is not None and abs(ground_level - level) <= 0.001, f["id"]
    water = by_class(scene, "water")[0]
    assert {p[2] for p in water["geometry"]["points"]} == {50.9}
    assert water["dimensions"]["water_level"]["provenance"] == "measured"


def test_curves_are_segmented_within_the_chord_tolerance(built):
    _job, scene, _log = built
    paving = by_class(scene, "paving")[0]["geometry"]["points"]
    # the bulged side from (30,22) to (30,26) is an arc; its points lie on one circle
    arc = [p for p in paving if p[0] > 30.0001]
    assert len(arc) >= 3
    chord, bulge = 4.0, 0.4
    radius = chord * (1 + bulge**2) / (4 * bulge)
    cx = 30.0 - (radius - bulge * chord / 2)
    for x, y, _ in arc:
        assert abs(math.hypot(x - cx, y - 24.0) - radius) < 0.011


def test_validation_build_withholds_levels_and_measures_real_error(make_job):
    job = make_job()
    handles = sorted(job.info["spots"])[::4]
    (job.path / "holdout.json").write_text(json.dumps({"handles": handles}))
    assert job.build("validation") == 0
    scene = job.scene()
    assert scene["build_kind"] == "validation" and scene["withheld_levels"] == sorted(handles)
    assert not set(handles) & set(scene["terrain"]["inputs"]["spot_levels"])
    z = sampler(scene)
    errors = [z(x, y) - level for h, (x, y, level) in job.info["spots"].items() if h in handles]
    rmse = math.sqrt(sum(e * e for e in errors) / len(errors))
    assert rmse <= 0.083 and max(abs(e) for e in errors) <= 0.125
    # the delivery build uses every level with the same parameters
    assert job.build("delivery", 2) == 0
    delivery = job.scene(2)
    assert delivery["withheld_levels"] == []
    assert delivery["pipeline_parameters_sha256"] == scene["pipeline_parameters_sha256"]


def test_validation_build_stops_without_holdout_file(make_job):
    job = make_job()
    assert job.build("validation") == 2
    assert job.log()["stopped"]["stage"] == "holdout" and not job.scene_path().exists()


def test_builds_are_repeatable(make_job):
    job = make_job()
    assert job.build() == 0 and job.build("delivery", 2) == 0
    assert job.scene_path(1).read_bytes() == job.scene_path(2).read_bytes()


def test_survey_far_from_origin_is_moved_and_offset_round_trips(make_job):
    job = make_job(shift=(400000.0, 300000.0))
    assert job.build() == 0
    scene = job.scene()
    ox, oy, oz = scene["origin_offset"]
    assert (ox, oy, oz) == (400000.0, 300000.0, 0.0) or (ox > 399000 and oy > 299000 and oz == 0.0)
    v = np.array(scene["terrain"]["vertices"])
    assert np.hypot(v[:, 0], v[:, 1]).max() < 1000
    z = sampler(scene)
    for x, y, level in [s for s in job.info["spots"].values() if not indoors(s[0], s[1])][:10]:
        assert abs(z(x + 400000.0 - ox, y + 300000.0 - oy) - level) <= 0.001


def test_a_stray_line_at_the_drawing_origin_does_not_keep_the_site_far_away(make_job):
    """A survey on a national grid with something left at the drawing origin
    builds the same terrain as the same survey drawn at the origin."""
    near = make_job("near")
    far = make_job("far", shift=(368000.0, 132000.0), stray=(0.0, -215000.0))
    assert near.build() == 0 and far.build() == 0
    a, b = near.scene(), far.scene()
    ox, oy, _oz = b["origin_offset"]
    assert abs(ox - 368040) <= 40 and abs(oy - 132030) <= 30   # on the site, not at the stray line
    assert next(s for s in far.log()["stages"] if s["stage"] == "origin")["origin_from"] == "levels"
    v = np.array(b["terrain"]["vertices"])
    assert np.hypot(v[:, 0], v[:, 1]).max() < 1000
    # Four levels on a circle can be joined by either diagonal, and which one is chosen can differ
    # between the two builds. A point of a line laid on that ground is then kept in one and left
    # out in the other, so the counts agree closely, not exactly.
    assert abs(len(b["terrain"]["vertices"]) - len(a["terrain"]["vertices"])) <= 5
    assert abs(len(b["terrain"]["triangles"]) - len(a["terrain"]["triangles"])) <= 10
    terrain = next(s for s in far.log()["stages"] if s["stage"] == "terrain")
    assert terrain["constraint_segments_not_edges"] == 0 and terrain["points_not_triangulated"] == 0
    same = lambda t: {k: v for k, v in t.items() if k not in ("vertices", "triangles")}   # noqa: E731
    assert same(terrain) == same(next(s for s in near.log()["stages"] if s["stage"] == "terrain"))
    z = sampler(b)
    for x, y, level in [s for s in far.info["spots"].values() if not indoors(s[0], s[1])]:
        assert abs(z(x + 368000.0 - ox, y + 132000.0 - oy) - level) <= 0.001
    # the stray line is not part of the site: it is listed, and it is in no file
    stray = far.info["features"]["stray"]
    assert [(o["layer"], o["handles"]) for o in b["off_site"]] == [("V-SITE-FENC", [stray])]
    assert "1000 m from the site" in b["off_site"][0]["reason"]
    assert all(stray not in f["source"]["handles"] for f in b["features"])
    assert max(math.hypot(p[0], p[1]) for f in b["features"] for p in f["geometry"]["points"]) < 1000
    assert a["off_site"] == [] and len(b["features"]) == len(a["features"])
    assert any("from the site and are left out" in p for p in far.log()["problems"])
    assert far.log()["unclassified_share"] <= near.log()["unclassified_share"]     # it is not counted as unclassified
    assert main_export(far) == 0
    import ezdxf
    drawing = ezdxf.readfile(far.path / "round-1" / "build" / "model.dxf").modelspace()
    xs = [v[0] for e in drawing if e.dxftype() == "3DFACE" for v in (e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx2)]
    xs += [v.dxf.location[0] for e in drawing if e.dxftype() == "POLYLINE" for v in e.vertices]
    assert min(xs) > 367000        # nothing drawn back at the drawing origin


def test_the_scene_holds_only_the_points_the_terrain_uses(built):
    _job, scene, log = built
    used = {i for t in scene["terrain"]["triangles"] for i in t}
    assert used == set(range(len(scene["terrain"]["vertices"])))
    assert next(s for s in log["stages"] if s["stage"] == "terrain")["vertices"] == len(used)


def test_problems_are_also_summarised_by_what_they_say(make_job):
    job = make_job(stage1=True, assign=("MISC-STUFF=ignore", "PATH-EDGE=draped", "LEVELS-PATH=spot_level",
                                        "LEVELS-COPING=top_level", "DRAIN-RUN=draped", "ANNOT=ignore"))
    assert job.build() == 0
    log = job.log()
    summary = log["problem_summary"]
    assert sum(row["count"] for row in summary) == len(log["problems"])
    assert [row["count"] for row in summary] == sorted((row["count"] for row in summary), reverse=True)
    for row in summary:
        assert not any(ch.isdigit() for ch in row["message"])
        assert 1 <= len(row["examples"]) <= 3 and all(e in log["problems"] for e in row["examples"])


def test_a_gap_in_the_levels_is_interpolated_and_marked(make_job, tmp_path):
    """Ground with no levels, shut in by surveyed ground, is bridged between
    the levels around it, and the scene and the drawing say which ground that is."""
    import ezdxf

    gap = (40, 16, 64, 40)
    job = make_job("filled", contract={"survey.contours_use": "check"}, gap=gap)
    assert job.build() == 0
    scene, log = job.scene(), job.log()
    jsonschema.validate(scene, SCHEMA)
    marked = scene["terrain"]["interpolated_triangles"]
    terrain = next(s for s in log["stages"] if s["stage"] == "terrain")
    assert marked and terrain["interpolated_triangles"] == len(marked) and terrain["interpolated_area_m2"] > 0
    v, t = np.array(scene["terrain"]["vertices"]), np.array(scene["terrain"]["triangles"])
    centres = v[t[marked]].mean(axis=1)
    assert ((centres[:, 0] > gap[0] - 8) & (centres[:, 0] < gap[2] + 8)).all()
    assert ((centres[:, 1] > gap[1] - 8) & (centres[:, 1] < gap[3] + 8)).all()
    assert sampler(scene)(54.0, 30.0) is not None
    assert any("interpolated" in p and "not surveyed" in p for p in log["problems"])
    assert main_export(job) == 0
    layers = {e.dxf.layer for e in ezdxf.readfile(job.path / "round-1" / "build" / "model.dxf").modelspace()}
    assert {"3D-TERRAIN", "3D-TERRAIN-INTERPOLATED"} <= layers

    params = tmp_path / "open.yaml"
    params.write_text("terrain_fill_enclosed: false\n")
    left_open = make_job("open", contract={"survey.contours_use": "check"}, gap=gap)
    assert left_open.build("delivery", 1, "--params", str(params)) == 0
    assert sampler(left_open.scene())(54.0, 30.0) is None
    stretched = lambda j: next(s for s in j.log()["stages"] if s["stage"] == "terrain")["stretched_triangles_left_out"]
    assert stretched(left_open) > stretched(job)


def test_a_level_that_a_label_names_as_something_else_is_left_out_without_asking(make_job):
    job = make_job(cable=True)
    assert job.build("delivery", 1) == 0
    scene, log = job.scene(), job.log()
    used = set(scene["terrain"]["inputs"]["spot_levels"])
    excluded = {e["handle"]: e["reason"] for e in scene["excluded_outliers"]}
    # the cable height is named by its label and stands off the ground: decided, not asked
    assert job.info["cable"] in excluded and job.info["cable"] not in used
    assert "Overhead Cable" in excluded[job.info["cable"]]
    review = log["survey_review"]
    assert [d["handles"] for d in review["decided"]] == [[job.info["cable"]]]
    # a label that states the ground's own level takes nothing away
    assert job.info["cover"] in used
    # a level nothing explains is asked about, and kept meanwhile
    assert job.info["unexplained"] in used
    assert [q["handles"] for q in review["questions"]] == [[job.info["unexplained"]]]
    assert review["questions"][0]["default"].startswith("yes")
    z = sampler(scene)
    assert abs(z(22.3, 41.2) - ground(22.3, 41.2)) < 0.5      # no spike where the cable was


def test_a_label_names_a_level_only_within_the_reach_the_contract_gives(make_job):
    job = make_job(cable=True, contract={"survey.level_label_reach_m": 0.0001})
    assert job.build("delivery", 1) == 0
    review = job.log()["survey_review"]
    # the label is now too far from the cable level to name it: nothing is decided, and it is asked about
    assert review["decided"] == []
    assert {job.info["cable"], job.info["unexplained"]} <= {h for q in review["questions"] for h in q["handles"]}
    assert job.info["cable"] in set(job.scene()["terrain"]["inputs"]["spot_levels"])


def test_a_clean_survey_raises_no_questions(built):
    _job, _scene, log = built
    assert log["survey_review"] == {"decided": [], "questions": []}


COLLADA = "{http://www.collada.org/2005/11/COLLADASchema}"


def read_dae(path):
    """The groups of a COLLADA file: name -> (positions, {material name: triangles}, line segments)."""
    from xml.etree import ElementTree

    root = ElementTree.parse(path).getroot()
    names = {m.get("id"): m.get("name") for m in root.iter(COLLADA + "material")}
    groups = {}
    for geometry in root.iter(COLLADA + "geometry"):
        numbers = [float(v) for v in geometry.find(f".//{COLLADA}float_array").text.split()]
        positions = [tuple(numbers[i:i + 3]) for i in range(0, len(numbers), 3)]
        triangles = {}
        for t in geometry.iter(COLLADA + "triangles"):
            ids = [int(v) for v in (t.find(COLLADA + "p").text or "").split()]
            assert len(ids) == 3 * int(t.get("count"))
            triangles[names[t.get("material")]] = [tuple(ids[i:i + 3]) for i in range(0, len(ids), 3)]
        lines = []
        for t in geometry.iter(COLLADA + "lines"):
            ids = [int(v) for v in t.find(COLLADA + "p").text.split()]
            assert len(ids) == 2 * int(t.get("count"))
            lines += [tuple(ids[i:i + 2]) for i in range(0, len(ids), 2)]
        assert all(0 <= i < len(positions) for tri in triangles.values() for t in tri for i in t)
        assert all(0 <= i < len(positions) for seg in lines for i in seg)
        groups[geometry.get("name")] = (positions, triangles, lines)
    return root, groups


def test_the_scene_is_written_as_a_model_sketchup_imports(make_job):
    import ezdxf
    from survey2scene.cli import main

    job = make_job(gap=(40, 16, 64, 40), contract={"survey.contours_use": "check"})
    assert job.build("delivery", 1) == 0
    assert main(["export-dae", "--job", str(job.path), "--round", "1"]) == 0
    assert main_export(job) == 0
    scene = job.scene()
    path = job.path / "round-1" / "build" / "model.dae"
    root, groups = read_dae(path)

    # metres, z up, and one node in the scene for each group
    asset = root.find(COLLADA + "asset")
    assert asset.find(COLLADA + "unit").get("meter") == "1" and asset.find(COLLADA + "up_axis").text == "Z_UP"
    assert sorted(n.get("name") for n in root.iter(COLLADA + "node")) == sorted(groups)

    # the terrain is one group and one connected surface: the scene's own vertices and triangles
    positions, triangles, lines = groups["3D-TERRAIN"]
    assert len(positions) == len(scene["terrain"]["vertices"]) and not lines
    marked = len(scene["terrain"]["interpolated_triangles"])
    assert marked and len(triangles["3D-TERRAIN-INTERPOLATED"]) == marked
    assert len(triangles["3D-TERRAIN"]) + marked == len(scene["terrain"]["triangles"])
    for a, b, c in triangles["3D-TERRAIN"][:200]:       # faces look up
        (x0, y0, _), (x1, y1, _), (x2, y2, _) = positions[a], positions[b], positions[c]
        assert (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0) > 0

    # the model is in the scene's own coordinates, at the origin, not in survey coordinates
    assert max(abs(v) for p in positions for v in p[:2]) < 200

    # it holds what the 3D drawing holds, group for layer
    drawing = ezdxf.readfile(job.path / "round-1" / "build" / "model.dxf").modelspace()
    layers = {e.dxf.layer for e in drawing}
    assert set(groups) == {"3D-TERRAIN" if layer.startswith("3D-TERRAIN") else layer for layer in layers}
    wall_faces = sum(1 for e in drawing if e.dxftype() == "3DFACE" and e.dxf.layer == "3D-WALL-ASSUMED-HEIGHT")
    assert sum(len(t) for t in groups["3D-WALL-ASSUMED-HEIGHT"][1].values()) == 2 * wall_faces   # two triangles a face
    points = sum(1 for e in drawing if e.dxftype() == "POINT" and e.dxf.layer == "3D-TREE")
    assert points and len(groups["3D-TREE"][2]) == 2 * points        # a surveyed point is a small cross

    # the same scene gives the same file
    first = path.read_bytes()
    assert main(["export-dae", "--job", str(job.path), "--round", "1"]) == 0
    assert path.read_bytes() == first


def test_millimetre_drawing_gives_the_same_scene(make_job):
    metres = make_job("m")
    mm = make_job("mm", scale=1000.0, insunits=4, contract={"survey.written_units": "mm"})
    assert metres.build() == 0 and mm.build() == 0
    a, b = metres.scene(), mm.scene()
    assert b["source"]["drawing_units"] == "mm"
    assert len(a["terrain"]["vertices"]) == len(b["terrain"]["vertices"])
    assert np.allclose(np.array(a["terrain"]["vertices"]), np.array(b["terrain"]["vertices"]), atol=1e-5)
    da = {f["class"]: f["dimensions"] for f in a["features"] if f["class"] in ("building", "wall")}
    db = {f["class"]: f["dimensions"] for f in b["features"] if f["class"] in ("building", "wall")}
    assert {k: {d: v["value"] for d, v in x.items()} for k, x in da.items()} == \
           {k: {d: v["value"] for d, v in x.items()} for k, x in db.items()}


def test_unstated_units_stop_the_build(make_job):
    job = make_job(insunits=0, confirm=False)
    assert job.build() == 2


@pytest.mark.parametrize("encoding,expected", [("text", "text"), ("attr", "block-attribute")])
def test_levels_from_text_and_block_attributes(make_job, encoding, expected):
    job = make_job(levels=encoding)
    assert job.build() == 0
    scene = job.scene()
    assert next(s for s in job.log()["stages"] if s["stage"] == "levels")["encodings"][expected] == len(job.info["spots"])
    z = sampler(scene)
    outdoors = [s for s in job.info["spots"].values() if not indoors(s[0], s[1])]
    for x, y, level in outdoors:
        assert abs(z(x, y) - level) <= 0.001
    if encoding == "text":   # marker and text are both accounted for
        assert len(scene["terrain"]["inputs"]["spot_levels"]) == 2 * len(outdoors)


def test_survey_without_levels_stops_and_writes_no_scene(make_job):
    job = make_job(levels="none")
    assert job.build() == 2
    log = job.log()
    assert log["status"] == "stopped" and log["stopped"]["stage"] == "levels"
    assert "re-export" in log["stopped"]["action"] and not job.scene_path().exists()


def test_off_interval_contour_is_excluded_and_reported(make_job):
    job = make_job(off_interval=True)
    assert job.build() == 0
    scene = job.scene()
    assert [e["handle"] for e in scene["excluded_outliers"] if "interval" in e["reason"]] == [job.info["off_interval"]]
    assert job.info["off_interval"] not in scene["terrain"]["inputs"]["contours"]


def test_contours_broken_at_labels_are_joined(make_job):
    job = make_job(broken=True)
    assert job.build() == 0
    levels = next(s for s in job.log()["stages"] if s["stage"] == "levels")
    assert levels["contours_joined"] > 0
    assert set(job.info["contours"]) == set(job.scene()["terrain"]["inputs"]["contours"])


def test_unconfirmed_layer_map_stops_the_build(make_job):
    job = make_job(confirm=False)
    assert job.build() == 2
    assert job.log()["stopped"]["stage"] == "classification"


def test_unclassified_ceiling_stops_until_the_user_accepts(make_job):
    job = make_job(assign=(), extra_unknown=30)
    assert job.build() == 2
    log = job.log()
    assert log["stopped"]["stage"] == "classification"
    assert log["unclassified"][0]["layer"] == "MISC-STUFF" and log["unclassified"][0]["count"] == 31
    assert job.build("delivery", 1, "--accept-unclassified") == 0
    scene = job.scene()
    assert scene["unclassified"][0]["count"] == 31 and job.log()["unclassified_accepted_by_user"] is True


def test_inspect_reports_layers_and_levels(make_job, capsys):
    from survey2scene.cli import main

    job = make_job(confirm=False)
    capsys.readouterr()
    assert main(["inspect", str(job.path / "input" / "survey.dxf")]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["drawing_units"] == "m" and report["levels"]["spot_levels"] == len(spot_positions())
    assert report["layers"]["V-BLDG-OTLN"]["classes"] == {"building": 2}
    assert report["layers"]["MISC-STUFF"]["classes"] == {"unresolved": 1}
