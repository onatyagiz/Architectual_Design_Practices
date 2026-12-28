"""The triangulation far from the origin (REQ-004, REQ-020)."""

from __future__ import annotations

import numpy as np
import pytest

from survey2scene import StopBuild
from survey2scene.tin import Constraints, PointStore, straight_runs

GRID = (368000.0, 347000.0)   # as far out as a national-grid survey with a poor local origin


def site(shift=(0.0, 0.0), spacing=0.002):
    """Spot levels on a 200 m site, crossed by lines whose points are a few
    millimetres apart, as a constraint line is once it has been split."""
    rng = np.random.default_rng(3)
    store = PointStore(0.001)
    constraints = Constraints(store, 25.0)
    level = lambda x, y: 50.0 + 0.05 * x + 0.02 * y
    for x in np.arange(0.0, 200.1, 5.0):
        for y in np.arange(0.0, 200.1, 5.0):
            dx, dy = rng.uniform(-1.0, 1.0, 2)
            store.add(x + dx + shift[0], y + dy + shift[1], level(x + dx, y + dy), "spot")
    chains = []
    for _ in range(40):
        x0, y0 = rng.uniform(20.0, 180.0, 2)
        d = rng.normal(size=2)
        d /= np.hypot(*d)
        pts = [(x0 + k * spacing * d[0], y0 + k * spacing * d[1]) for k in range(60)]
        chain = [store.add(x + shift[0], y + shift[1], level(x, y), "breakline") for x, y in pts]
        constraints.add_chain(chain, 4)
        chains.append(chain)
    return store, constraints, chains, level


def test_translation_does_not_change_the_terrain():
    results = []
    for shift in ((0.0, 0.0), GRID):
        store, constraints, chains, level = site(shift)
        tin = constraints.conform(40)
        assert tin.omitted == [] and constraints.unrealised == []
        assert all(tin.has_edges(constraints.expand(chain)) for chain in chains)
        assert len(np.unique(tin.tris)) == len(store)          # every point is in the terrain
        for x, y in ((31.7, 44.2), (100.0, 100.0), (163.3, 12.9)):
            assert tin.sample(x + shift[0], y + shift[1]) == pytest.approx(level(x, y), abs=1e-6)
        assert tin.sample(shift[0] - 50.0, shift[1] - 50.0) is None
        results.append((len(store), len(tin.tris), constraints.split_points))
    assert results[0] == results[1]


def test_points_closer_than_the_snapping_distance_are_one_point():
    store, constraints, _chains, _level = site()
    # on either side of a snapping cell: the cells differ, the points do not
    a = store.add(100.00005 - 1e-12, 100.0, 55.0, "spot")
    b = store.add(100.00005 + 1e-12, 100.0, 55.0, "spot")
    c = store.add(100.00008, 100.00003, 55.0, "spot")
    assert a == b == c


def test_lines_to_two_points_side_by_side_do_not_divide_each_other_for_ever():
    """Each of two points closer than the snapping distance lies "on" a line
    that ends at the other. If each line were cut at the other's end, putting
    the cuts back would never finish."""
    store, constraints, _chains, _level = site()
    far = store.add(110.0, 166.0, 55.0, "spot")
    a = store.add(100.0, 100.0, 55.0, "spot")
    # a second point beside it, put in behind the store's back, as one that has drifted there
    store.x.append(100.00004), store.y.append(100.0), store.z.append(55.0), store.kind.append("spot")
    b = len(store) - 1
    constraints.add_chain([far, a], 4)
    constraints.add_chain([far, b], 4)
    constraints.conform(40)
    for chain in ([far, a], [far, b]):
        whole = constraints.expand(chain)
        assert whole[0] == far and whole[-1] == chain[-1] and len(set(whole)) == len(whole)


def test_points_the_triangulator_leaves_out_are_reported_and_not_split_around():
    """A level far from the site costs the triangulator its precision on the
    site. The points it leaves out are named, and the lines ending on them are
    given up at once: splitting them could only add more such points."""
    store, constraints, _chains, _level = site()
    a = store.add(400000.0, 300000.0, 55.0, "spot")
    b = store.add(400000.01, 300000.0, 55.0, "spot")
    constraints.add_chain([a, b], 4)
    tin = constraints.conform(40)
    assert tin.omitted
    assert constraints.unrealised and all(why == "omitted" for _segment, why in constraints.unrealised)
    assert constraints.split_points == 0


def test_splitting_that_does_not_converge_stops_the_build():
    _store, constraints, _chains, _level = site(spacing=3.0)   # long segments, which need splitting
    with pytest.raises(StopBuild) as stop:
        constraints.conform(40, max_split_points=5)
    assert stop.value.stage == "terrain" and "budgets.max_faces" in stop.value.reason


def survey_with_a_gap(fill: bool):
    """Levels every 5 m over 200 m, with none in the middle and none in a
    notch that opens onto the east edge."""
    rng = np.random.default_rng(5)
    store = PointStore(0.001)
    for x in np.arange(0.0, 200.1, 5.0):
        for y in np.arange(0.0, 200.1, 5.0):
            in_gap = 60.0 < x < 140.0 and 60.0 < y < 140.0
            in_notch = x > 150.0 and 80.0 < y < 120.0
            if not in_gap and not in_notch:
                dx, dy = rng.uniform(-0.5, 0.5, 2)
                store.add(x + dx, y + dy, 50.0 + 0.05 * (x + dx) + 0.02 * (y + dy), "spot")
    return Constraints(store, 25.0, fill).conform(40)


def test_points_the_contract_calls_the_same_position_are_one_terrain_point():
    """Two survey points a fraction of a millimetre apart would give a triangle
    thinner than the tolerance, so the store merges below the distance it is given."""
    fine, coarse = PointStore(0.001), PointStore(0.001, 0.001)
    for store in (fine, coarse):
        store.add(10.0, 10.0, 5.0, "spot")
        store.add(10.0004, 10.0003, 5.0, "spot")      # half a millimetre away
        store.add(10.0, 10.002, 5.0, "spot")          # two millimetres away
    assert len(fine) == 3 and len(coarse) == 2


def test_a_point_within_tolerance_of_the_line_between_its_neighbours_is_left_out():
    """A point added where a line crosses a terrain edge can fall a few
    millimetres from a vertex of the line and less than the tolerance off the
    straight line past it. Only one of the pair goes into the terrain."""
    line = [(0.0, 0.0, 5.0), (0.050, 0.0005, 5.05), (0.053, 0.0, 5.053), (1.0, 0.4, 6.0)]
    assert straight_runs(line, 0.001, level_tol=0.001) == [0, 2, 3]
    # a fold in the ground at that point keeps it
    fold = [line[0], (0.050, 0.0005, 5.20), line[2], line[3]]
    assert straight_runs(fold, 0.001, level_tol=0.001) == [0, 1, 2, 3]
    # so does a flag that says the point must stay, and the ends always stay
    assert straight_runs(line, 0.001, fixed=[False, True, False, False], level_tol=0.001) == [0, 1, 2, 3]
    # a gentle curve is not straightened bit by bit: each point is near the line
    # between its neighbours, but the points left out must all stay near the line that replaces them
    arc = [(x, 0.002 * x * (10 - x)) for x in range(11)]
    kept = straight_runs(arc, 0.001)
    assert kept[0] == 0 and kept[-1] == 10 and len(kept) == 11


def test_a_gap_shut_in_by_levels_is_bridged_and_one_open_to_the_edge_is_not():
    tin = survey_with_a_gap(fill=True)
    assert tin.sample(100.0, 100.0) == pytest.approx(50.0 + 0.05 * 100.0 + 0.02 * 100.0, abs=0.05)
    assert tin.sample(180.0, 100.0) is None            # the notch stays open
    assert tin.sample(20.0, 20.0) is not None
    assert tin.bridging.any() and len(tin.bridging) == len(tin.tris)
    centres = tin.xy[tin.tris[tin.bridging]].mean(axis=1)
    assert ((centres > 55.0) & (centres < 145.0)).all()   # only the triangles across the gap are marked
    assert tin.stretched > 0


def test_gaps_stay_open_when_filling_is_switched_off():
    tin = survey_with_a_gap(fill=False)
    assert tin.sample(100.0, 100.0) is None and tin.sample(180.0, 100.0) is None
    assert not tin.bridging.any()
