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
7. **Triangulation engine and DWG conversion licences.** See the report's
   section on the parsing toolchain.
8. **Default dimensions and polygon budgets** in the contract template are
   placeholders.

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
- That densified breaklines with an unconstrained triangulation are good
  enough at retaining walls.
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
