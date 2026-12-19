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
