"""Run the stages in order and write the scene file and build log."""

from __future__ import annotations

import json
import math
from dataclasses import replace
import re
from collections import Counter, defaultdict
from pathlib import Path

import jsonschema
import numpy as np
import shapely

from . import StopBuild, __version__
from .contract import load_contract, load_schema
from .features import Breakline, collect, finish, label_heights, lift_lines, load_schedule, stitch
from .intake import TEXT_TYPES, read_survey
from .layermap import LayerMap, classify
from .levels import check_interval, compare_with_contours, join_contours, recover, resample
from .params import Params
from .review import review_levels
from .tin import UNREALISED, Constraints, PointStore, Tin, repair_flats, survey_gaps

BUILD_LOG_VERSION = "0.3.0"
SCENE_VERSION = "0.4.0"
# tags for classes a contract written before they existed does not name
FALLBACK_TAGS = {"step": "Steps", "bank": "Banks", "draped": "Draped"}
# classes whose entities carry the ground levels: they say where the site is
LEVEL_CLASSES = {"contour_major", "contour_minor", "breakline", "spot_level"}
EXAMPLES = 3   # full messages kept beside each line of the problem summary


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


def _summarise(problems: list[str]) -> list[dict]:
    """The problems grouped by what they say, with feature ids and numbers
    taken out, most frequent first. The full messages stay in `problems`."""
    groups: dict[str, list[str]] = defaultdict(list)
    for text in problems:
        key = re.sub(r"^[a-z_]+-[0-9A-Fa-f]+:", lambda m: m.group(0).split("-")[0] + "-#:", text)
        key = re.sub(r"\(-?\d[^)]*\)(, \(-?\d[^)]*\))*", "(#)", key)
        groups[re.sub(r"-?\d+(\.\d+)?", "#", key)].append(text)
    return [{"message": key, "count": len(texts), "examples": texts[:EXAMPLES]}
            for key, texts in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))]


def _terrain(store: PointStore, constraints: Constraints, params: Params, max_step: float,
             max_split_points: int) -> tuple[Tin, dict]:
    """Triangulate, then repair flat triangles until none can be improved."""
    stats = {"repair_points": 0, "extrapolated_points": 0}
    tin = constraints.conform(params.conform_max_rounds, max_split_points)
    for _ in range(params.flat_repair_passes):
        added, guessed, _unresolved, _areas = repair_flats(tin, constraints, params.flat_repair_neighbours, max_step, params.flat_gradient)
        if not added:
            break
        stats["repair_points"] += added
        stats["extrapolated_points"] += guessed
        tin = constraints.conform(params.conform_max_rounds, max_split_points)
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
    # what the contract sets, the build uses; a contract written before it had these fields leaves them to
    # the parameters
    params = replace(params, flat_gradient=tol.get("flat_gradient", params.flat_gradient),
                     line_level_snap_m=survey_cfg.get("line_level_reach_m", params.line_level_snap_m),
                     feature_level_label_max_m=survey_cfg.get("level_label_reach_m", params.feature_level_label_max_m),
                     feature_level_label_match_m=survey_cfg.get("level_label_match_m", params.feature_level_label_match_m),
                     height_label_reach_m=survey_cfg.get("height_label_reach_m", params.height_label_reach_m),
                     height_label_max_m=survey_cfg.get("height_label_max_m", params.height_label_max_m))

    # ---- intake ---------------------------------------------------------
    survey = read_survey(job_dir / survey_cfg["file"], survey_cfg.get("drawing_units"), tol["curve_chord_m"],
                         survey_cfg.get("written_units"))
    stage("intake", entities=len(survey.entities), drawing_units=survey.drawing_units,
          written_units=survey.written_units, survey_sha256=survey.sha256)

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
    undecided = sorted({e.layer for e in survey.entities if e.cls == "level_layer"})
    if undecided:
        raise StopBuild(
            "classification",
            f"the layer map gives no role to {len(undecided)} layer(s) of levels: {', '.join(undecided)}",
            "Give each one a role with 'survey2scene confirm-map --assign LAYER=class': spot_level (ground "
            "levels, which shape the terrain), top_level (levels on top of a feature, such as a wall coping) "
            "or ignore. A layer is not taken to hold ground levels because of its name.",
        )
    live = [e for e in survey.entities if e.cls != "ignore"]

    # ---- local origin ---------------------------------------------------
    # The origin goes to the middle of the levels, which is where the site is.
    # The corner of everything drawn would follow one stray line or block left
    # at the drawing origin and leave the site as far away as it was.
    reach = max((math.hypot(p[0], p[1]) for e in live for p in e.points), default=0.0)
    offset = (0.0, 0.0, 0.0)
    basis = "none"
    if reach > contract["intake"]["max_origin_distance_m"]:
        site = [p for e in live if e.cls in LEVEL_CLASSES for p in e.points]
        basis = "levels" if site else "all entities"
        site = np.array([p[:2] for p in site or [p for e in live for p in e.points]])
        offset = (float(math.floor(np.median(site[:, 0]))), float(math.floor(np.median(site[:, 1]))), 0.0)
        for e in survey.entities:
            e.points = [(p[0] - offset[0], p[1] - offset[1], p[2]) for p in e.points]
            # where a text may be attached moves with it
            e.anchors = [(a[0] - offset[0], a[1] - offset[1]) for a in e.anchors]

    # What the drawing holds far from the site is not part of the site: a block or a line left at the
    # drawing origin, say. It is left out of everything and listed (REQ-007).
    limit = contract["intake"]["max_origin_distance_m"]
    total_entities = len(survey.entities)
    far = [e for e in survey.entities if any(math.hypot(p[0], p[1]) > limit for p in e.points)]
    off_site: dict[str, list[str]] = defaultdict(list)
    for e in far:
        off_site[e.layer].append(e.handle)
    if far:
        gone = {id(e) for e in far}
        survey.entities = [e for e in survey.entities if id(e) not in gone]
        live = [e for e in live if id(e) not in gone]
    stage("origin", survey_reach_m=_r(reach), origin_offset=list(offset), origin_from=basis, off_site=len(far))

    # ---- levels ---------------------------------------------------------
    levels = recover(survey.entities, survey.written_factor, params.level_text_max_m,
                     params.contour_label_max_m, params.contour_join_gap_m)
    check_interval(levels, survey_cfg["contour_interval_m"], tol["level_match_m"])
    join_contours(levels, params.contour_join_gap_m, tol["level_match_m"])
    # the contours either shape the terrain or are kept to check it against
    contours_use = survey_cfg.get("contours_use") or "build"
    terrain_contours = levels.contours if contours_use == "build" else []
    withheld = _read_holdout(job_dir, contract, kind)
    spot_handles = {s.handle for s in levels.spots}
    if withheld - spot_handles:
        raise StopBuild("holdout", f"holdout.json names {len(withheld - spot_handles)} handle(s) that are not spot levels",
                        "Re-run the evaluator's holdout selector; do not edit holdout.json by hand.")
    used_spots = [s for s in levels.spots if s.handle not in withheld]
    # look at the levels before modelling: what the drawing makes plain is decided, the rest is asked
    review = review_levels(used_spots, live, survey.written_factor, params)
    for s in used_spots:
        if s.handle in review.not_ground:
            for handle in filter(None, (s.handle, s.text_handle)):
                levels.excluded.append({"handle": handle, "reason": review.not_ground[s.handle]})
    used_spots = [s for s in used_spots if s.handle not in review.not_ground]
    log["survey_review"] = {"decided": review.decided, "questions": review.questions}
    level_xy = np.array([(s.x, s.y) for s in used_spots]
                        + [p[:2] for c in terrain_contours + levels.breaklines for p in c.points]).reshape(-1, 2)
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
    stage("levels", contours=len(levels.contours), contours_use=contours_use,
          contours_levelled_from_labels=levels.labelled, spot_levels=len(levels.spots),
          top_levels=len(levels.tops), withheld=len(withheld), not_ground=len(review.not_ground),
          questions=len(review.questions),
          breaklines=len(levels.breaklines), contours_joined=levels.joins,
          excluded=len(levels.excluded), encodings=dict(sorted(levels.encodings.items())))

    # ---- features (plan only) and the unclassified ceiling --------------
    schedule_file = survey_cfg.get("tree_schedule")
    schedule = load_schedule(job_dir / schedule_file if schedule_file else None)
    # a text on a level layer that is not a level may state the height of the wall or fence beside it
    spare = [e for e, _why in levels.unused if e.dxftype in TEXT_TYPES and e.text]
    feats, unused, problems, annotations = collect(live, contract, params, survey.written_factor, schedule, spare)
    labels_used = {m.text.handle for f in feats for m in f.marks}
    unused = [(e, why) for e, why in levels.unused if e.handle not in labels_used] + unused
    unresolved = [e for e in survey.entities if e.cls == "unresolved" and e.handle not in labels_used]
    not_built = [(e, "no rule in the layer map matches this layer") for e in unresolved] + unused
    share = len(not_built) / max(1, total_entities)
    if far:
        problems.append(f"{len(far)} entity(ies) lie more than {limit:g} m from the site and are left out of the "
                        f"model (layers: {', '.join(sorted(off_site))})")
    by_layer: dict[str, list[str]] = defaultdict(list)
    reasons: dict[str, Counter] = defaultdict(Counter)

    def tally(rows: list[tuple]) -> None:
        for e, why in rows:
            by_layer[e.layer].append(e.handle)
            reasons[e.layer][why] += 1
        log["unclassified"] = [
            {"layer": layer, "count": len(h), "reasons": dict(reasons[layer])} for layer, h in sorted(by_layer.items())
        ]

    tally(not_built)
    log["unclassified_share"] = _r(share)
    ceiling = contract["classification"]["max_unclassified_share"]
    if share > ceiling and not accept_unclassified:
        raise StopBuild(
            "classification",
            f"{len(not_built)} of {total_entities} entities ({share:.1%}) are not built, "
            f"above the contract ceiling of {ceiling:.1%}",
            "Show the user the unclassified layers in this log. Either map them with "
            "'confirm-map --assign LAYER=class' or build again with --accept-unclassified.",
        )
    log["unclassified_accepted_by_user"] = bool(share > ceiling and accept_unclassified)
    stage("classification", layer_map=map_path.name, features=len(feats), not_built=len(not_built))

    # ---- terrain --------------------------------------------------------
    # the ground inside a building is one flat level, so a level surveyed there is not terrain
    footprints = [shapely.Polygon(f.plan) for f in feats if f.cls == "building"]
    footprints = [poly if poly.is_valid else poly.buffer(0) for poly in footprints]
    indoors = 0
    if footprints:
        kept = []
        for s in used_spots:
            pt = shapely.Point(s.x, s.y)
            if any(poly.contains(pt) and poly.exterior.distance(pt) > params.line_level_snap_m for poly in footprints):
                for handle in filter(None, (s.handle, s.text_handle)):
                    levels.excluded.append({"handle": handle, "reason": "level inside a building footprint, "
                                            "where the ground is one flat level"})
                indoors += 1
            else:
                kept.append(s)
        used_spots = kept

    store = PointStore(tol["level_match_m"], tol["horizontal_m"])
    # the job contract sets the limit; a contract written before it had the field leaves it to the parameters
    max_gap = (contract.get("terrain") or {}).get("max_level_gap_m", params.terrain_max_edge_m)
    constraints = Constraints(store, max_gap, params.terrain_fill_enclosed)
    for c in terrain_contours:
        pts = resample(c.points, c.closed, params.contour_resample_m)
        constraints.add_chain([store.add(x, y, z, "contour") for x, y, z in pts], 2, c.closed)
    survey_breaklines: list[Breakline] = []
    for b in levels.breaklines:
        chain = [store.add(x, y, z, "breakline") for x, y, z in b.points]
        constraints.add_chain(chain, 4, b.closed)
        survey_breaklines.append(Breakline("hard", b.handles, chain + ([chain[0]] if b.closed else [])))
    spot_index = {s.handle: store.add(s.x, s.y, s.z, "spot") for s in used_spots}
    lift_lines(feats, used_spots, spot_index, store, constraints, params, problems, tol["level_match_m"])
    half_interval = survey_cfg["contour_interval_m"] / 2
    # more points than this, added by splitting alone, would fill the face budget (two faces a point)
    max_split_points = contract["budgets"]["max_faces"] // 2
    base, base_stats = _terrain(store, constraints, params, half_interval, max_split_points)

    feature_breaklines = stitch(feats, base, store, constraints, params, problems)
    final, final_stats = _terrain(store, constraints, params, half_interval, max_split_points)
    finish(feats, final, store, constraints, problems)
    # the lines are on the ground: what each height label says can be settled, and the tops set
    unread = label_heights(feats, params.height_label_max_m, tol["horizontal_m"], problems)
    tally([(e, f"height label not used: {why}") for e, why in unread])
    not_built += [(e, why) for e, why in unread]
    log["unclassified_share"] = _r(len(not_built) / max(1, total_entities))
    with_labels = [f for f in feats if f.tops is not None]
    stage("heights", labels_used=sum(len(f.height_marks) for f in with_labels), labels_not_used=len(unread),
          features_with_a_stated_height={cls: n for cls, n in sorted(Counter(f.cls for f in with_labels).items())},
          features_with_an_assumed_height={cls: n for cls, n in sorted(Counter(
              f.cls for f in feats if f.dims.get("height", {}).get("provenance") == "assumed").items())})
    cut = final.without(footprints)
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
    if final.stretched:
        problems.append(f"{final.stretched} triangle(s) with a side longer than {max_gap:g} m "
                        "have no levels under them and are left out of the terrain")
    # ground in a gap that the measured levels shut in is interpolated, however small its triangles are
    plan = np.column_stack([store.x, store.y])
    bridged = np.nonzero(final.bridging | survey_gaps(store, max_gap)(plan[final.tris].mean(axis=1))
                         if len(final.tris) else [])[0]
    bridged_area = 0.0
    if len(bridged):
        p = plan[final.tris[bridged]]
        bridged_area = float(np.abs((p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1])
                                    - (p[:, 2, 0] - p[:, 0, 0]) * (p[:, 1, 1] - p[:, 0, 1])).sum() / 2)
        problems.append(f"{len(bridged)} triangle(s) lie in gaps more than {max_gap:g} m across "
                        f"that surveyed ground shuts in; {bridged_area:.0f} m2 of ground there is interpolated "
                        "between the levels around each gap, not surveyed")
    if contours_use == "check" and levels.contours:
        def on_terrain(x: float, y: float) -> float | None:
            pt = shapely.Point(x, y)
            return None if any(poly.contains(pt) for poly in footprints) else final.sample(x, y)

        log["contour_check"] = compare_with_contours(levels.contours, on_terrain, params.contour_check_step_m,
                                                     half_interval)
    not_edges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for segment, why in constraints.unrealised:
        not_edges[why].append(segment)
    for why, segments in sorted(not_edges.items()):
        near = ", ".join(f"({store.x[a]:.3f}, {store.y[a]:.3f})" for a, _b in segments[:EXAMPLES])
        problems.append(f"{len(segments)} constraint segment(s) {UNREALISED[why]} are not terrain edges, "
                        f"for example near {near}")
    if final.omitted:
        i = final.omitted[0]
        problems.append(f"{len(final.omitted)} terrain point(s) are too close to another point for the "
                        f"triangulation to tell them apart and are not in the terrain, for example near "
                        f"({store.x[i]:.3f}, {store.y[i]:.3f})")
    if store.conflicts:
        problems.append(f"{len(store.conflicts)} point(s) carry two different measured levels; "
                        "the breakline, then the spot level, then the contour is used")
    # the scene carries only the points the terrain uses: a point in no triangle is not terrain
    used = np.unique(final.tris)
    scene_index = np.full(len(store), -1, dtype=np.int64)
    scene_index[used] = np.arange(len(used))
    faces = int(len(final.tris))
    if faces > contract["budgets"]["max_faces"]:
        problems.append(f"the terrain has {faces} faces, above budgets.max_faces; decimation is not implemented")
    stage("terrain", vertices=int(len(used)), triangles=faces, points_not_in_a_triangle=int(len(store) - len(used)),
          constraint_split_points=constraints.split_points, constraint_split_rounds=constraints.rounds,
          constraint_segments_not_edges=len(constraints.unrealised), points_not_triangulated=len(final.omitted),
          repair_points=base_stats["repair_points"] + final_stats["repair_points"],
          extrapolated_points=extrapolated,
          flat_triangles_not_repaired=int(flat_left), level_area_triangles=len(level_tris),
          triangles_within_level_match=final.within_level_match(),
          crossings_with_two_levels=constraints.crossing_conflicts, decimated=False,
          stretched_triangles_left_out=int(final.stretched), triangles_cut_for_buildings=int(cut),
          interpolated_triangles=int(len(bridged)), interpolated_area_m2=round(bridged_area, 1),
          levels_inside_buildings=indoors,
          lines_fixed_by_surveyed_levels=sum(1 for f in feats if any(kind == "core" for kind, _ in f.pieces)))

    # ---- scene ----------------------------------------------------------
    left_out = {d["handle"] for d in levels.excluded}
    text_handles = sorted(s.text_handle for s in levels.spots if s.text_handle and s.text_handle not in left_out)
    contour_handles = sorted([h for c in levels.contours for h in c.handles] + levels.label_handles)
    notes_by_layer: dict[str, list[str]] = defaultdict(list)
    for e in annotations:
        notes_by_layer[e.layer].append(e.handle)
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
            "written_units": survey.written_units,
            "degraded": False,
            "vertical_datum": survey_cfg.get("vertical_datum"),
        },
        "pipeline_parameters_sha256": params.digest(),
        "withheld_levels": sorted(withheld),
        "terrain": {
            "vertices": [[_r(store.x[i]), _r(store.y[i]), _r(store.z[i])] for i in used.tolist()],
            "triangles": scene_index[final.tris].tolist(),
            "interpolated_triangles": bridged.tolist(),
            "inputs": {
                "contours": contour_handles if contours_use == "build" else [],
                "spot_levels": sorted([s.handle for s in used_spots] + text_handles),
            },
            "check_contours": [] if contours_use == "build" else contour_handles,
            "cutouts": [{"feature": f.id, "level": f.dims["pad_level"]["value"]}
                        for f in feats if f.cls == "building"],
            "breaklines": [
                {"kind": b.kind, "source_handles": list(b.handles),
                 "points": [_pt((store.x[i], store.y[i], store.z[i])) for i in constraints.expand(b.chain)]}
                for b in survey_breaklines + feature_breaklines
            ],
            "level_areas": [[_pt(p) for p in tri] for tri in level_tris],
            "decimated": False,
        },
        "features": [],
        "top_levels": [{"handle": s.handle, "layer": s.layer, "point": _pt((s.x, s.y, s.z)),
                        **({"text_handle": s.text_handle} if s.text_handle else {})} for s in levels.tops],
        "not_modelled": [{"layer": layer, "count": len(h), "handles": sorted(h), "reason": "annotation"}
                         for layer, h in sorted(notes_by_layer.items())],
        "excluded_outliers": sorted(levels.excluded, key=lambda d: d["handle"]),
        "off_site": [{"layer": layer, "count": len(h), "handles": sorted(h),
                      "reason": f"further than {limit:g} m from the site"} for layer, h in sorted(off_site.items())],
        "unclassified": [{"layer": layer, "count": len(h), "handles": sorted(h)} for layer, h in sorted(by_layer.items())],
    }
    class_tags = contract["class_tags"]
    per_class: Counter = Counter()
    for f in feats:
        per_class[f.cls] += 1
        geometry = {"type": f.gtype, "points": [_pt(p) for p in f.points]}
        if f.gtype != "point":
            geometry["follows_terrain"] = f.follows
        if f.tops is not None:
            geometry["tops"] = f.tops
        scene["features"].append({
            "id": f.id,
            "name": f"{f.layer if f.cls == 'draped' else f.cls.replace('_', ' ').capitalize()} {f.handles[0]}",
            "class": f.cls,
            "tag": class_tags.get(f.cls) or FALLBACK_TAGS[f.cls],
            "source": {"handles": f.handles, "layer": f.layer, "rule": f.rule, "confidence": f.confidence},
            "geometry": geometry,
            "dimensions": f.dims,
            **({"height_marks": f.height_marks} if f.height_marks else {}),
            **({"height_run": f.height_run} if f.height_run else {}),
        })
        log["assumed_dimensions"] += [f"{f.id}:{d}" for d, v in sorted(f.dims.items()) if v["provenance"] == "assumed"]
    log["problems"] = problems
    log["problem_summary"] = _summarise(problems)
    log["features_per_class"] = dict(sorted(per_class.items()))
    jsonschema.validate(scene, load_schema("scene"))   # REQ-069
    stage("scene", schema="valid", parameters_sha256=scene["pipeline_parameters_sha256"])
    return scene
