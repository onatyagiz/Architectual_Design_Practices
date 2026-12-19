"""Command line for the pipeline.

  survey2scene describe <file>             what any job file is and how to read it
  survey2scene tiles <pdf-or-image>        cut a sheet into tiles to look at
  survey2scene inspect <survey>            what is in a survey drawing, as JSON
  survey2scene propose-map --job DIR       propose a layer map for the user
  survey2scene confirm-map --job DIR       record the user's confirmation
  survey2scene build --job DIR --round N --kind validation|delivery

Exit status: 0 done, 2 stopped and a person has to act, 1 error.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

from . import StopBuild
from .build import run
from .contract import REPO_ROOT, load_contract
from .intake import read_survey
from .layermap import LayerMap, assign, classify, propose
from .levels import recover
from .params import load_params

DEFAULT_PROFILE = REPO_ROOT / "profiles" / "layer-map.default.yaml"


def _profile_for(surveyor: str) -> Path:
    if surveyor:
        slug = "".join(c if c.isalnum() else "-" for c in surveyor.lower()).strip("-")
        saved = REPO_ROOT / "profiles" / f"{slug}.yaml"
        if saved.exists():
            return saved
    return DEFAULT_PROFILE


def cmd_inspect(args) -> int:
    survey = read_survey(Path(args.survey), args.units, 0.01)
    layer_map = LayerMap.load(Path(args.layer_map) if args.layer_map else DEFAULT_PROFILE)
    classify(survey, layer_map)
    levels = recover(survey.entities, survey.factor)
    layers: dict[str, dict] = {}
    for e in survey.entities:
        row = layers.setdefault(e.layer, {"entities": 0, "types": Counter(), "classes": Counter(), "texts": []})
        row["entities"] += 1
        row["types"][e.dxftype] += 1
        row["classes"][e.cls] += 1
        if e.text and len(row["texts"]) < 5:
            row["texts"].append(e.text[:40])
    pts = [p for e in survey.entities for p in e.points]
    report = {
        "file": str(survey.path),
        "sha256": survey.sha256,
        "drawing_units": survey.drawing_units,
        "entities": len(survey.entities),
        "extent_m": None if not pts else {
            "min": [round(min(p[i] for p in pts), 3) for i in range(3)],
            "max": [round(max(p[i] for p in pts), 3) for i in range(3)],
        },
        "level_encodings": dict(sorted(levels.encodings.items())),
        "levels": {"contours": len(levels.contours), "spot_levels": len(levels.spots),
                   "breaklines": len(levels.breaklines), "without_level": len(levels.excluded)},
        "blocks": dict(sorted(Counter(e.block for e in survey.entities if e.block).items())),
        "layers": {
            name: {"entities": r["entities"], "types": dict(sorted(r["types"].items())),
                   "classes": dict(sorted(r["classes"].items())), "sample_text": r["texts"]}
            for name, r in sorted(layers.items())
        },
    }
    print(json.dumps(report, indent=2))
    return 0


def cmd_describe(args) -> int:
    path = Path(args.file)
    if path.suffix.lower() in (".dxf", ".dwg"):
        args.survey, args.layer_map = args.file, None
        return cmd_inspect(args)
    from .describe import describe

    print(json.dumps(describe(path), indent=2))
    return 0


def cmd_tiles(args) -> int:
    from .describe import tiles

    path = Path(args.file)
    out = Path(args.out) if args.out else path.parent / f"{path.stem}-tiles"
    for t in tiles(path, out, args.page, args.dpi):
        print(t)
    return 0


def cmd_propose(args) -> int:
    job = Path(args.job)
    contract = load_contract(job)
    surveyor = contract["survey"].get("surveyor", "")
    profile_path = Path(args.profile) if args.profile else _profile_for(surveyor)
    survey = read_survey(job / contract["survey"]["file"], contract["survey"].get("drawing_units"),
                         contract["tolerances"]["curve_chord_m"])
    profile = LayerMap.load(profile_path)
    data = propose(survey, profile, surveyor, str(profile_path.relative_to(REPO_ROOT)))
    saved_profile = profile_path != DEFAULT_PROFILE and not data["unresolved_layers"]
    target = job / (contract["classification"]["layer_map"] if saved_profile else "layer-map.proposed.yaml")
    data["confirmed"] = saved_profile   # a saved profile was confirmed when it was saved (REQ-011)
    target.write_text(yaml.safe_dump(data, sort_keys=False))
    print(f"{'Applied saved profile' if saved_profile else 'Proposal written'}: {target}")
    for row in data["summary"]:
        print(f"  {row['kind']:5} {row['name']:28} -> {row['class']:15} {row['entities']:5} entities  {row['rule']}")
    if not saved_profile:
        print("Show this mapping to the user. Then run confirm-map, with --assign LAYER=class for any change.")
    return 0


def cmd_confirm(args) -> int:
    job = Path(args.job)
    contract = load_contract(job)
    proposed = job / "layer-map.proposed.yaml"
    if not proposed.exists():
        print("No proposal to confirm; run propose-map first.", file=sys.stderr)
        return 1
    data = yaml.safe_load(proposed.read_text())
    assignments = dict(a.split("=", 1) for a in args.assign or [])
    data = assign(data, assignments)
    data.pop("summary", None)
    data.pop("unresolved_layers", None)
    data["confirmed"] = True
    LayerMap(data)  # validates class names
    (job / contract["classification"]["layer_map"]).write_text(yaml.safe_dump(data, sort_keys=False))
    surveyor = contract["survey"].get("surveyor", "")
    if surveyor and not args.no_profile:
        slug = "".join(c if c.isalnum() else "-" for c in surveyor.lower()).strip("-")
        (REPO_ROOT / "profiles" / f"{slug}.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
        print(f"Saved profile profiles/{slug}.yaml")
    print(f"Confirmed: {job / contract['classification']['layer_map']}")
    return 0


def cmd_build(args) -> int:
    params = load_params(Path(args.params) if args.params else None)
    log = run(Path(args.job), args.round, args.kind, params, args.accept_unclassified)
    out = Path(args.job) / f"round-{args.round}" / "build"
    if log["status"] == "stopped":
        s = log["stopped"]
        print(f"STOPPED at {s['stage']}: {s['reason']}\nAction: {s['action']}\nLog: {out / 'build-log.json'}")
        return 2
    terrain = next(s for s in log["stages"] if s["stage"] == "terrain")
    print(f"Scene written: {out / 'scene.json'}")
    print(f"  terrain: {terrain['vertices']} vertices, {terrain['triangles']} triangles")
    print(f"  features: {log['features_per_class']}")
    print(f"  assumed dimensions: {len(log['assumed_dimensions'])}, problems: {len(log['problems'])}, "
          f"not built: {log['unclassified_share']:.1%} of entities")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="survey2scene", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("describe", help="say what a file is and how to read it, as JSON")
    p.add_argument("file")
    p.add_argument("--units", choices=["m", "mm", "cm", "ft", "in"], help="for a drawing that does not state its units")
    p.set_defaults(func=cmd_describe)

    p = sub.add_parser("tiles", help="cut a PDF page or image into tiles small enough to read in full detail")
    p.add_argument("file")
    p.add_argument("--page", type=int, default=1)
    p.add_argument("--dpi", type=int, default=200)
    p.add_argument("--out", help="output folder (default: <file>-tiles beside the file)")
    p.set_defaults(func=cmd_tiles)

    p = sub.add_parser("inspect", help="summarise a survey drawing as JSON")
    p.add_argument("survey")
    p.add_argument("--units", choices=["m", "mm", "cm", "ft", "in"], help="when the file does not state its units")
    p.add_argument("--layer-map", help="layer map to classify with (default: the starter profile)")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("propose-map", help="propose a layer map for a job")
    p.add_argument("--job", required=True)
    p.add_argument("--profile", help="profile to start from")
    p.set_defaults(func=cmd_propose)

    p = sub.add_parser("confirm-map", help="record the user's confirmation of the proposal")
    p.add_argument("--job", required=True)
    p.add_argument("--assign", action="append", metavar="LAYER=class", help="map a layer; may repeat")
    p.add_argument("--no-profile", action="store_true", help="do not save a surveyor profile")
    p.set_defaults(func=cmd_confirm)

    p = sub.add_parser("build", help="build the scene file for one round")
    p.add_argument("--job", required=True)
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--kind", choices=["validation", "delivery"], required=True)
    p.add_argument("--params", help="YAML file overriding pipeline parameters")
    p.add_argument("--accept-unclassified", action="store_true",
                   help="the user has accepted a share of unbuilt entities above the contract ceiling")
    p.set_defaults(func=cmd_build)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except StopBuild as stop:
        print(f"STOPPED at {stop.stage}: {stop.reason}\nAction: {stop.action}", file=sys.stderr)
        return 2
    except RuntimeError as err:   # a reader library that is not installed
        print(str(err), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
