"""Intake: read a survey drawing into a flat list of entities (REQ-001, REQ-002).

Coordinates leave this module in metres, in the survey frame. An INSERT is
one entity; geometry inside block definitions is not read.

A drawing has two units. Geometry is in the drawing units. Numbers written as
text or block attributes (levels, heights in notes) are in the written units,
which a survey drawn in millimetres usually gives in metres.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path

import ezdxf
from ezdxf import path as ezpath
from ezdxf import recover

from . import StopBuild

UNIT_FACTORS = {"m": 1.0, "mm": 0.001, "cm": 0.01, "ft": 0.3048, "in": 0.0254}
INSUNITS = {1: "in", 2: "ft", 4: "mm", 5: "cm", 6: "m"}
CURVE_TYPES = {"LWPOLYLINE", "POLYLINE", "LINE", "CIRCLE", "ARC", "ELLIPSE", "SPLINE"}
MARKER_TYPES = {"POINT", "INSERT"}
TEXT_TYPES = {"TEXT", "MTEXT"}
TEXT_ASPECT = 1.15

Point = tuple[float, float, float]


@dataclass
class Entity:
    handle: str
    dxftype: str
    layer: str
    points: list[Point] = field(default_factory=list)
    closed: bool = False
    block: str | None = None
    text: str | None = None
    attribs: dict[str, str] = field(default_factory=dict)
    elevation: float | None = None  # elevation property of a 2D polyline, metres
    radius: float | None = None     # circles, metres
    const_width: float | None = None
    # plan positions a text may be attached by: its insertion point and, when it
    # is not left-aligned, its alignment point
    anchors: list[tuple[float, float]] = field(default_factory=list)
    # filled in by classification
    cls: str = "unresolved"
    rule: str = ""
    confidence: float = 0.0

    @property
    def xy(self) -> tuple[float, float]:
        return self.points[0][0], self.points[0][1]


@dataclass
class Survey:
    path: Path
    sha256: str
    drawing_units: str
    factor: float
    entities: list[Entity]
    written_units: str = "m"
    written_factor: float = 1.0   # metres per written unit


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _open(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        raise StopBuild(
            "intake",
            "PDF input is not implemented in this version of the pipeline",
            "Ask the surveyor for the DXF or DWG the PDF was plotted from.",
        )
    if suffix == ".dwg":
        from ezdxf.addons import odafc

        if not odafc.is_installed():
            raise StopBuild(
                "intake",
                "the survey is a DWG and no DWG converter is installed",
                "Install the ODA File Converter, or ask the surveyor to export DXF.",
            )
        return odafc.readfile(str(path))
    if suffix != ".dxf":
        raise StopBuild("intake", f"unsupported survey file type '{suffix}'", "Provide DXF or DWG.")
    try:
        return ezdxf.readfile(str(path))
    except ezdxf.DXFStructureError:
        doc, _auditor = recover.readfile(str(path))
        return doc


def _drawing_units(doc, contract_units: str | None) -> str:
    if contract_units:
        return contract_units
    units = INSUNITS.get(int(doc.header.get("$INSUNITS", 0)))
    if units is None:
        raise StopBuild(
            "intake",
            "the drawing does not state its units and the contract does not set them",
            "Set survey.drawing_units in the contract (m, mm, cm, ft or in).",
        )
    return units


def _written_units(drawing_units: str, contract_units: str | None) -> str:
    """Units of numbers written in the drawing. Unstated, they are taken to be
    metres only in a drawing that is itself in metres."""
    if contract_units:
        return contract_units
    if drawing_units == "m":
        return "m"
    raise StopBuild(
        "intake",
        f"the drawing is in {drawing_units} and the contract does not say what unit its written "
        "levels and heights are in",
        "Set survey.written_units in the contract (m, mm, cm, ft or in). A survey drawn in "
        "millimetres usually writes its levels in metres.",
    )


def _flatten(e, sag: float) -> tuple[list[tuple[float, float, float]], bool]:
    p = ezpath.make_path(e)
    pts = [(v.x, v.y, v.z) for v in p.flattening(sag)]
    closed = False
    if len(pts) > 2 and abs(pts[0][0] - pts[-1][0]) < 1e-9 and abs(pts[0][1] - pts[-1][1]) < 1e-9:
        pts.pop()
        closed = True
    return pts, closed


def read_survey(path: Path, contract_units: str | None, chord_m: float,
                written_units: str | None = None, strict_written: bool = True) -> Survey:
    """Read every model-space entity. `chord_m` bounds the sag of flattened curves.

    With `strict_written` off, unstated written units fall back to the drawing
    units instead of stopping; that is for looking at a file, not for a build."""
    doc = _open(path)
    units = _drawing_units(doc, contract_units)
    f = UNIT_FACTORS[units]
    try:
        w_units = _written_units(units, written_units)
    except StopBuild:
        if strict_written:
            raise
        w_units = units
    sag = chord_m / f
    entities: list[Entity] = []

    def scaled(pts) -> list[Point]:
        return [(x * f, y * f, z * f) for x, y, z in pts]

    for e in doc.modelspace():
        kind = e.dxftype()
        ent = Entity(handle=e.dxf.handle, dxftype=kind, layer=e.dxf.layer)
        try:
            if kind == "LWPOLYLINE":
                pts, closed = _flatten(e, sag)
                elev = float(e.dxf.elevation)
                ent.points = scaled([(x, y, elev) for x, y, _ in pts])
                ent.closed = bool(e.closed) or closed
                ent.elevation = elev * f
                width = float(e.dxf.get("const_width", 0.0))
                ent.const_width = width * f if width > 0 else None
            elif kind == "POLYLINE":
                if e.is_2d_polyline or e.is_3d_polyline:
                    pts, closed = _flatten(e, sag)
                    ent.closed = bool(e.is_closed) or closed
                    if e.is_2d_polyline:
                        elev = float(e.dxf.elevation.z)
                        pts = [(x, y, elev) for x, y, _ in pts]
                        ent.elevation = elev * f
                    ent.points = scaled(pts)
            elif kind in ("LINE", "ARC", "ELLIPSE", "SPLINE"):
                pts, closed = _flatten(e, sag)
                ent.points, ent.closed = scaled(pts), closed
            elif kind == "CIRCLE":
                c = e.dxf.center
                ent.radius = float(e.dxf.radius) * f
                ring, _ = _flatten(e, sag)
                # points[0] is the centre; the ring follows
                ent.points = scaled([(c.x, c.y, c.z)] + ring)
                ent.closed = True
            elif kind == "POINT":
                p = e.dxf.location
                ent.points = scaled([(p.x, p.y, p.z)])
            elif kind == "INSERT":
                p = e.dxf.insert
                ent.points = scaled([(p.x, p.y, p.z)])
                ent.block = e.dxf.name
                ent.attribs = {a.dxf.tag.upper(): a.dxf.text.strip() for a in e.attribs}
            elif kind == "TEXT":
                p = e.dxf.insert
                ent.points = scaled([(p.x, p.y, p.z)])
                ent.text = e.dxf.text.strip()
                # A level is written starting at its point, ending at it, or across it,
                # so a text can be attached anywhere along its baseline. Its length is
                # estimated from the character count; TEXT_ASPECT is a typical width of
                # one character in text heights.
                run = len(ent.text) * float(e.dxf.height) * float(e.dxf.get("width", 1.0)) * TEXT_ASPECT
                angle = math.radians(float(e.dxf.get("rotation", 0.0)))
                ent.anchors = [((p.x + t * run * math.cos(angle)) * f, (p.y + t * run * math.sin(angle)) * f)
                               for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
                if (e.dxf.get("halign", 0) or e.dxf.get("valign", 0)) and e.dxf.hasattr("align_point"):
                    a = e.dxf.align_point
                    ent.anchors.append((a.x * f, a.y * f))
            elif kind == "MTEXT":
                p = e.dxf.insert
                ent.points = scaled([(p.x, p.y, p.z)])
                ent.text = e.plain_text().strip()
                ent.anchors = [(p.x * f, p.y * f)]
        except Exception:  # a malformed entity is kept and reported as unusable
            ent.points = []
        entities.append(ent)

    return Survey(path=path, sha256=sha256_file(path), drawing_units=units, factor=f, entities=entities,
                  written_units=w_units, written_factor=UNIT_FACTORS[w_units])


def ring(ent: Entity) -> list[Point]:
    """Outline points of a curve entity (a circle's ring without its centre)."""
    return ent.points[1:] if ent.dxftype == "CIRCLE" else ent.points
