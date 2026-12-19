# evaluator/

Owned by the evaluator. The builder must not change anything here; the loop
checks this after every builder run.

Nothing is implemented yet. `specs/evaluator-spec.md` names each script that
belongs here and the evidence file it writes. Expected contents:

- `select_holdout.*`: chooses the spot levels withheld from a validation
  build, from the contract's fraction and seed.
- `checks/`: one script per group of criteria in the spec.
- `fixtures/`: a clean reference model and seeded-defect models. The
  evaluator must pass the reference and catch every seeded defect before a
  change to the spec or the scripts is accepted (REQ-066).
