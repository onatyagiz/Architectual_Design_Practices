# Open items

What is still undecided or missing after two runs of the evaluator spec
writer. The spec's own "Open questions" section has the full list (30 items);
these are the ones that change outcomes or block implementation.

## Decisions for the project owner

1. **SketchUp version to pin.** The solid test used by criterion L1 needs
   2026.2 or later and the coordinate reference record used by T4 needs
   2027.0. On an older version those criteria return unknown and block.
2. **Small surveys and the accuracy test.** With fewer withheld levels than
   `validation.min_checkpoints_for_claim`, the terrain accuracy test (P3)
   still decides pass or fail and is flagged indicative. Decide whether a
   minimum number of checkpoints should be required for a pass at all.
3. **Holdout fraction of zero** turns the accuracy test off entirely. Decide
   whether the contract should allow it.
4. **Hard maximum error.** The contract uses a hard limit of half the contour
   interval. The research suggested "90% within half the interval". Neither
   is a published standard for site models.
5. **Off-interval contours.** Criterion G4 (major) fails any contour used in
   the terrain that is not on the declared interval, including a legitimate
   supplementary contour. Confirm or relax.
6. **Delivery builds have no independent accuracy test.** The check that a
   delivery build repeats the validation build relies on a parameter digest
   the builder writes itself.
7. **DWG conversion licence.** The pipeline uses the ODA File Converter when
   it is installed and otherwise asks for DXF. The triangulation question is
   settled for now: the pipeline builds a conforming triangulation on scipy,
   which has a permissive licence.
8. **Default dimensions and polygon budgets** in the contract template are
   placeholders.

## Found while building the pipeline

- **The flat-triangle test in the evaluator spec (P4) counts very small
  sloping triangles.** It calls a triangle flat when its vertices differ by
  no more than `tolerances.level_match_m`, which is true of any triangle a
  few millimetres across. The pipeline tests slope instead and reports both
  counts in the build log. The spec should be revised to match, or P4 will
  fail on sound terrain.
- **P4 accepts a level area whenever a survey level touches it,** so a
  builder could declare every flat triangle a level area. The pipeline does
  not do this; the spec should close the gap.
- **The spec does not say which handle a level read from text carries.** The
  pipeline uses the marker's handle and lists the text's handle as a terrain
  input too.
- **The scene schema has nowhere to list entities that are classified but
  not built** (contour labels on a contour layer, text that is not a height
  note). The pipeline lists them under `unclassified`, which raises the
  unclassified share. A separate list would be more accurate.
- **The holdout selector does not exist yet.** A validation build stops
  until `evaluator/select_holdout.py` has written `holdout.json`.
- **A level of exactly zero is treated as no level,** following the spec, so
  a site crossing a zero datum loses its zero contour.

## Interface gaps not yet closed

- No schema for the confirmed layer map, `build-log.json`, `holdout.json` or
  the `survey_source` attribute dictionary. The spec proposes key names for
  the build log (`degraded`, `assumed_dimensions`) and for `survey_source`;
  the builder definition does not yet name them.
- An input that cannot be decided (for example an undetermined drawing unit)
  is fixed by editing the contract, which the loop treats as tampering. The
  loop needs a sanctioned way to amend a contract and reset its baselines.
- There is no way for a person to accept an outlier that the builder
  excluded from the terrain; the terrain fit test keeps failing on it.
- REQ-040 does not place `boundary` in either grounding class, and reads
  literally it fails every retaining wall, whose lower face is buried by
  design. The spec handles both; the requirement should say so.
- REQ-055 does not say where the model stores the base point and EPSG code.
- The contract schema does not check that every `class_tags` value is in
  `tags`, and it cannot describe a drawing whose plan and level units differ.
- `terrain.inputs` in the scene schema lists contours and spot levels but not
  breakline entities.

## Assumptions nobody has tested

- That SketchUp runs unattended reliably enough for the loop (a focus problem
  is reported on macOS).
- That a mesh written by the audit script is an adequate second inspection
  route, and whether SketchUp's own OBJ or DAE export keeps group names.
- That the pipeline's estimate of the step at a retaining wall (levels taken
  0.5 m beyond each face) is good enough when the survey gives no top and
  bottom lines.
- That the pipeline behaves on a real surveyor's drawing. It has only run on
  synthetic surveys.
- API names for SketchUp, trimesh and val3dity in the spec come from the
  research notes and were not checked against vendor documentation.
- The keyword rules in `profiles/layer-map.default.yaml` have not been run
  against real survey drawings.

## Known linter limits

`tools/lint_evaluator_spec.py` checks structure and traceability. It does
not enforce the rule that thresholds contain no literal numbers other than 0
and 100%, it does not read the "Requirements tested in part" table, and a
requirement counts as covered when any criterion cites it, however little of
it that criterion tests.
