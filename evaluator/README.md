# evaluator/

Owned by the evaluator. The builder must not change anything here; the loop
checks this after every builder run.

`specs/evaluator-spec.md` names each script here and the evidence file it
writes. The scripts measure the model and the survey themselves: they do not
import the pipeline or read under `pipeline/`.

Grade one round of a job:

```bash
python3 evaluator/run_checks.py --job DIR --round N --kind delivery
```

It runs the scripts in the specification's order and writes
`round-N/eval/verdict.json` with the evidence beside it. It writes nowhere
else.

- `checks/`: one script per group of criteria, and `common.py`, which they
  share.
- `gate.py`: turns the evidence into the verdict.
- `tests/`: runs the chain on a synthetic job and on copies of it with one
  defect seeded in each.
- `fixtures/`: a clean reference model and seeded-defect models (REQ-066).
  Not made yet.

Not implemented: stage 2 (SketchUp models) and validation builds
(`select_holdout.*`). On those, every criterion is `unknown`.
