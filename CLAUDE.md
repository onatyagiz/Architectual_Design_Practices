@AGENTS.md

## Branches and merging

These rules are for the main Claude Code session. The builder, evaluator and
spec-writer agents do not push, merge or delete branches.

- Work on a branch, never directly on `main`.
- When a branch is pushed to GitHub, open a pull request into `main` and merge
  it straight away, without asking first.
- Run the checks in `AGENTS.md` before pushing. If a check fails, or the pull
  request has conflicts, stop and say so instead of merging.
- After a merge, delete the merged branch on GitHub and locally, then update
  local `main` and switch to it.
- Delete any other branch that is already fully merged into `main`, on GitHub
  and locally. Never delete a branch that has commits `main` does not have.
- If no tool here can open or merge the pull request, say so. Do not push to
  `main` directly as a substitute.
