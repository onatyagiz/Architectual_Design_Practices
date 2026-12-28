"""Shared code of the evaluator's check scripts.

Implements the shared definitions of specs/evaluator-spec.md: D1 (frames and
units), D5 (terrain sampling and topology), D6 (result records and common
unknowns), D7 (marks on lines), D9 (off-site entities), and the reading of the
three preparatory files. Nothing here imports the pipeline package or reads under pipeline/.
Every tolerance is read from the job contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import traceback
from collections import defaultdict, deque
from pathlib import Path, PureWindowsPath

import numpy as np
import yaml

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / "specs" / "evaluator-spec.md"
SCHEMAS = REPO / "contracts" / "schemas"
PROTECTED = ("evaluator", "specs", "contracts")
NOT_HASHED = {"__pycache__", ".pytest_cache"}

# D1: metres per unit, and the $INSUNITS codes it names. These are definitions of units, not tolerances.
UNIT_FACTORS = {"m": 1.0, "mm": 0.001, "cm": 0.01, "ft": 0.3048, "in": 0.0254}
INSUNITS = {1: "in", 2: "ft", 4: "mm", 5: "cm", 6: "m"}

# D4
FEATURE_CLASSES = ["building", "wall", "retaining_wall", "fence", "hedge", "tree", "road", "kerb", "paving",
                   "water", "boundary", "service", "step", "bank", "draped"]
FIXED_LINE = {"building", "road", "paving", "step", "bank"}
UPRIGHT = {"wall", "retaining_wall", "fence", "hedge"}
NOT_EXTRUDED_STAGE1 = {"kerb", "road", "paving", "step", "bank", "boundary", "service", "tree", "draped"}
STITCHED = {"building", "road", "paving", "step", "bank", "retaining_wall"}
PLACED = {"wall", "kerb", "fence", "hedge", "tree", "service", "draped", "boundary"}
DIMENSION_DEFAULTS = {
    "wall": {"height": "wall_height_m", "thickness": "wall_thickness_m"},
    "retaining_wall": {"height": "wall_height_m", "thickness": "wall_thickness_m"},
    "fence": {"height": "fence_height_m", "thickness": "fence_thickness_m"},
    "hedge": {"height": "hedge_height_m", "width": "hedge_width_m"},
    "kerb": {"width": "kerb_width_m"},
    "tree": {"height": "tree_height_m", "crown_diameter": "tree_crown_diameter_m"},
}
LINE_TYPES = {"LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE"}
ROLE_OF_CLASS = {"spot_level": "ground", "breakline": "ground", "contour_major": "contour",
                 "contour_minor": "contour", "top_level": "top", "ignore": "ignored"}


# ---------------------------------------------------------------- small helpers

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def cget(node, dotted: str, default=None):
    """Value of a dotted contract field, or default when any part is absent."""
    for key in dotted.split("."):
        if not isinstance(node, dict) or key not in node:
            return default
        node = node[key]
    return node


def r6(v) -> float:
    return round(float(v), 6)


def pt(p) -> list:
    return [r6(c) for c in p]


def _default(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, Path):
        return o.as_posix()
    raise TypeError(type(o).__name__)


def write_json(path: Path, obj, compact=True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        if compact:
            json.dump(obj, f, default=_default, separators=(",", ":"), allow_nan=False)
        else:
            json.dump(obj, f, default=_default, indent=1, allow_nan=False)


def read_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def try_json(path: Path):
    """(object, None) or (None, why it could not be read)."""
    if not path.is_file():
        return None, f"{path.name} is missing"
    try:
        return read_json(path), None
    except (OSError, ValueError) as exc:
        return None, f"{path.name} cannot be read: {exc}"


def norm_handle(h) -> str:
    return str(h).strip().upper()


def few(items, n=10) -> str:
    items = list(items)
    text = ", ".join(str(i) for i in items[:n])
    if len(items) > n:
        text += f" and {len(items) - n} more (all are in the evidence file)"
    return text


def en(x, y) -> str:
    return f"E {x:.3f} N {y:.3f}"


# ---------------------------------------------------------------- the specification

_spec_cache = None


def spec() -> dict:
    """Version and criteria of the specification, in its order."""
    global _spec_cache
    if _spec_cache is not None:
        return _spec_cache
    text = SPEC.read_text(encoding="utf-8")
    version = re.search(r"^spec_version:\s*(\S+)", text, re.M).group(1)
    criteria = {}
    for m in re.finditer(r"^### ([A-Z]+[0-9]+) \S (.+?)\n(.*?)(?=^### |^## )", text, re.M | re.S):
        cid, title, body = m.group(1), " ".join(m.group(2).split()), m.group(3)
        fields = {}
        for fm in re.finditer(r"^- \*\*(.+?):\*\*(.*?)(?=^- \*\*|\Z)", body, re.M | re.S):
            fields[fm.group(1).strip()] = " ".join(fm.group(2).split())
        criteria[cid] = {
            "id": cid, "title": title,
            "requirements": re.findall(r"REQ-\d{3}", fields.get("Requirements", "")),
            "stages": [int(s) for s in re.findall(r"\d", fields.get("Stage", ""))],
            "severity": fields.get("Severity", "").strip(),
            "category": fields.get("Category", "").strip(),
            "basis": fields.get("Basis", "").strip(),
            "evidence": re.findall(r"`(evidence/[^`]+)`", fields.get("Evidence", "")),
            "scripts": re.findall(r"`(evaluator/[^`]+)`", fields.get("Script", "")),
        }
    _spec_cache = {"version": version, "criteria": criteria}
    return _spec_cache


# ---------------------------------------------------------------- job context

class Ctx:
    """One run of one script on one round of one job."""

    def __init__(self, script: str, argv=None):
        ap = argparse.ArgumentParser(prog=script)
        ap.add_argument("--job", required=True)
        ap.add_argument("--round", type=int, required=True)
        ap.add_argument("--kind", choices=["validation", "delivery"], required=True)
        ap.add_argument("--validate", action="store_true", help=argparse.SUPPRESS)
        a = ap.parse_args(argv)
        self.args = a
        self.script = script
        self.job = Path(a.job)
        self.round = a.round
        self.kind = a.kind
        self.round_dir = self.job / f"round-{a.round}"
        self.build = self.round_dir / "build"
        self.eval = self.round_dir / "eval"
        self.evidence = self.eval / "evidence"
        self.command = f"python {script} --job {self.job.as_posix()} --round {a.round} --kind {a.kind}"
        self.contract, self.contract_error = None, None
        cpath = self.job / "contract.yaml"
        if not cpath.is_file():
            self.contract_error = "contract.yaml is missing"
        else:
            try:
                data = yaml.safe_load(cpath.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.contract = data
                else:
                    self.contract_error = "contract.yaml is not a mapping"
            except (OSError, yaml.YAMLError) as exc:
                self.contract_error = f"contract.yaml cannot be read: {exc}"

    def c(self, dotted: str, default=None):
        return cget(self.contract, dotted, default)

    def resolve(self, name: str) -> Path:
        """A path named in the contract, against the job folder, with \\ and / both read as separators."""
        if PureWindowsPath(name).is_absolute() or name.startswith("/"):
            return Path(name)
        return self.job.joinpath(*[p for p in re.split(r"[\\/]+", name) if p])

    def round_eval(self, k: int) -> Path:
        return self.job / f"round-{k}" / "eval"


def stage_of(contract, build: Path) -> tuple[int, str]:
    """D0: the contract's stage, or which model file exists."""
    s = cget(contract, "stage")
    if s in (1, 2):
        return s, "contract field stage"
    return (2, "model.skp exists in build/") if (build / "model.skp").is_file() else (1, "no model.skp in build/")


def units_of(contract, survey_insunits) -> dict:
    """D1: drawing unit and written unit."""
    du = cget(contract, "survey.drawing_units")
    src = "contract survey.drawing_units"
    if du is None:
        du = INSUNITS.get(survey_insunits)
        src = "survey $INSUNITS" if du else "undetermined"
    if du not in UNIT_FACTORS:
        du, src = None, "undetermined"
    wu = cget(contract, "survey.written_units")
    if wu is None:
        wu = "m" if du == "m" else None
    if wu not in UNIT_FACTORS:
        wu = None
    return {"drawing_unit": du, "drawing_unit_source": src, "written_unit": wu,
            "survey_insunits": survey_insunits}


# ---------------------------------------------------------------- result records (D6)

def record(cid, status, measured=None, threshold=None, affected=None, feedback="", cause=None, reason=None,
           **extra) -> dict:
    r = {"id": cid, "status": status, "measured": measured or {}, "threshold": threshold or {},
         "affected": list(affected or []), "feedback": feedback}
    if status == "unknown":
        r["unknown_cause"] = cause
        r["reason_unknown"] = reason
    r.update(extra)
    return r


def unknown(cid, cause, reason, measured=None, threshold=None) -> dict:
    return record(cid, "unknown", measured, threshold, cause=cause, reason=reason)


def threshold(ctx: Ctx, cid: str, *fields: str) -> dict:
    """Each contract field read, its value, and the criterion's basis from the specification."""
    t = {f: ctx.c(f) for f in fields}
    t["basis"] = spec()["criteria"][cid]["basis"]
    return t


class Unknown(Exception):
    """Raised inside a criterion to end it as unknown."""

    def __init__(self, cause, reason, measured=None):
        super().__init__(reason)
        self.cause, self.reason, self.measured = cause, reason, measured


def run_criteria(ctx: Ctx, stage: int, functions: dict) -> tuple[list, dict]:
    """Run each criterion's function. A function returns (record, details)."""
    results, details = [], {}
    crit = spec()["criteria"]
    for cid, fn in functions.items():
        if stage not in crit[cid]["stages"]:
            continue    # gate rule 1: not run, no record
        try:
            if stage != 1:
                raise Unknown("evaluator-environment",
                              "The stage 2 measurement on the SketchUp audit is not implemented in this script.")
            rec, det = fn()
        except Unknown as u:
            rec, det = unknown(cid, u.cause, u.reason, u.measured), {}
        except Exception as exc:    # a script that cannot make its measurement reports unknown, never a pass
            tb = traceback.format_exc(limit=4)
            rec = unknown(cid, "evaluator-environment", f"The check raised {type(exc).__name__}: {exc}")
            det = {"traceback": tb}
        if rec["status"] == "fail" and not rec.get("feedback"):
            rec["feedback"] = "The criterion failed; the measured values are in the evidence file."
        results.append(rec)
        details[cid] = det
    return results, details


def write_evidence(ctx: Ctx, name: str, stage, results: list, details: dict) -> Path:
    path = ctx.evidence / name
    write_json(path, {"script": ctx.script, "command": ctx.command, "spec_version": spec()["version"],
                      "stage": stage, "results": results, "details": details})
    return path


# ---------------------------------------------------------------- job data and the common unknowns

class Data:
    """The contract, the three preparatory files, the scene file and the build log."""

    def __init__(self, ctx: Ctx, want=("inputs", "index", "model", "scene", "log")):
        self.ctx = ctx
        self.inputs, self.inputs_err = try_json(ctx.evidence / "inputs.json") if "inputs" in want else (None, "not read")
        self.index, self.index_err = try_json(ctx.evidence / "survey_index.json") if "index" in want else (None, "not read")
        self.model, self.model_err = try_json(ctx.evidence / "model.json") if "model" in want else (None, "not read")
        self.scene, self.scene_err = try_json(ctx.build / "scene.json") if "scene" in want else (None, "not read")
        self.log, self.log_err = (None, "not read")
        if "log" in want:
            self.log, self.log_err = try_json(ctx.build / "build-log.json")
            if self.log is not None and not isinstance(self.log, dict):
                self.log, self.log_err = None, "build-log.json is not an object"
        if self.scene is not None and not isinstance(self.scene, dict):
            self.scene, self.scene_err = None, "scene.json is not an object"
        if self.inputs is not None:
            self.stage = self.inputs.get("stage")
        else:
            self.stage = stage_of(ctx.contract, ctx.build)[0]
        self._by_handle = None
        self._features = None

    # -- common unknowns (D6). Each call raises Unknown when the named input cannot be used.
    def need(self, *names, written=False):
        ctx = self.ctx
        for n in names:
            if n == "contract" and ctx.contract is None:
                raise Unknown("undecidable", f"The contract cannot be used: {ctx.contract_error}.")
            if n == "inputs" and self.inputs is None:
                raise Unknown("evaluator-environment", f"evidence/inputs.json is not available: {self.inputs_err}.")
            if n == "scene":
                if self.scene is None:
                    raise Unknown("builder-input", f"The scene file cannot be used: {self.scene_err}.")
                for key in ("origin_offset", "terrain", "features", "source"):
                    if key not in self.scene:
                        raise Unknown("builder-input", f"The scene file has no '{key}'.")
            if n == "log" and self.log is None:
                raise Unknown("builder-input", f"The build log cannot be used: {self.log_err}.")
            if n == "index":
                if self.index is None:
                    raise Unknown("evaluator-environment",
                                  f"evidence/survey_index.json is not available: {self.index_err}.")
                if not self.index.get("usable"):
                    raise Unknown(self.index.get("unusable_cause") or "undecidable",
                                  self.index.get("unusable_reason") or "The survey index could not be made.")
            if n == "model":
                if self.model is None:
                    raise Unknown("evaluator-environment", f"evidence/model.json is not available: {self.model_err}.")
                if not self.model.get("usable"):
                    raise Unknown(self.model.get("unusable_cause") or "builder-input",
                                  self.model.get("unusable_reason") or "The delivered model could not be read.")
        if written:
            if self.index is not None and self.index.get("written_unit") is None:
                raise Unknown("undecidable", "The written unit is undetermined (D1), and the Method uses a level or "
                                             "dimension read from text or attributes.")

    def tol(self, name: str):
        v = self.ctx.c("tolerances." + name)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise Unknown("undecidable", f"The contract has no tolerances.{name}.")
        return float(v)

    def field(self, dotted: str):
        v = self.ctx.c(dotted)
        if v is None:
            raise Unknown("undecidable", f"The contract has no {dotted}.")
        return v

    # -- survey index helpers
    @property
    def by_handle(self) -> dict:
        if self._by_handle is None:
            self._by_handle = {e["handle"]: e for e in self.index["entities"]}
        return self._by_handle

    def ground_levels(self) -> list:
        """D2: levels of role ground, with those of role contour when contours shape the terrain."""
        build = self.contours_shape_terrain()
        return [l for l in self.index["levels"] if l["role"] == "ground" or (build and l["role"] == "contour")]

    def contours_shape_terrain(self) -> bool:
        return self.ctx.c("survey.contours_use") in (None, "build")

    def reach(self) -> tuple[float, bool]:
        """D7: R and whether it comes from survey.line_level_reach_m."""
        r = self.ctx.c("survey.line_level_reach_m")
        if isinstance(r, (int, float)) and not isinstance(r, bool):
            return float(r), True
        return self.tol("horizontal_m"), False

    # -- scene helpers
    @property
    def offset(self) -> np.ndarray:
        return np.array(self.scene["origin_offset"], float)

    def features(self) -> list:
        if self._features is None:
            self._features = [f for f in self.scene.get("features", []) if isinstance(f, dict)]
        return self._features

    def feature_points(self, f) -> np.ndarray:
        """Scene points of a feature in the survey frame."""
        return np.array(f["geometry"]["points"], float).reshape(-1, 3) + self.offset

    def claims(self) -> dict:
        """handle -> features that claim it, in scene order."""
        out = defaultdict(list)
        for f in self.features():
            for h in f.get("source", {}).get("handles", []):
                out[norm_handle(h)].append(f)
        return out

    def E(self, f) -> list:
        """Drawing entities of a feature (D3)."""
        ents = self.model["entities"]
        return [ents[i] for i in self.model["features"].get(f["id"], [])]


# ---------------------------------------------------------------- off-site entities (D9)

def result_status(ctx: Ctx, evidence_name: str, cid: str):
    """Status of a criterion in another check's evidence file, or None when there is no record."""
    data, _ = try_json(ctx.evidence / evidence_name)
    if not isinstance(data, dict):
        return None
    rec = next((r for r in data.get("results") or [] if isinstance(r, dict) and r.get("id") == cid), None)
    return rec.get("status") if rec else None


class OffSite:
    """D9: which model-space entities of the survey are far from the site, near it or undecided.

    g2_passed: whether G2 passed. When it did not, the local origin cannot be relied on and no entity is off site."""

    def __init__(self, data: Data, g2_passed: bool):
        L = data.field("intake.max_origin_distance_m")
        if not isinstance(L, (int, float)) or isinstance(L, bool):
            raise Unknown("undecidable", "The contract's intake.max_origin_distance_m is not a number.")
        self.L, self.t = float(L), data.tol("horizontal_m")
        self.origin = data.offset[:2]
        self.g2_passed = bool(g2_passed)
        self.entries = [x for x in (data.scene.get("off_site") or []) if isinstance(x, dict)]
        self.listed = {}                      # handle -> index of the first off_site entry that lists it
        for k, x in enumerate(self.entries):
            for h in x.get("handles") or []:
                self.listed.setdefault(norm_handle(h), k)
        self.kind, self.d, self.at = {}, {}, {}
        for e in data.index["entities"]:
            pts = [q[:2] for q in (e.get("trace") or [])] + [q[:2] for q in (e.get("corners") or [])]
            if e.get("position"):
                pts.append(e["position"][:2])
            h = e["handle"]
            if not pts:
                self.kind[h] = "undecided"
                continue
            a = np.array(pts, float)
            r = np.hypot(a[:, 0] - self.origin[0], a[:, 1] - self.origin[1])
            k = int(np.argmax(r))
            self.d[h], self.at[h] = float(r[k]), pt(a[k])
            self.kind[h] = "far" if r[k] > self.L + self.t else "near" if r[k] <= self.L - self.t else "undecided"
        self.handles = set()
        if self.g2_passed:
            self.handles = {h for h, k in self.kind.items()
                            if k == "far" or (k == "undecided" and h in self.listed)}

    def __contains__(self, handle) -> bool:
        return handle in self.handles


def off_site(data: Data) -> OffSite:
    """D9 for a check other than check_intake.py: G2's status is read from evidence/intake.json."""
    return OffSite(data, result_status(data.ctx, "intake.json", "G2") == "pass")


# ---------------------------------------------------------------- plan geometry

def trace_coords(points, closed=False) -> np.ndarray:
    """Plan path as an (n, 2) array, with the first point repeated at the end of a closed path."""
    a = np.array([p[:2] for p in points], float).reshape(-1, 2)
    if closed and len(a) > 1 and not np.array_equal(a[0], a[-1]):
        a = np.vstack([a, a[:1]])
    return a


def line_of(points, closed=False):
    """shapely geometry of a plan path: a line, or a point when it has one position."""
    import shapely
    a = trace_coords(points, closed)
    if len(a) == 0:
        return None
    if len(a) == 1 or (np.ptp(a, axis=0) == 0).all():
        return shapely.Point(a[0])
    return shapely.LineString(a)


def seg_dist(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 0.0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / l2
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def point_seg_dist3(P: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Distances in 3D from points P (n, 3) to segment ab."""
    d = b - a
    l2 = float(d @ d)
    if l2 <= 0.0:
        return np.linalg.norm(P - a, axis=1)
    t = np.clip(((P - a) @ d) / l2, 0.0, 1.0)
    return np.linalg.norm(P - (a + t[:, None] * d), axis=1)


def chainage_along(coords: np.ndarray, xy) -> tuple[float, np.ndarray, float]:
    """Nearest point of a plan path to xy: (chainage, foot, plan distance)."""
    p = np.asarray(xy, float)[:2]
    if len(coords) == 1:
        return 0.0, coords[0], float(np.linalg.norm(p - coords[0]))
    a, b = coords[:-1], coords[1:]
    d = b - a
    l2 = (d * d).sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(l2 > 0, ((p - a) * d).sum(1) / np.where(l2 > 0, l2, 1.0), 0.0)
    t = np.clip(t, 0.0, 1.0)
    foot = a + t[:, None] * d
    dist = np.linalg.norm(foot - p, axis=1)
    i = int(np.argmin(dist))
    cum = np.concatenate([[0.0], np.cumsum(np.sqrt(l2))])
    return float(cum[i] + t[i] * math.sqrt(l2[i])), foot[i], float(dist[i])


def z_along(verts: np.ndarray, xy, th: float):
    """Z of a 3D polyline at the plan position xy, interpolated along it; None when it has no point within th."""
    ch, foot, dist = chainage_along(verts[:, :2], xy)
    if dist > th:
        return None
    if len(verts) == 1:
        return float(verts[0, 2])
    seg = np.linalg.norm(np.diff(verts[:, :2], axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    i = int(np.searchsorted(cum, ch, side="right") - 1)
    i = min(max(i, 0), len(seg) - 1)
    t = 0.0 if seg[i] <= 0 else (ch - cum[i]) / seg[i]
    return float(verts[i, 2] + t * (verts[i + 1, 2] - verts[i, 2]))


def signed_area(xy: np.ndarray) -> float:
    x, y = xy[:, 0], xy[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


# ---------------------------------------------------------------- terrain (D5)

class Terrain:
    """The model's terrain: sampling zT, drape points, edge matching and topology."""

    def __init__(self, model: dict, th: float):
        from scipy.spatial import cKDTree
        t = model["terrain"]
        self.th = th
        self.V = np.array(t["vertices"], float).reshape(-1, 3)
        self.T = np.array([x["v"] for x in t["triangles"]], int).reshape(-1, 3)
        self.interp = np.array([bool(x["interpolated"]) for x in t["triangles"]], bool)
        self.entity = [x["entity"] for x in t["triangles"]]
        n = len(self.T)
        A, B, C = (self.V[self.T[:, k]] for k in range(3)) if n else (np.zeros((0, 3)),) * 3
        self.A, self.B, self.C = A, B, C
        self.area2 = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
        self.plan_area = np.abs(self.area2) / 2.0
        self.centroid = (A + B + C) / 3.0 if n else np.zeros((0, 3))
        scale = np.maximum.reduce([np.abs(B - A)[:, :2].max(1), np.abs(C - A)[:, :2].max(1),
                                   np.full(n, 1e-30)]) if n else np.zeros(0)
        self.flat_ok = np.abs(self.area2) > 1e-12 * scale * scale     # has a plan area at all
        # plane gradient about corner A
        with np.errstate(divide="ignore", invalid="ignore"):
            gx = ((B[:, 2] - A[:, 2]) * (C[:, 1] - A[:, 1]) - (C[:, 2] - A[:, 2]) * (B[:, 1] - A[:, 1])) / self.area2
            gy = ((C[:, 2] - A[:, 2]) * (B[:, 0] - A[:, 0]) - (B[:, 2] - A[:, 2]) * (C[:, 0] - A[:, 0])) / self.area2
        self.gx, self.gy = np.nan_to_num(gx), np.nan_to_num(gy)
        self._rows = [(A[i, 0], A[i, 1], A[i, 2], B[i, 0], B[i, 1], C[i, 0], C[i, 1],
                       1.0 if self.area2[i] >= 0 else -1.0, self.gx[i], self.gy[i]) for i in range(n)]
        self._rows = [tuple(float(v) for v in row) for row in self._rows]
        self.kd2 = cKDTree(self.V[:, :2]) if len(self.V) else None
        self.kd3 = cKDTree(self.V) if len(self.V) else None
        # edges
        self.edge_tris = defaultdict(list)
        self.half = {}
        self.adj = defaultdict(set)
        for i, (a, b, c) in enumerate(self.T.tolist()):
            for u, v in ((a, b), (b, c), (c, a)):
                self.edge_tris[(u, v) if u < v else (v, u)].append(i)
                self.half[(u, v)] = i
                self.adj[u].add(v)
                self.adj[v].add(u)
        self.edges = np.array(sorted(self.edge_tris), int).reshape(-1, 2)
        self._edge_tree = None
        # grid over triangle boxes
        self.grid = defaultdict(list)
        if n:
            lo = np.minimum(np.minimum(A, B), C)[:, :2] - th
            hi = np.maximum(np.maximum(A, B), C)[:, :2] + th
            self.x0, self.y0 = float(lo[:, 0].min()), float(lo[:, 1].min())
            span = max(float(hi[:, 0].max()) - self.x0, float(hi[:, 1].max()) - self.y0, 1e-9)
            self.cell = max(span / max(1.0, math.sqrt(n)), 1e-9)
            ilo = np.floor((lo - [self.x0, self.y0]) / self.cell).astype(int)
            ihi = np.floor((hi - [self.x0, self.y0]) / self.cell).astype(int)
            for i in range(n):
                for gx_ in range(ilo[i, 0], ihi[i, 0] + 1):
                    for gy_ in range(ilo[i, 1], ihi[i, 1] + 1):
                        self.grid[(gx_, gy_)].append(i)

    def __len__(self):
        return len(self.T)

    # -- containment
    def _cands(self, x, y):
        if not len(self.T):
            return ()
        return self.grid.get((math.floor((x - self.x0) / self.cell), math.floor((y - self.y0) / self.cell)), ())

    def _depth(self, i, x, y) -> float:
        """Smallest signed distance to the three side lines: positive inside."""
        ax, ay, az, bx, by, cx, cy, s, gx, gy = self._rows[i]
        m = math.inf
        for (ux, uy, vx, vy) in ((ax, ay, bx, by), (bx, by, cx, cy), (cx, cy, ax, ay)):
            dx, dy = vx - ux, vy - uy
            ln = math.hypot(dx, dy)
            if ln <= 0.0:
                return -math.inf
            d = s * (dx * (y - uy) - dy * (x - ux)) / ln
            if d < m:
                m = d
        return m

    def _boundary_dist(self, i, x, y) -> float:
        ax, ay, az, bx, by, cx, cy, s, gx, gy = self._rows[i]
        return min(seg_dist(x, y, ax, ay, bx, by), seg_dist(x, y, bx, by, cx, cy), seg_dist(x, y, cx, cy, ax, ay))

    def containing(self, x, y) -> list:
        """Triangles whose plan projection contains the point, boundary included within th."""
        out = []
        for i in self._cands(x, y):
            if not self.flat_ok[i]:
                continue
            m = self._depth(i, x, y)
            if m >= 0.0 or (m >= -self.th * 4 and self._boundary_dist(i, x, y) <= self.th):
                out.append(i)
        return out

    def strictly_containing(self, x, y) -> list:
        """Triangles that contain the point further than th from their boundary."""
        return [i for i in self._cands(x, y) if self.flat_ok[i] and self._depth(i, x, y) > self.th]

    def plane(self, i, x, y) -> float:
        ax, ay, az, bx, by, cx, cy, s, gx, gy = self._rows[i]
        return az + gx * (x - ax) + gy * (y - ay)

    def zt(self, x, y):
        """zT: the terrain's elevation at a plan position, or None for 'outside'."""
        tris = self.containing(x, y)
        if not tris:
            return None
        return sum(self.plane(i, x, y) for i in tris) / len(tris)

    # -- drape points
    def edge_tree(self):
        if self._edge_tree is None:
            import shapely
            from shapely.strtree import STRtree
            if len(self.edges):
                seg = np.stack([self.V[self.edges[:, 0], :2], self.V[self.edges[:, 1], :2]], axis=1)
                self._edge_tree = STRtree(shapely.linestrings(seg))
            else:
                self._edge_tree = False
        return self._edge_tree

    def drape_params(self, P: np.ndarray, Q: np.ndarray) -> list:
        """For plan segments P[i] -> Q[i]: the sorted parameters in [0, 1] of the drape points.

        They are the two ends, every crossing of a terrain edge, and every terrain vertex on the segment."""
        import shapely
        P = np.asarray(P, float).reshape(-1, 2)
        Q = np.asarray(Q, float).reshape(-1, 2)
        n = len(P)
        extra = [[] for _ in range(n)]
        tree = self.edge_tree()
        if tree and n:
            segs = shapely.linestrings(np.stack([P, Q], axis=1))
            si, ei = tree.query(segs, predicate="dwithin", distance=self.th)
            if len(si):
                E0 = self.V[self.edges[ei, 0], :2]
                E1 = self.V[self.edges[ei, 1], :2]
                p = P[si]
                d = Q[si] - p
                e = E1 - E0
                w = E0 - p
                den = d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]
                ld = np.linalg.norm(d, axis=1)
                le = np.linalg.norm(e, axis=1)
                with np.errstate(divide="ignore", invalid="ignore"):
                    t = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den
                    s = (w[:, 0] * d[:, 1] - w[:, 1] * d[:, 0]) / den
                    eps = self.th / np.where(le > 0, le, 1.0)
                    ok = (np.abs(den) > 1e-12 * ld * le) & (t >= 0) & (t <= 1) & (s >= -eps) & (s <= 1 + eps)
                for k in np.nonzero(ok)[0]:
                    extra[si[k]].append(float(t[k]))
                l2 = ld * ld
                for Ept in (E0, E1):
                    with np.errstate(divide="ignore", invalid="ignore"):
                        tt = ((Ept - p) * d).sum(1) / l2
                        foot = p + tt[:, None] * d
                        ok2 = (l2 > 0) & (tt > 0) & (tt < 1) & (np.linalg.norm(Ept - foot, axis=1) <= self.th)
                    for k in np.nonzero(ok2)[0]:
                        extra[si[k]].append(float(tt[k]))
        out = []
        lens = np.linalg.norm(Q - P, axis=1)
        for i in range(n):
            ts = sorted([0.0, 1.0] + extra[i])
            keep = [ts[0]]
            for v in ts[1:]:
                if (v - keep[-1]) * lens[i] > 1e-7:
                    keep.append(v)
            if keep[-1] != 1.0:
                if len(keep) > 1 and (1.0 - keep[-1]) * lens[i] <= 1e-7:
                    keep[-1] = 1.0
                else:
                    keep.append(1.0)
            out.append(keep)
        return out

    # -- edge matching
    def matched(self, a, b, d: float) -> bool:
        """Segment ab is matched in the terrain within d (D5), distances in 3D."""
        if self.kd3 is None:
            return False
        a = np.asarray(a, float)
        b = np.asarray(b, float)
        length = float(np.linalg.norm(b - a))
        cand = self.kd3.query_ball_point((a + b) / 2.0, length / 2.0 + d)
        if not cand:
            return False
        cand = np.array(cand, int)
        Pc = self.V[cand]
        keep = cand[point_seg_dist3(Pc, a, b) <= d]
        if not len(keep):
            return False
        Pk = self.V[keep]
        start = set(keep[np.linalg.norm(Pk - a, axis=1) <= d].tolist())
        end = set(keep[np.linalg.norm(Pk - b, axis=1) <= d].tolist())
        if not start or not end:
            return False
        if start & end:
            return True
        allowed = set(keep.tolist())
        seen = set(start)
        queue = deque(start)
        while queue:
            u = queue.popleft()
            for v in self.adj[u]:
                if v in allowed and v not in seen:
                    if v in end:
                        return True
                    seen.add(v)
                    queue.append(v)
        return False

    # -- topology
    def topology(self, g: float, outlines: list) -> dict:
        """Boundary loops, holes, outer edges, long and open long triangles (D5).

        outlines: plan paths (closed) of the building outlines."""
        import shapely
        boundary = [(u, v) for (u, v), t in self.half.items()
                    if len(self.edge_tris[(u, v) if u < v else (v, u)]) == 1]
        bset = set(boundary)
        nxt = {}
        for (u, v) in boundary:
            t = self.half[(u, v)]
            cur_t = t
            tri = self.T[cur_t].tolist()
            w = tri[(tri.index(v) + 1) % 3]
            guard = 0
            while (v, w) not in bset and guard < 10000:
                guard += 1
                others = [k for k in self.edge_tris[(v, w) if v < w else (w, v)] if k != cur_t]
                if not others:
                    break
                cur_t = others[0]
                tri = self.T[cur_t].tolist()
                if v not in tri:
                    break
                w = tri[(tri.index(v) + 1) % 3]
            nxt[(u, v)] = (v, w) if (v, w) in bset else None
        loops, seen = [], set()
        for e0 in boundary:
            if e0 in seen:
                continue
            loop, e = [], e0
            while e is not None and e not in seen:
                seen.add(e)
                loop.append(e)
                e = nxt.get(e)
            verts = [u for u, v in loop]
            area = signed_area(self.V[verts, :2]) if len(verts) >= 3 else 0.0
            loops.append({"edges": loop, "vertices": verts, "area": area, "hole": area < 0.0,
                          "closed": e == e0})
        lines = [line_of(o, True) for o in outlines]
        lines = [ln for ln in lines if ln is not None]
        outer = set()
        for lp in loops:
            if lp["hole"]:
                continue
            for (u, v) in lp["edges"]:
                on_outline = False
                if lines:
                    pu, pv = shapely.Point(self.V[u, :2]), shapely.Point(self.V[v, :2])
                    on_outline = any(ln.distance(pu) <= self.th and ln.distance(pv) <= self.th for ln in lines)
                if not on_outline:
                    outer.add((u, v))
        sides = np.stack([np.linalg.norm((self.B - self.A)[:, :2], axis=1),
                          np.linalg.norm((self.C - self.B)[:, :2], axis=1),
                          np.linalg.norm((self.A - self.C)[:, :2], axis=1)], axis=1) if len(self.T) else np.zeros((0, 3))
        longest = sides.max(1) if len(self.T) else np.zeros(0)
        long = longest > g
        open_long = np.zeros(len(self.T), bool)
        queue = deque()
        for (u, v) in outer:
            t = self.half[(u, v)]
            if long[t] and not open_long[t]:
                open_long[t] = True
                queue.append(t)
        while queue:
            t = queue.popleft()
            a, b, c = self.T[t].tolist()
            for u, v in ((a, b), (b, c), (c, a)):
                for k in self.edge_tris[(u, v) if u < v else (v, u)]:
                    if k != t and long[k] and not open_long[k]:
                        open_long[k] = True
                        queue.append(k)
        return {"loops": loops, "outer_edges": outer, "long": long, "open_long": open_long, "longest": longest}


def groups_of_triangles(terrain: Terrain, ids) -> list:
    """Edge-connected groups among the given triangles, each with its centre and size."""
    ids = set(int(i) for i in ids)
    out, seen = [], set()
    for i in sorted(ids):
        if i in seen:
            continue
        grp, queue = [], deque([i])
        seen.add(i)
        while queue:
            t = queue.popleft()
            grp.append(t)
            a, b, c = terrain.T[t].tolist()
            for u, v in ((a, b), (b, c), (c, a)):
                for k in terrain.edge_tris[(u, v) if u < v else (v, u)]:
                    if k in ids and k not in seen:
                        seen.add(k)
                        queue.append(k)
        cen = terrain.centroid[grp].mean(0)
        out.append({"triangles": [f"triangle:{t}" for t in grp], "count": len(grp),
                    "centre": pt(cen[:2]), "plan_area_m2": r6(terrain.plan_area[grp].sum())})
    return out


# ---------------------------------------------------------------- the survey's own gap model (D5)

class GapModel:
    """Delaunay triangulation of the deciding set, with long and open as for the terrain. Reported only."""

    def __init__(self, xy: np.ndarray, g: float):
        from scipy.spatial import Delaunay
        self.ok = False
        xy = np.unique(np.asarray(xy, float).reshape(-1, 2), axis=0)
        if len(xy) < 3:
            return
        self.median = np.median(xy, axis=0)
        try:
            self.tri = Delaunay(xy - self.median)
        except Exception:
            return
        S = self.tri.simplices
        Pp = self.tri.points
        sides = np.stack([np.linalg.norm(Pp[S[:, i]] - Pp[S[:, (i + 1) % 3]], axis=1) for i in range(3)], axis=1)
        self.long = sides.max(1) > g
        self.open = np.zeros(len(S), bool)
        nb = self.tri.neighbors
        queue = deque(int(i) for i in np.nonzero(self.long & (nb == -1).any(1))[0])
        for i in queue:
            self.open[i] = True
        while queue:
            t = queue.popleft()
            for k in nb[t]:
                if k >= 0 and self.long[k] and not self.open[k]:
                    self.open[k] = True
                    queue.append(int(k))
        self.ok = True

    def classify(self, xy: np.ndarray) -> np.ndarray:
        """Per point: 'outside' (not in the surveyed region), 'gap' or 'surveyed'."""
        xy = np.asarray(xy, float).reshape(-1, 2)
        s = self.tri.find_simplex(xy - self.median)
        out = np.full(len(xy), "surveyed", dtype=object)
        out[s < 0] = "outside"
        inside = s >= 0
        out[inside & self.open[np.where(inside, s, 0)]] = "outside"
        out[inside & self.long[np.where(inside, s, 0)] & ~self.open[np.where(inside, s, 0)]] = "gap"
        return out


# ---------------------------------------------------------------- marks on lines (D7)

class Marker:
    """Finds the levels that mark a source line."""

    def __init__(self, levels: list, R: float):
        import shapely
        from shapely.strtree import STRtree
        self.levels = levels
        self.R = R
        self.xy = np.array([[l["x"], l["y"]] for l in levels], float).reshape(-1, 2)
        self.tree = STRtree(shapely.points(self.xy)) if len(levels) else None

    def marks(self, entity: dict) -> list:
        """Marks on a source entity's trace, ordered by chainage."""
        if self.tree is None or not entity.get("trace"):
            return []
        coords = trace_coords(entity["trace"], entity.get("closed", False))
        ln = line_of(entity["trace"], entity.get("closed", False))
        idx = self.tree.query(ln, predicate="dwithin", distance=self.R)
        out = []
        for i in sorted(int(k) for k in idx):
            ch, foot, dist = chainage_along(coords, self.xy[i])
            if dist <= self.R:
                out.append({"level": self.levels[i], "chainage": ch, "foot": [float(foot[0]), float(foot[1])],
                            "distance": dist})
        out.sort(key=lambda m: m["chainage"])
        return out


# ---------------------------------------------------------------- joining scene and drawing (D3)

class VertexIndex:
    """Every vertex of the drawing's entities that are not terrain, for matching scene points."""

    def __init__(self, model: dict, th: float, lm: float):
        from scipy.spatial import cKDTree
        self.th, self.lm = th, lm
        ent, pos, xyz = [], [], []
        for e in model["entities"]:
            if e.get("layer_class") == "terrain":
                continue
            for k, v in enumerate(e.get("vertices") or []):
                ent.append(e["i"])
                pos.append(k)
                xyz.append(v)
        self.ent = np.array(ent, int)
        self.pos = np.array(pos, int)
        self.xyz = np.array(xyz, float).reshape(-1, 3)
        self.kd = cKDTree(self.xyz[:, :2]) if len(self.xyz) else None

    def matches(self, points: np.ndarray, entities: set) -> list:
        """For each point: {entity index: set of vertex positions} among the given entities (D3 matching)."""
        out = []
        if self.kd is None:
            return [{} for _ in points]
        hits = self.kd.query_ball_point(points[:, :2], self.th)
        for p, hs in zip(points, hits):
            m = defaultdict(set)
            for h in hs:
                if self.ent[h] in entities and abs(self.xyz[h, 2] - p[2]) <= self.lm:
                    m[int(self.ent[h])].add(int(self.pos[h]))
            out.append(m)
        return out


def scene_segments(points: np.ndarray, polygon: bool) -> list:
    """Index pairs of the scene segments: consecutive points with different plan positions (D3)."""
    n = len(points)
    pairs = [(i, i + 1) for i in range(n - 1)]
    if polygon and n > 2:
        pairs.append((n - 1, 0))
    return [(i, j) for i, j in pairs if not np.array_equal(points[i, :2], points[j, :2])]


def realised(data: Data, vindex: VertexIndex, f: dict) -> dict:
    """D3 'realised' for one scene feature.

    Returns {"empty": bool, "segments": n, "missing": [(i, j)], "faces": {(i, j): [entity indices]}}."""
    ents = data.model["entities"]
    ids = data.model["features"].get(f["id"], [])
    out = {"empty": not ids, "segments": 0, "missing": [], "faces": {}}
    if not ids:
        return out
    pts = data.feature_points(f)
    gtype = f["geometry"]["type"]
    m = vindex.matches(pts, set(ids))
    if gtype == "point":
        out["segments"] = len(pts)
        for i in range(len(pts)):
            if not any(ents[e]["type"] == "POINT" for e in m[i]):
                out["missing"].append((i, i))
        return out
    upright = f["class"] in UPRIGHT
    segs = scene_segments(pts, gtype == "polygon")
    out["segments"] = len(segs)
    for (i, j) in segs:
        found = []
        for e in set(m[i]) & set(m[j]):
            ent = ents[e]
            if upright:
                if ent["type"] == "3DFACE":
                    found.append(e)
            elif ent["type"] == "POLYLINE":
                k = len(ent["vertices"])
                for a in m[i][e]:
                    for b in m[j][e]:
                        if abs(a - b) == 1 or (ent.get("closed") and abs(a - b) == k - 1 and k > 2):
                            found.append(e)
                            break
                    if found and found[-1] == e:
                        break
        if found:
            out["faces"][(i, j)] = found
        else:
            out["missing"].append((i, j))
    return out


def match_triangles(data: Data, terrain: Terrain, lm: float) -> dict:
    """L7 condition (3): scene triangles against drawing triangles by their three matching corners.

    Returns scene_to_drawing (list: drawing triangle index or None), drawing_to_scene (same, reversed)."""
    sv = np.array(data.scene["terrain"].get("vertices", []), float).reshape(-1, 3) + data.offset
    st = data.scene["terrain"].get("triangles", [])
    vmap = np.full(len(sv), -1, int)
    if terrain.kd2 is not None and len(sv):
        hits = terrain.kd2.query_ball_point(sv[:, :2], terrain.th)
        for i, hs in enumerate(hits):
            best, bd = -1, math.inf
            for h in hs:
                dz = abs(terrain.V[h, 2] - sv[i, 2])
                if dz <= lm:
                    dd = math.hypot(*(terrain.V[h, :2] - sv[i, :2])) + dz
                    if dd < bd:
                        best, bd = h, dd
            vmap[i] = best
    drawing = defaultdict(list)
    for k, tri in enumerate(terrain.T.tolist()):
        drawing[tuple(sorted(tri))].append(k)
    used = defaultdict(int)
    s2d = []
    for tri in st:
        ids = [int(vmap[v]) if 0 <= v < len(vmap) else -1 for v in tri]
        key = tuple(sorted(ids))
        if -1 in ids or used[key] >= len(drawing.get(key, [])):
            s2d.append(None)
        else:
            s2d.append(drawing[key][used[key]])
            used[key] += 1
    d2s = [None] * len(terrain.T)
    for s, d in enumerate(s2d):
        if d is not None:
            d2s[d] = s
    return {"scene_to_drawing": s2d, "drawing_to_scene": d2s}


def level_tree(levels: list):
    from scipy.spatial import cKDTree
    xy = np.array([[l["x"], l["y"]] for l in levels], float).reshape(-1, 2)
    return (cKDTree(xy) if len(xy) else None), xy


def main_guard(fn):
    """Exit 0 when the evidence file was written, 1 otherwise."""
    try:
        fn()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        sys.exit(1)
    sys.exit(0)
