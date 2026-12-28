"""Heights written as text beside a wall, a fence or a hedge.

A surveyor writes the height of a wall or fence as a label beside its line.
The label can be on any layer: a layer of its own, a general label layer, a
layer of levels. Two things make a text a height label: what it says, and
where it lies.

What it says. A number followed by `mh`, `h` or `high`, or after `H`, `HT`,
`HGT` or `HEIGHT`, is a height above the ground at that spot. A number
followed by `m` alone is either that, or the level of the top measured from
the datum like a spot level; which one is settled by the ground at the foot
of the line (`settle`). A text of the form `name = number` names a level of
something else (eaves, ridge, cable) unless the name is a word for height. A
bare number is not a label: on a level layer it is a level.

Where it lies. Within the reach the contract gives of the line of a wall,
fence or hedge, measured from the nearest point of the text's baseline.

The same reading is used twice: by the first stage, to report to the user
what each layer holds before the layer map is confirmed, and by the build.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

import shapely

from .intake import CURVE_TYPES, TEXT_TYPES, Entity, ring

HOSTS = {"fence", "hedge", "wall", "retaining_wall"}
HEIGHT_TAGS = {"HEIGHT", "HT", "H", "HGT"}

_NUM = r"([0-9]+(?:\.[0-9]+)?)"
HEIGHT_TEXT = re.compile(rf"(?i)\b(?:H|HT|HGT|HEIGHT)\s*[=:]?\s*{_NUM}")
HEIGHT_SUFFIX = re.compile(rf"(?i)(?<![0-9.]){_NUM}\s*m?\s*H(?:IGH)?\b")
METRES = re.compile(rf"(?i)(?<![0-9.]){_NUM}\s*m(?![a-z])")
NAMED = re.compile(r"^\s*([A-Za-z][A-Za-z ./-]*?)\s*=\s*[-+]?[0-9]")
# a number with a unit that measures something other than a height or a level
OTHER_MEASURE = re.compile(r"(?i)\b(?:dia|diameter|wide|width|deep|depth|girth|spread|span|long|length)\b|[ø/]")


def read(text: str | None) -> tuple[str, float] | None:
    """("height", n) for a height above the ground, ("metres", n) for a number
    in metres that is a height or a level, None for a text that states neither.
    The number is as written; the caller converts it to metres."""
    if not text:
        return None
    named = NAMED.match(text)
    if named and named.group(1).strip().upper() not in HEIGHT_TAGS:
        return None
    m = HEIGHT_SUFFIX.search(text) or HEIGHT_TEXT.search(text)
    if m:
        return "height", float(m.group(1))
    if OTHER_MEASURE.search(text):
        return None
    m = METRES.search(text)
    return ("metres", float(m.group(1))) if m else None


def settle(kind: str, value: float, ground: float | None, max_height: float) -> tuple[str, float] | str:
    """Decide what a label's number is, in metres: ("height", height above the
    ground) or ("top_level", level of the top). `ground` is the level of the
    ground at the foot of the line beside the label. A reason, as text, when
    the number cannot be either or could be both."""
    if kind == "height":
        if 0 < value <= max_height:
            return "height", value
        return f"states a height outside 0 to {max_height:g} m"
    as_level = ground is not None and 0 < value - ground <= max_height
    as_height = 0 < value <= max_height
    if as_level and as_height:
        return "could be a height or the level of the top: the ground here is close to the datum"
    if as_level:
        return "top_level", value
    if as_height:
        return "height", value
    return (f"is neither a height up to {max_height:g} m nor a level up to {max_height:g} m "
            "above the ground at the line")


def wording(text: str) -> str:
    """A label with its numbers replaced by #, to count labels of one form."""
    return re.sub(r"[0-9]+(?:\.[0-9]+)?", "#", text.strip())


def anchors(t: Entity) -> list[tuple[float, float]]:
    return t.anchors or [t.xy]


@dataclass
class Match:
    text: Entity
    kind: str                       # "height" or "metres", as read
    value: float                    # metres
    host: int                       # index into the lines given
    distance: float
    at: tuple[float, float]         # the point of the text nearest the line


def match(texts: list[Entity], lines: list, classes: list[str], reach: float,
          factor: float) -> tuple[list[Match], list[Entity]]:
    """Give each text that states a height the nearest line within `reach`.
    A label that says hedge goes to a hedge, and no other label does. Returns
    the matches and the texts that state a height with no line beside them.
    Several labels may go to one line."""
    found: list[Match] = []
    alone: list[Entity] = []
    tree = shapely.STRtree(lines) if lines else None
    for t in texts:
        got = read(t.text)
        if not got or not t.points:
            continue
        wants_hedge = "HEDGE" in t.text.upper()
        best: Match | None = None
        for a in anchors(t):
            pt = shapely.Point(a)
            for i in (tree.query(pt.buffer(reach)) if tree is not None else []):
                i = int(i)
                if (classes[i] == "hedge") != wants_hedge:
                    continue
                d = float(lines[i].distance(pt))
                if d <= reach and (best is None or (d, i) < (best.distance, best.host)):
                    best = Match(t, got[0], got[1] * factor, i, d, a)
        if best:
            found.append(best)
        else:
            alone.append(t)
    return found, alone


def report(entities: list[Entity], reach: float, max_height: float, factor: float, ground_near) -> list[dict]:
    """What each layer holds in height labels, for the first stage. One row
    per layer that holds any text stating a height: how many lie beside a
    wall, fence or hedge and read as a height above the ground or as the
    level of the top, how many cannot be settled, how many lie beside
    nothing, the class of line they lie beside, and the forms of wording.
    `ground_near(x, y)` gives the level of the nearest ground level, or None.
    Classes are those of the layer map as proposed."""
    hosts = [e for e in entities if e.cls in HOSTS and e.dxftype in CURVE_TYPES and len(ring(e)) >= 2]
    lines = [shapely.LineString([(p[0], p[1]) for p in ring(e)] + ([ring(e)[0][:2]] if e.closed else []))
             for e in hosts]
    texts = [e for e in entities if e.dxftype in TEXT_TYPES and e.text]
    found, alone = match(texts, lines, [e.cls for e in hosts], reach, factor)
    rows: dict[str, dict] = {}

    def row(t: Entity) -> dict:
        return rows.setdefault(t.layer, {
            "layer": t.layer, "class": t.cls, "height_above_ground": 0, "level_of_top": 0, "not_settled": 0,
            "beside_nothing": 0, "beside": Counter(), "wording": Counter(), "used_by_the_build": t.cls != "ignore"})

    for m in found:
        r = row(m.text)
        got = settle(m.kind, m.value, ground_near(*m.at), max_height)
        if isinstance(got, str):
            r["not_settled"] += 1
        else:
            r["height_above_ground" if got[0] == "height" else "level_of_top"] += 1
            r["beside"][hosts[m.host].cls] += 1
        r["wording"][wording(m.text.text)] += 1
    for t in alone:
        r = row(t)
        r["beside_nothing"] += 1
        r["wording"][wording(t.text)] += 1
    out = []
    for r in sorted(rows.values(), key=lambda r: r["layer"]):
        r["beside"] = dict(sorted(r["beside"].items()))
        r["wording"] = dict(r["wording"].most_common(8))
        out.append(r)
    return out


def tops(points: list[tuple[float, float, float]], marks: list[Match], max_height: float, snap: float,
         ) -> tuple[list[tuple[float, float, float]], list[float] | None, list[float], list[dict],
                    list[tuple[Entity, str]], list[str]]:
    """The top of a wall, fence or hedge from the labels beside it.

    `points` is the foot of the whole run, on the ground. Each label marks a
    height at the point of the line nearest to it; the line gains a point
    there unless one is within `snap`. Between two labels the top runs evenly
    from one to the other along the line: between two levels of the top it
    is a straight run of level; otherwise the height above the ground runs
    evenly. Before the first label and after the last the height above the
    ground stays as that label gives it.

    Returns the points, the level of the top at each (None when no label
    could be used), the distance of each along the line, a record of each
    label used (`s` is its distance along the line), the labels not used with
    the reason, and problems for the build log."""
    plan = [(p[0], p[1]) for p in points]
    chain = [0.0]
    for a, b in zip(plan, plan[1:]):
        chain.append(chain[-1] + math.dist(a, b))
    if len(points) < 2 or chain[-1] <= 0:
        return points, None, chain, [], [(m.text, "the line beside it has no length") for m in marks], []
    line = shapely.LineString(plan)

    def foot(s: float) -> tuple[float, tuple[float, float, float], bool]:
        """Chainage and point of the line at s, and whether the line has to gain that point."""
        for i, c in enumerate(chain):
            if abs(c - s) <= snap:
                return c, points[i], False
        i = min(max(k for k, c in enumerate(chain) if c <= s), len(points) - 2)
        t = (s - chain[i]) / (chain[i + 1] - chain[i])
        a, b = points[i], points[i + 1]
        return s, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])), True

    used: list[dict] = []
    unread: list[tuple[Entity, str]] = []
    for m in sorted(marks, key=lambda m: (m.distance, m.text.handle)):
        s, p, added = foot(float(line.project(shapely.Point(m.at))))
        got = settle(m.kind, m.value, p[2], max_height)
        if isinstance(got, str):
            unread.append((m.text, got))
        elif any(abs(u["s"] - s) <= snap for u in used):
            unread.append((m.text, "a label nearer the line marks the same point of it"))
        else:
            kind, value = got
            used.append({"s": s, "point": p, "added": added, "kind": kind, "value": value,
                         "height": value if kind == "height" else value - p[2], "text": m.text})
    if not used:
        return points, None, chain, [], unread, []
    used.sort(key=lambda u: u["s"])

    # the line with a point at every label; the sort is stable, so the line's own points keep their order
    rows = sorted([(c, p) for c, p in zip(chain, points)] + [(u["s"], u["point"]) for u in used if u["added"]],
                  key=lambda r: r[0])
    problems: list[str] = []
    straight: list[bool] = []          # for each pair of labels in turn: the top is a straight run of level
    for a, b in zip(used, used[1:]):
        level = a["kind"] == b["kind"] == "top_level"
        if level:
            span = b["s"] - a["s"]
            below = [1 for s, p in rows if a["s"] <= s <= b["s"]
                     and a["value"] + (s - a["s"]) / span * (b["value"] - a["value"]) <= p[2]]
            if below:
                level = False
                problems.append(f"between the labels {a['text'].handle} and {b['text'].handle} a straight run of "
                                "the top would pass below the ground; the height above the ground is run "
                                "between them instead")
        straight.append(level)

    def top(s: float, z: float) -> float:
        if s <= used[0]["s"]:
            return z + used[0]["height"]
        if s >= used[-1]["s"]:
            return z + used[-1]["height"]
        k = max(i for i, u in enumerate(used) if u["s"] <= s)
        a, b = used[k], used[k + 1]
        t = (s - a["s"]) / (b["s"] - a["s"])
        if straight[k]:
            return a["value"] + t * (b["value"] - a["value"])
        return z + a["height"] + t * (b["height"] - a["height"])

    record = [{"handle": u["text"].handle, "layer": u["text"].layer, "text": u["text"].text, "kind": u["kind"],
               "value": round(float(u["value"]), 6), "point": [round(float(c), 6) for c in u["point"]],
               "height": round(float(u["height"]), 6), "s": u["s"]} for u in used]
    return ([tuple(float(c) for c in r[1]) for r in rows], [round(float(top(s, p[2])), 6) for s, p in rows],
            [r[0] for r in rows], record, unread, problems)
