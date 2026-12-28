"""Pipeline parameters.

These control how geometry is computed. They are not acceptance thresholds:
those live in the job contract. Every value here is hashed into the scene
file so a delivery build can be shown to repeat its validation build
(REQ-067).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

import yaml

from . import __version__


@dataclass(frozen=True)
class Params:
    # Contours are resampled so no segment is longer than this.
    contour_resample_m: float = 1.0
    # Open ends of same-level contours closer than this are joined (label gaps).
    contour_join_gap_m: float = 3.0
    # A polyline on a polygon class whose ends are this close is closed.
    close_gap_m: float = 0.05
    # A terrain triangle is flat when its slope is below this (rise over run).
    # Slope, not level difference, so that a very small triangle on sloping
    # ground is not mistaken for a terrace.
    flat_gradient: float = 0.001
    # Passes of flat-triangle repair before giving up.
    flat_repair_passes: int = 6
    # Neighbours examined when estimating a level for a flat triangle.
    flat_repair_neighbours: int = 48
    # Rounds of constraint splitting before a segment is reported unrealised.
    conform_max_rounds: int = 40
    # Each side of a retaining wall takes its level from the terrain this far
    # beyond the wall face.
    retaining_wall_sample_offset_m: float = 0.5
    # A circle on a tree layer up to this radius is a trunk, larger is a canopy.
    trunk_max_radius_m: float = 0.75
    # Unit of stem diameter and girth values in block attributes.
    stem_attribute_unit: str = "mm"
    # A level text is paired with a marker no further away than this.
    level_text_max_m: float = 2.0
    # A terrain triangle with a side longer than this has no levels under it
    # and is left out. It must exceed the widest gap between surveyed levels.
    # Used only when the job contract has no terrain.max_level_gap_m, which is
    # where this limit belongs.
    terrain_max_edge_m: float = 25.0
    # Such triangles are left out only where they open onto the outer edge of
    # the survey. Where surveyed ground shuts them in on every side they are a
    # gap in the survey, and the ground is interpolated across it between the
    # levels around it. False leaves those gaps as holes.
    terrain_fill_enclosed: bool = True
    # Whether both faces of a wall or kerb are put into the terrain as edges.
    # Their levels come from the terrain itself, so they add nothing to the
    # shape of the ground, and on a site with many walls they are most of its
    # triangles. False lays walls and kerbs on the finished terrain like a
    # fence. A retaining wall always goes in: the ground differs on its two
    # sides.
    wall_faces_in_terrain: bool = False
    # Review of the ground levels before modelling (review.py).
    # A level on a ground-level layer is the level of something else, and is
    # left out, when a label of the form "Name=level" no further away than
    # this states the same level ...
    feature_level_label_max_m: float = 10.0
    # ... to within this, which allows for the label being rounded ...
    feature_level_label_match_m: float = 0.015
    # ... and the level stands at least this far off the levels around it. A
    # label that states the ground's own level (a cover level) takes nothing
    # away.
    feature_level_off_ground_m: float = 1.0
    # A level that stands this far off the levels around it, with no label to
    # say what it is, is put to the user as a question and kept meanwhile.
    level_outlier_m: float = 2.0
    # The levels around a level: this many of the nearest ...
    level_review_neighbours: int = 8
    # ... that are further from it than this. Closer ones are levels taken at
    # the same spot, such as two cables on one pole.
    level_review_same_spot_m: float = 1.0
    # A level marker this close to a line gives that line its level there.
    line_level_snap_m: float = 0.1
    # A marker closer to the line than this becomes a point of the line itself;
    # further away, the level is carried to the nearest point of the line and
    # the marker stays a terrain point of its own.
    line_level_merge_m: float = 0.01
    # A line is fixed between two marked levels only when they are no further
    # apart along it than this. Beyond that the ground around the line says
    # more about it than a straight slope between two distant levels would.
    line_level_max_gap_m: float = 20.0
    # A contour label this close to a contour line gives the line its level.
    contour_label_max_m: float = 1.0
    # A label that states a height, this close to the line of a fence, hedge
    # or wall, gives it that height. The contract sets it
    # (survey.height_label_reach_m).
    height_label_reach_m: float = 3.0
    # The greatest height a label may give. It also tells a level of the top
    # from a height: a number in metres is a level when it stands above the
    # ground at the line by no more than this. The contract sets it
    # (survey.height_label_max_m).
    height_label_max_m: float = 6.0
    # Spacing of the points at which the terrain is compared with a contour
    # that was not used to build it.
    contour_check_step_m: float = 2.0

    def digest(self) -> str:
        payload = {"pipeline_version": __version__, "params": asdict(self)}
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def load_params(path: Path | None) -> Params:
    if path is None:
        return Params()
    data = yaml.safe_load(path.read_text()) or {}
    known = {f.name for f in fields(Params)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError(f"unknown pipeline parameters: {', '.join(unknown)}")
    return Params(**data)
