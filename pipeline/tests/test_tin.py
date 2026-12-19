"""The triangulation far from the origin (REQ-004, REQ-020)."""

from __future__ import annotations

import numpy as np
import pytest

from survey2scene import StopBuild
from survey2scene.tin import Constraints, PointStore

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


def test_a_point_the_triangulator_leaves_out_is_reported_and_not_split_around():
    store, constraints, _chains, _level = site()
    # two points that are not one point to the store, on either side of a snapping cell,
    # and closer together than double precision can tell apart in a triangulation
    a = store.add(100.00005 - 1e-12, 100.0, 55.0, "spot")
    b = store.add(100.00005 + 1e-12, 100.0, 55.0, "spot")
    c = store.add(130.0, 131.0, 55.0, "spot")
    assert a != b
    constraints.add_chain([a, c], 4)
    constraints.add_chain([b, c], 4)
    tin = constraints.conform(40)
    assert len(tin.omitted) == 1 and tin.omitted[0] in (a, b)
    assert constraints.unrealised and all(why == "omitted" for _segment, why in constraints.unrealised)
    assert constraints.split_points < 100   # no run of midpoints towards the point that is not there


def test_splitting_that_does_not_converge_stops_the_build():
    _store, constraints, _chains, _level = site(spacing=3.0)   # long segments, which need splitting
    with pytest.raises(StopBuild) as stop:
        constraints.conform(40, max_split_points=5)
    assert stop.value.stage == "terrain" and "budgets.max_faces" in stop.value.reason
