# jobs/

One directory per survey. Created by the `survey-to-3d` skill.

```
jobs/<job-id>/
  input/                 survey file, optional tree schedule
  contract.yaml          from contracts/job-contract.template.yaml, fixed before the build
  layer-map.yaml         the confirmed mapping for this job
  holdout.json           spot levels withheld from the validation build
  round-<n>/
    build/               builder output: scene.json, model.skp, build-log.json
    eval/                evaluator output: model copy, evidence/, verdict.json
```

The builder writes only in `build/`. The evaluator writes only in `eval/`.
The verdict file is the only thing passed from the evaluator back to the
builder.
