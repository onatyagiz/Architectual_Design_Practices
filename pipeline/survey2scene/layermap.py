"""Classification of survey entities by a layer map (REQ-010 to REQ-012).

The rule engine is the one the evaluator specification describes: block
rules first, then layer rules, in file order, first match wins. Names are
compared upper-cased with spaces and underscores replaced by "-".
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

import yaml

from .intake import Entity, Survey, ring

# spot_level: ground levels, which shape the terrain. top_level: levels on top
# of a feature (a wall coping), which never do.
TERRAIN_CLASSES = {"contour_major", "contour_minor", "spot_level", "top_level", "breakline"}
# draped: not modelled; its points and lines are laid on the finished terrain.
FEATURE_CLASSES = {
    "building", "wall", "retaining_wall", "fence", "hedge", "tree",
    "road", "kerb", "paving", "water", "boundary", "service",
    "step", "bank", "draped",
}
# note: annotation, never modelled; heights written on it are read.
# level_layer: a layer of levels whose role nobody has chosen yet. A name that
# says "levels" does not say whether they are ground levels, so a build stops
# until each such layer is made spot_level, top_level or ignore.
KNOWN_CLASSES = TERRAIN_CLASSES | FEATURE_CLASSES | {"ignore", "note", "level_layer"}


def normalise(name: str) -> str:
    return name.upper().replace(" ", "-").replace("_", "-")


def _match(name: str, rules: list[dict]) -> tuple[str, str] | None:
    n = normalise(name)
    for rule in rules or []:
        kind = rule.get("match")
        names = [normalise(x) for x in rule.get("layers", rule.get("names", rule.get("any", [])))]
        for token in names:
            if (
                (kind == "exact" and n == token)
                or (kind == "prefix" and n.startswith(token))
                or (kind == "keyword" and token in n)
            ):
                return rule["class"], f"{kind}:{token}"
    return None


class LayerMap:
    def __init__(self, data: dict, path: Path | None = None):
        self.data = data
        self.path = path
        self.rules = data.get("rules", [])
        self.block_rules = data.get("block_rules", [])
        self.heuristics = data.get("geometric_heuristics", [])
        used = {r["class"] for r in self.rules + self.block_rules + self.heuristics}
        unknown = sorted(used - KNOWN_CLASSES)
        if unknown:
            raise ValueError(f"layer map uses unknown classes: {', '.join(unknown)}")

    @classmethod
    def load(cls, path: Path) -> "LayerMap":
        return cls(yaml.safe_load(path.read_text()), path)

    def derive(self, ent: Entity) -> tuple[str, str, float]:
        if ent.block:
            hit = _match(ent.block, self.block_rules)
            if hit:
                return hit[0], f"block:{hit[1]}", 1.0
        hit = _match(ent.layer, self.rules)
        if hit:
            return hit[0], f"layer:{hit[1]}", 1.0
        return "unresolved", "", 0.0


def _polygon_area(pts) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


def _right_angled(pts, tol_deg: float) -> bool:
    n = len(pts)
    if n < 4:
        return False
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        v1 = (a[0] - b[0], a[1] - b[1])
        v2 = (c[0] - b[0], c[1] - b[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 == 0 or l2 == 0:
            return False
        cos = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        angle = math.degrees(math.acos(cos))
        if min(abs(angle - 90), abs(angle - 180)) > tol_deg:
            return False
    return True


def _apply_heuristics(entities: list[Entity], heuristics: list[dict]) -> None:
    """Classify entities no rule matched. Confidence stays below 1."""
    unresolved = [e for e in entities if e.cls == "unresolved"]
    for h in heuristics:
        hid = h.get("id")
        if hid == "right_angled_closed_polyline":
            for e in unresolved:
                if e.cls != "unresolved" or e.dxftype not in ("LWPOLYLINE", "POLYLINE"):
                    continue
                if e.closed and _polygon_area(e.points) >= h.get("min_area_m2", 10.0) and _right_angled(
                    e.points, h.get("angle_tolerance_deg", 10.0)
                ):
                    e.cls, e.rule, e.confidence = h["class"], f"heuristic:{hid}", h["confidence"]
        elif hid == "concentric_circles":
            circles = [e for e in unresolved if e.cls == "unresolved" and e.dxftype == "CIRCLE"]
            lo, hi = h.get("min_radius_m", 0.1), h.get("max_inner_radius_m", 1.0)
            for inner in circles:
                if not lo <= inner.radius <= hi:
                    continue
                for outer in circles:
                    if outer is inner or outer.radius <= inner.radius or outer.layer != inner.layer:
                        continue
                    if math.dist(inner.xy, outer.xy) < inner.radius:
                        for e in (inner, outer):
                            e.cls, e.rule, e.confidence = h["class"], f"heuristic:{hid}", h["confidence"]


def classify(survey: Survey, layer_map: LayerMap) -> None:
    """Set cls, rule and confidence on every entity. Exactly one class each."""
    for ent in survey.entities:
        ent.cls, ent.rule, ent.confidence = layer_map.derive(ent)
    _apply_heuristics(survey.entities, layer_map.heuristics)


def summarise(survey: Survey, layer_map: LayerMap) -> list[dict]:
    """One row per layer (and per block name) with the class a rule gives it."""
    rows: dict[tuple[str, str], dict] = {}
    for ent in survey.entities:
        cls, rule, _ = layer_map.derive(ent)
        key = ("block", ent.block) if rule.startswith("block:") else ("layer", ent.layer)
        row = rows.setdefault(key, {"kind": key[0], "name": key[1], "class": cls, "rule": rule,
                                    "entities": 0, "types": Counter()})
        row["entities"] += 1
        row["types"][ent.dxftype] += 1
    out = []
    for row in sorted(rows.values(), key=lambda r: (r["class"] == "unresolved", r["kind"], r["name"])):
        row["types"] = dict(sorted(row["types"].items()))
        out.append(row)
    return out


def propose(survey: Survey, profile: LayerMap, surveyor: str, profile_path: str) -> dict:
    """A job layer map: the profile's rules plus a summary for the user to confirm."""
    data = dict(profile.data)
    data["surveyor"] = surveyor or data.get("surveyor", "")
    data["based_on"] = profile_path
    data["confirmed"] = False
    summary = summarise(survey, profile)
    data["summary"] = summary
    data["unresolved_layers"] = [r["name"] for r in summary if r["class"] == "unresolved"]
    return data


def assign(data: dict, assignments: dict[str, str]) -> dict:
    """Put exact rules for the named layers ahead of every other rule. A name
    is also matched against block names, because a block rule is tried before
    a layer rule and would otherwise keep its hold on the layer's blocks."""
    unknown = sorted(set(assignments.values()) - (KNOWN_CLASSES - {"level_layer"}))
    if unknown:
        raise ValueError(f"unknown classes: {', '.join(unknown)}")
    extra = [{"match": "exact", "layers": [layer], "class": cls} for layer, cls in assignments.items()]
    blocks = [{"match": "exact", "names": [name], "class": cls} for name, cls in assignments.items()]
    data = dict(data)
    data["rules"] = extra + list(data.get("rules", []))
    data["block_rules"] = blocks + list(data.get("block_rules", []))
    return data
