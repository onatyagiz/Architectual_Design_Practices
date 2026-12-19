"""Review of the survey before anything is modelled.

The survey is read, then looked at, then modelled. Looking at it settles two
kinds of thing:

- What the drawing itself makes plain is decided here and written down, with
  the evidence, and the user is not asked. A level on a ground-level layer
  that a label beside it names as something else (the height of an overhead
  cable at a pole, for example) is not ground.
- What the drawing leaves open becomes a question for the user. Every
  question carries the default the build goes on with, so a build never
  waits for an answer and the user can change the answer afterwards.

So far the review covers the ground levels.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
from scipy.spatial import cKDTree

from .intake import Entity
from .levels import Spot
from .params import Params

# "Overhead Cable=86.51m": a name of two letters or more, then the level it has.
# A single letter (E=, N=, Z=) labels a coordinate and names nothing.
NAMED_LEVEL = re.compile(r"^\s*([A-Za-z][A-Za-z ./-]*[A-Za-z])\s*=\s*([-+]?[0-9]+(?:\.[0-9]+)?)\s*m?\s*$")


@dataclass
class Review:
    not_ground: dict[str, str] = field(default_factory=dict)   # spot handle -> why it is not ground
    decided: list[dict] = field(default_factory=list)          # settled from the drawing, for the build log
    questions: list[dict] = field(default_factory=list)        # left to the user, each with its default


def _off_neighbours(xyz: np.ndarray, neighbours: int, same_spot: float) -> np.ndarray:
    """For each level, how far it stands above the ground its neighbours give.

    The neighbours are the nearest levels at other spots. Two estimates of the
    ground are made from them, their median and the plane through them, and
    the level is held to stand off the ground only as far as the nearer of the
    two says. On a steady slope at the edge of the survey every neighbour is
    lower and the median is far off, but the plane is not. Beside a level
    that is itself not ground the plane is pulled away, but the median is
    not."""
    off = np.zeros(len(xyz))
    if len(xyz) <= neighbours:
        return off
    tree = cKDTree(xyz[:, :2])
    dist, idx = tree.query(xyz[:, :2], k=min(len(xyz), 3 * neighbours + 2))
    for i in range(len(xyz)):
        near = [j for d, j in zip(dist[i], idx[i]) if d > same_spot][:neighbours]
        if not near:
            continue
        by_median = xyz[i, 2] - float(np.median(xyz[near, 2]))
        a = np.column_stack([xyz[near, 0] - xyz[i, 0], xyz[near, 1] - xyz[i, 1], np.ones(len(near))])
        coef, _res, rank, _sv = np.linalg.lstsq(a, xyz[near, 2], rcond=None)
        by_plane = xyz[i, 2] - float(coef[2]) if rank == 3 else by_median
        off[i] = by_median if abs(by_median) <= abs(by_plane) else by_plane
    return off


def review_levels(spots: list[Spot], entities: list[Entity], factor: float, params: Params) -> Review:
    out = Review()
    if not spots:
        return out
    xyz = np.array([(s.x, s.y, s.z) for s in spots])
    off = _off_neighbours(xyz, params.level_review_neighbours, params.level_review_same_spot_m)

    # levels that a label names as the level of something else
    named = []
    for e in entities:
        m = NAMED_LEVEL.match(e.text or "") if e.cls == "note" and e.points else None
        if m:
            named.append((e, " ".join(m.group(1).split()), float(m.group(2)) * factor))
    if named:
        tree = cKDTree(np.array([e.xy for e, _name, _value in named]))
        groups: dict[str, list[str]] = {}
        for i, s in enumerate(spots):
            if abs(off[i]) < params.feature_level_off_ground_m:
                continue        # a label that states the ground's own level takes nothing away
            best = None
            for j in tree.query_ball_point((s.x, s.y), params.feature_level_label_max_m):
                e, name, value = named[j]
                if abs(value - s.z) <= params.feature_level_label_match_m:
                    d = float(np.hypot(e.xy[0] - s.x, e.xy[1] - s.y))
                    if best is None or d < best[0]:
                        best = (d, name, e.handle)
            if best:
                d, name, handle = best
                out.not_ground[s.handle] = (f"level of '{name}', not of the ground: a label {d:.1f} m away states it "
                                            f"({s.z:.2f}), and it stands {off[i]:+.2f} m off the levels around it")
                groups.setdefault(name, []).append(s.handle)
        for name, handles in sorted(groups.items()):
            out.decided.append({"decision": f"{len(handles)} level(s) on a ground-level layer are the level of "
                                            f"'{name}' and are left out of the terrain",
                                "basis": "a label beside each one states the same level under that name, and each "
                                         f"stands {params.feature_level_off_ground_m:g} m or more off the levels around it",
                                "handles": sorted(handles)})

    # what is left and still stands well off its neighbours: the drawing does not say what it is
    rest = [i for i, s in enumerate(spots) if s.handle not in out.not_ground]
    if rest:
        off_rest = _off_neighbours(xyz[rest], params.level_review_neighbours, params.level_review_same_spot_m)
        for k, i in enumerate(rest):
            if abs(off_rest[k]) >= params.level_outlier_m:
                s = spots[i]
                out.questions.append({
                    "question": f"The level {s.z:.2f} at ({s.x:.1f}, {s.y:.1f}) stands {off_rest[k]:+.2f} m off the "
                                "levels around it and no label says what it is. Is it ground?",
                    "default": "yes: it is kept in the terrain",
                    "handles": [s.handle],
                })
    return out
