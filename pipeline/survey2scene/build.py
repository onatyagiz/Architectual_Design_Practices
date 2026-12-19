"""Run the stages in order and write the scene file and build log."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import jsonschema
import numpy as np

from . import StopBuild, __version__
from .contract import load_contract, load_schema
from .features import Breakline, collect, finish, load_schedule, stitch
from .intake import read_survey
from .layermap import LayerMap, classify
from .levels import check_interval, join_contours, recover, resample
from .params import Params
from .tin import Constraints, PointStore, Tin, repair_flats

BUILD_LOG_VERSION = "0.1.0"
SCENE_VERSION = "0.2.0"


def _r(v: float) -> float:
    return round(float(v), 6)


def _pt(p) -> list[float]:
    return [_r(p[0]), _r(p[1]), _r(p[2])]


def _read_holdout(job_dir: Path, contract: dict, kind: str) -> set[str]:
    if kind != "validation" or contract["validation"]["holdout_fraction"] <= 0:
        return set()
    path = job_dir / "holdout.json"
    if not path.exists():
        raise StopBuild(
            "holdout",
            "a validation build needs holdout.json and it does not exist",
            "Run the evaluator's holdout selector for this job, then build again.",
        )
    data = json.loads(path.read_text())
    return set(data["handles"] if isinstance(data, dict) else data)


def _terrain(store: PointStore, constraints: Constraints, params: Params, max_step: float) -> tuple[Tin, dict]:
    """Triangulate, then repair flat triangles until none can be improved."""
    stats = {"repair_points": 0, "extrapolated_points": 0}
    tin = constraints.conform(params.conform_max_rounds)
    for _ in range(params.flat_repair_passes):
        added, guessed, _unresolved, _areas = repair_flats(tin, constraints, params.flat_repair_neighbours, max_step, params.flat_gradient)
        if not added:
            break
        stats["repair_points"] += added
        stats["extrapolated_points"] += guessed
        tin = constraints.conform(params.conform_max_rounds)
    return tin, stats


def run(job_dir: Path, round_no: int, kind: str, params: Params, accept_unclassified: bool = False) -> dict:
    """Build one round. Writes scene.json and build-log.json; returns the log."""
    out_dir = job_dir / f"round-{round_no}" / "build"
    out_dir.mkdir(parents=True, exist_ok=True)
    log: dict = {
        "build_log_version": BUILD_LOG_VERSION,
        "pipeline_version": __version__,
        "round": round_no,
        "build_kind": kind,
        "status": "ok",
        "degraded": False,
        "stages": [],
        "assumed_dimensions": [],
        "problems": [],
    }

    def stage(name: str, **facts) -> None:
        log["stages"].append({"stage": name, **facts})

    try:
        scene = _build(job_dir, kind, params, accept_unclassified, log, stage)
    except StopBuild as stop:
        log["status"] = "stopped"
        log["stopped"] = {"stage": stop.stage, "reason": stop.reason, "action": stop.action}
        (out_dir / "build-log.json").write_text(json.dumps(log, indent=2) + "\n")
        scene_path = out_dir / "scene.json"
        if scene_path.exists():
            scene_path.unlink()   # never leave a scene from an earlier attempt beside a stopped log
        return log
    (out_dir / "scene.json").write_text(json.dumps(scene, separators=(",", ":")) + "\n")
    (out_dir / "build-log.json").write_text(json.dumps(log, indent=2) + "\n")
    return log


def _build(job_dir: Path, kind: str, params: Params, accept_unclassified: bool, log: dict, stage) -> dict:
    contract = load_contract(job_dir)
    log["job_id"] = contract["job_id"]
    tol = contract["tolerances"]
    survey_cfg = contract["survey"]

    # ---- intake ---------------------------------------------------------
    survey = read_survey(job_dir / survey_cfg["file"], survey_cfg.get("drawing_units"), tol["curve_chord_m"])
    stage("intake", entities=len(survey.entities), drawing_units=survey.drawing_units,
          survey_sha256=survey.sha256)

    # ---- classification -------------------------------------------------
    map_path = job_dir / contract["classification"]["layer_map"]
    if not map_path.exists():
        raise StopBuild("classification", f"{map_path.name} does not exist",
                        "Run 'survey2scene propose-map', show the proposal to the user, then 'confirm-map'.")
    layer_map = LayerMap.load(map_path)
    if not layer_map.data.get("confirmed"):
        raise StopBuild("classification", "the layer map has not been confirmed",
                        "Show the proposed mapping to the user and run 'survey2scene confirm-map'.")
    classify(survey, layer_map)
    live = [e for e in survey.entities if e.cls != "ignore"]

    # ---- local origin ---------------------------------------------------
    reach = max((math.hypot(p[0], p[1]) for e in live for p in e.points), default=0.0)
    offset = (0.0, 0.0, 0.0)
    if reach > contract["intake"]["max_origin_distance_m"]:
        xs = [p[0] for e in live for p in e.points]
        ys = [p[1] for e in live for p in e.points]
        offset = (float(math.floor(min(xs))), float(math.floor(min(ys))), 0.0)
        for e in survey.entities:
            e.points = [(p[0] - offset[0], p[1] - offset[1], p[2]) for p in e.points]
    stage("origin", survey_reach_m=_r(reach), origin_offset=list(offset))

    # ---- levels ---------------------------------------------------------
    levels = recover(survey.entities, survey.factor)
    check_interval(levels, survey_cfg["contour_interval_m"], tol["level_match_m"])
    join_contours(levels, params.contour_join_gap_m, tol["level_match_m"])
    withheld = _read_holdout(job_dir, contract, kind)
    spot_handles = {s.handle for s in levels.spots}
    if withheld - spot_handles:
        raise StopBuild("holdout", f"holdout.json names {len(withheld - spot_handles)} handle(s) that are not spot levels",
                        "Re-run the evaluator's holdout selector; do not edit holdout.json by hand.")
    used_spots = [s for s in levels.spots if s.handle not in withheld]
    level_xy = np.array([(s.x, s.y) for s in used_spots]
                        + [p[:2] for c in levels.contours + levels.breaklines for p in c.points]).reshape(-1, 2)
    spread = np.linalg.svd(level_xy - level_xy.mean(axis=0), compute_uv=False) if len(level_xy) >= 3 else [0.0, 0.0]
    if spread[1] <= 1e-6 * max(spread[0], 1e-12):   # fewer than three levels, or all on one line
        raise StopBuild(
            "levels",
            "the contour, spot-level and breakline layers do not give levels over an area "
            f"({len(level_xy)} level point(s) recovered, {len(levels.excluded)} entities without a level)",
            "Ask the surveyor to re-export with 3D contours or contour elevations, and spot levels "
            "as 3D points, block attributes or text beside a point.",
        )
    encoding = max(sorted(levels.encodings), key=lambda k: levels.encodings[k])
    stage("levels", contours=len(levels.contours), spot_levels=len(levels.spots), withheld=len(withheld),
          breaklines=len(levels.breaklines), contours_joined=levels.joins,
          excluded=len(levels.excluded), encodings=dict(sorted(levels.encodings.items())))

    # ---- features (plan only) and the unclassified ceiling --------------
    schedule_file = survey_cfg.get("tree_schedule")
    schedule = load_schedule(job_dir / schedule_file if schedule_file else None)
    feats, unused, problems = collect(live, contract, params, survey.factor, schedule)
    unused = levels.unused + unused
    unresolved = [e for e in survey.entities if e.cls == "unresolved"]
    not_built = [(e, "no rule in the layer map matches this layer") for e in unresolved] + unused
    share = len(not_built) / max(1, len(survey.entities))
    by_layer: dict[str, list[str]] = defaultdict(list)
    reasons: dict[str, Counter] = defaultdict(Counter)
    for e, why in not_built:
        by_layer[e.layer].append(e.handle)
        reasons[e.layer][why] += 1
    log["unclassified"] = [
        {"layer": layer, "count": len(h), "reasons": dict(reasons[layer])} for layer, h in sorted(by_layer.items())
    ]
    log["unclassified_share"] = _r(share)
    ceiling = contract["classification"]["max_unclassified_share"]
    if share > ceiling and not accept_unclassified:
        raise StopBuild(
            "classification",
            f"{len(not_built)} of {len(survey.entities)} entities ({share:.1%}) are not built, "
            f"above the contract ceiling of {ceiling:.1%}",
            "Show the user the unclassified layers in this log. Either map them with "
            "'confirm-map --assign LAYER=class' or build again with --accept-unclassified.",
        )
    log["unclassified_accepted_by_user"] = bool(share > ceiling and accept_unclassified)
    stage("classification", layer_map=map_path.name, features=len(feats), not_built=len(not_built))

    # ---- terrain --------------------------------------------------------
    store = PointStore(tol["level_match_m"])
    constraints = Constraints(store)
    for c in levels.contours:
        pts = resample(c.points, c.closed, params.contour_resample_m)
        constraints.add_chain([store.add(x, y, z, "contour") for x, y, z in pts], 2, c.closed)
    survey_breaklines: list[Breakline] = []
    for b in levels.breaklines:
        chain = [store.add(x, y, z, "breakline") for x, y, z in b.points]
        constraints.add_chain(chain, 4, b.closed)
        survey_breaklines.append(Breakline("hard", b.handles, chain + ([chain[0]] if b.closed else [])))
    for s in used_spots:
        store.add(s.x, s.y, s.z, "spot")
    half_interval = survey_cfg["contour_interval_m"] / 2
    base, base_stats = _terrain(store, constraints, params, half_interval)

    feature_breaklines = stitch(feats, base, store, constraints, params, problems)
    final, final_stats = _terrain(store, constraints, params, half_interval)
    kinds, flat_left, level_tris = store.kind, 0, []
    for ti in final.flats(params.flat_gradient).tolist():
        tri = final.tris[ti]
        if any(kinds[v] in ("spot", "breakline") for v in tri):
            level_tris.append([(store.x[v], store.y[v], store.z[v]) for v in tri])
        else:
            flat_left += 1
    extrapolated = base_stats["extrapolated_points"] + final_stats["extrapolated_points"]
    if extrapolated:
        problems.append(f"{extrapolated} terrain point(s) lie inside a closing contour with no surveyed level; "
                        "their levels are extrapolated from the slope outside it, within half a contour interval")
    if flat_left:
        problems.append(f"{flat_left} flat terrain triangle(s) could not be given a slope")
    finish(feats, final, store, constraints, problems)
    for a, b in constraints.unrealised:
        problems.append(f"a constraint segment near ({store.x[a]:.3f}, {store.y[a]:.3f}) is shorter than the "
                        "snapping distance and is not a terrain edge")
    if store.conflicts:
        problems.append(f"{len(store.conflicts)} point(s) carry two different measured levels; "
                        "the breakline, then the spot level, then the contour is used")
    faces = int(len(final.tris))
    if faces > contract["budgets"]["max_faces"]:
        problems.append(f"the terrain has {faces} faces, above budgets.max_faces; decimation is not implemented")
    stage("terrain", vertices=len(store), triangles=faces,
          repair_points=base_stats["repair_points"] + final_stats["repair_points"],
          extrapolated_points=extrapolated,
          flat_triangles_not_repaired=int(flat_left), level_area_triangles=len(level_tris),
          triangles_within_level_match=final.within_level_match(),
          crossings_with_two_levels=constraints.crossing_conflicts, decimated=False)

    # ---- scene ----------------------------------------------------------
    text_handles = sorted(s.text_handle for s in levels.spots if s.text_handle)
    scene = {
        "scene_version": SCENE_VERSION,
        "job_id": contract["job_id"],
        "build_kind": kind,
        "units": "m",
        "origin_offset": [_r(v) for v in offset],
        "crs_epsg": survey_cfg.get("crs_epsg"),
        "source": {
            "file": survey_cfg["file"],
            "sha256": survey.sha256,
            "elevation_encoding": encoding,
            "drawing_units": survey.drawing_units,
            "degraded": False,
            "vertical_datum": survey_cfg.get("vertical_datum"),
        },
        "pipeline_parameters_sha256": params.digest(),
        "withheld_levels": sorted(withheld),
        "terrain": {
            "vertices": [[_r(x), _r(y), _r(z)] for x, y, z in zip(store.x, store.y, store.z)],
            "triangles": final.tris.tolist(),
            "inputs": {
                "contours": sorted(h for c in levels.contours for h in c.handles),
                "spot_levels": sorted([s.handle for s in used_spots] + text_handles),
            },
            "breaklines": [
                {"kind": b.kind, "source_handles": list(b.handles),
                 "points": [_pt((store.x[i], store.y[i], store.z[i])) for i in constraints.expand(b.chain)]}
                for b in survey_breaklines + feature_breaklines
            ],
            "level_areas": [[_pt(p) for p in tri] for tri in level_tris],
            "decimated": False,
        },
        "features": [],
        "excluded_outliers": sorted(levels.excluded, key=lambda d: d["handle"]),
        "unclassified": [{"layer": layer, "count": len(h), "handles": sorted(h)} for layer, h in sorted(by_layer.items())],
    }
    class_tags = contract["class_tags"]
    per_class: Counter = Counter()
    for f in feats:
        per_class[f.cls] += 1
        geometry = {"type": f.gtype, "points": [_pt(p) for p in f.points]}
        if f.gtype != "point":
            geometry["follows_terrain"] = f.follows
        scene["features"].append({
            "id": f.id,
            "name": f"{f.cls.replace('_', ' ').capitalize()} {f.handles[0]}",
            "class": f.cls,
            "tag": class_tags[f.cls],
            "source": {"handles": f.handles, "layer": f.layer, "rule": f.rule, "confidence": f.confidence},
            "geometry": geometry,
            "dimensions": f.dims,
        })
        log["assumed_dimensions"] += [f"{f.id}:{d}" for d, v in sorted(f.dims.items()) if v["provenance"] == "assumed"]
    log["problems"] = problems
    log["features_per_class"] = dict(sorted(per_class.items()))
    jsonschema.validate(scene, load_schema("scene"))   # REQ-069
    stage("scene", schema="valid", parameters_sha256=scene["pipeline_parameters_sha256"])
    return scene
