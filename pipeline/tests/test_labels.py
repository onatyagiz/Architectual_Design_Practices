"""Heights from the labels beside walls, fences and hedges (REQ-017, REQ-039)."""

from __future__ import annotations

import pytest
import yaml

from survey2scene.features import Feature, label_heights, runs
from survey2scene.intake import Entity
from survey2scene.labels import Match, read, settle, tops


def label(handle: str, text: str, at: tuple[float, float]) -> Match:
    kind, value = read(text)
    return Match(Entity(handle, "TEXT", "T", points=[(at[0], at[1], 0.0)], text=text), kind, value, 0, 0.2, at)


def wall(name: str, points: list[tuple[float, float, float]], marks=()) -> Feature:
    f = Feature(name, "wall", [name], "WALL", "exact", 1.0, "polyline", [p[:2] for p in points], points=list(points),
                dims={"height": {"value": 1.8, "provenance": "assumed", "source": "contract:defaults.wall_height_m"}})
    f.marks = list(marks)
    return f


@pytest.mark.parametrize("text, expected", [
    ("Brick Wall 2.00mh", ("height", 2.0)),
    ("0.6mh", ("height", 0.6)),
    ("CBF 1.25H", ("height", 1.25)),
    ("HEDGE 5mH", ("height", 5.0)),
    ("H=1.8", ("height", 1.8)),
    ("1.8m high", ("height", 1.8)),
    ("CBF 86.19m", ("metres", 86.19)),
    ("Low Wall 82.93m", ("metres", 82.93)),
    ("Eaves=85.3m", None),             # names the level of something else
    ("Overhead Cable=84.45m", None),
    ("78.76", None),                   # a bare number is a level, not a label
    ("Barn 3", None),
    ("0.19/7", None),
    ("Pipe 0.3m dia", None),
    ("GRASS", None),
])
def test_what_a_text_says_about_a_height(text, expected):
    assert read(text) == expected


def test_the_ground_at_the_line_tells_a_level_of_the_top_from_a_height():
    assert settle("metres", 86.19, 84.4, 6.0) == ("top_level", 86.19)
    assert settle("metres", 1.8, 84.4, 6.0) == ("height", 1.8)
    assert settle("height", 2.0, 84.4, 6.0) == ("height", 2.0)
    # neither: too far above the ground to be the top, too large to be a height
    assert isinstance(settle("metres", 95.0, 84.4, 6.0), str)
    # both: a site whose ground is close to the datum
    assert isinstance(settle("metres", 1.8, 1.0, 6.0), str)
    assert isinstance(settle("height", 12.0, 84.4, 6.0), str)


def test_the_top_runs_evenly_between_two_heights_and_holds_beyond_them():
    foot = [(0.0, 0.0, 10.0), (10.0, 0.0, 10.0), (20.0, 0.0, 12.0)]
    marks = [label("A", "Wall 1.0mh", (5.0, 0.2)), label("B", "Wall 2.0mh", (15.0, 0.2))]
    points, top, chain, record, unread, problems = tops(foot, marks, 6.0, 0.001)
    # the line gains a point at each label
    assert points == [(0.0, 0.0, 10.0), (5.0, 0.0, 10.0), (10.0, 0.0, 10.0), (15.0, 0.0, 11.0), (20.0, 0.0, 12.0)]
    assert chain == [0.0, 5.0, 10.0, 15.0, 20.0]
    assert top == [11.0, 11.0, 11.5, 13.0, 14.0]
    assert [(r["handle"], r["kind"], r["value"], r["height"]) for r in record] == [("A", "height", 1.0, 1.0), ("B", "height", 2.0, 2.0)]
    assert unread == [] and problems == []


def test_between_two_levels_of_the_top_the_top_is_a_straight_run_of_level():
    foot = [(0.0, 0.0, 10.0), (10.0, 0.0, 10.5), (20.0, 0.0, 10.0)]
    marks = [label("A", "Brick Wall 12.00m", (0.0, 0.2)), label("B", "Brick Wall 12.40m", (20.0, 0.2))]
    points, top, _chain, record, _unread, problems = tops(foot, marks, 6.0, 0.001)
    assert points == foot                       # the labels mark points the line already has
    assert top == [12.0, 12.2, 12.4]            # not 10.5 + 2.2: the coping is straight over a rise in the ground
    assert [(r["kind"], r["height"]) for r in record] == [("top_level", 2.0), ("top_level", 2.4)]
    assert problems == []


def test_a_straight_top_that_would_pass_below_the_ground_follows_the_ground_instead():
    foot = [(0.0, 0.0, 10.0), (10.0, 0.0, 13.0), (20.0, 0.0, 10.0)]
    marks = [label("A", "Fence 11.00m", (0.0, 0.2)), label("B", "Fence 11.00m", (20.0, 0.2))]
    _points, top, _chain, _record, _unread, problems = tops(foot, marks, 6.0, 0.001)
    assert top == [11.0, 14.0, 11.0]
    assert len(problems) == 1 and "below the ground" in problems[0]


def test_a_label_that_cannot_be_read_and_a_second_label_at_one_point_are_not_used():
    foot = [(0.0, 0.0, 10.0), (20.0, 0.0, 10.0)]
    near = label("A", "Wall 1.5mh", (5.0, 0.1))
    near.distance = 0.1
    far = label("B", "Wall 2.5mh", (5.0, 0.4))
    far.distance = 0.4
    odd = label("C", "Wall 40.00m", (12.0, 0.2))
    _points, top, _chain, record, unread, _problems = tops(foot, [far, odd, near], 6.0, 0.001)
    assert [r["handle"] for r in record] == ["A"]
    assert top == [11.5, 11.5, 11.5]
    assert sorted((t.handle, why.split(":")[0][:22]) for t, why in unread) == [
        ("B", "a label nearer the lin"), ("C", "is neither a height up")]


def test_a_label_on_one_line_of_a_wall_gives_the_whole_run_its_height():
    """A wall drawn as three lines end to end, the middle one backwards, with
    a label on the first and on the last. A fourth line branches off."""
    a = wall("a", [(0.0, 0.0, 10.0), (10.0, 0.0, 10.0)], [label("A", "Wall 1.0mh", (0.0, 0.2))])
    b = wall("b", [(20.0, 0.0, 10.0), (10.0, 0.0, 10.0)])
    c = wall("c", [(20.0, 0.0, 10.0), (30.0, 0.0, 10.0)], [label("C", "Wall 2.5mh", (30.0, 0.2))])
    d = wall("d", [(30.0, 0.0, 10.0), (30.0, 10.0, 10.0)])
    e = wall("e", [(30.0, 0.0, 10.0), (40.0, 0.0, 10.0)])
    feats = [a, b, c, d, e]
    found = sorted(tuple(f.id for f, _back in run) for run in runs(feats, 0.001))
    assert found == [("a", "b", "c"), ("d",), ("e",)]     # three lines end at (30, 0): the run stops there
    problems: list[str] = []
    assert label_heights(feats, 6.0, 0.001, problems) == [] and problems == []
    assert a.tops == [11.0, 11.5] and c.tops == [12.0, 12.5]
    assert b.points == [(20.0, 0.0, 10.0), (10.0, 0.0, 10.0)] and b.tops == [12.0, 11.5]   # in its own direction
    for f in (a, b, c):
        assert "height" not in f.dims and f.height_run == ["a", "b", "c"]
    assert [m["handle"] for m in a.height_marks] == ["A"] and b.height_marks == [] and a.handles == ["a", "A"]
    # past the junction nothing is known: the contract default stays, marked as assumed
    for f in (d, e):
        assert f.tops is None and f.dims["height"]["provenance"] == "assumed"


def test_the_fence_note_is_read_wherever_the_survey_sits(make_job):
    """The note is found from the points along its baseline. On a survey on a
    national grid those points have to move to the local origin with the
    rest, or no label is ever beside its line."""
    job = make_job("far", shift=(368000.0, 132000.0), stage1=True, levels="text",
                   assign=("MISC-STUFF=ignore", "LEVELS-PATH=spot_level", "LEVELS-COPING=top_level",
                           "DRAIN-RUN=draped"))
    assert job.build() == 0
    scene, log = job.scene(), job.log()
    fence = next(f for f in scene["features"] if f["class"] == "fence")
    note = job.info["features"]["fence_note"]
    assert [m["handle"] for m in fence["height_marks"]] == [note] and note in fence["source"]["handles"]
    assert "height" not in fence["dimensions"]
    assert all(abs(t - p[2] - 1.25) < 1e-6 for t, p in zip(fence["geometry"]["tops"], fence["geometry"]["points"]))
    heights = next(s for s in log["stages"] if s["stage"] == "heights")
    assert heights["labels_used"] == 1 and heights["labels_not_used"] == 0
    assert not any(d.startswith(fence["id"] + ":height") for d in log["assumed_dimensions"])
    # the first stage told the user so, before the build
    report = yaml.safe_load((job.path / "height-labels.yaml").read_text())["height_labels"]
    row = next(r for r in report if r["layer"] == "ANNOT")
    assert row["height_above_ground"] == 1 and row["beside"] == {"fence": 1} and row["used_by_the_build"] is True
