@AGENTS.md

## Branches and merging

These rules are for the main Claude Code session. The builder, evaluator and
spec-writer agents do not push, merge or delete branches.

- Start every session by bringing local `main` up to date with GitHub
  (`git fetch origin`, then fast-forward `main`), before reading or changing
  anything else. Start new work on a branch made from that `main`.
- If the session opens on another branch, or with uncommitted changes, still
  fetch and say how that work stands against `origin/main`. Do not discard,
  stash or overwrite it to get to `main`.
- If `main` cannot be fast-forwarded, or GitHub cannot be reached, stop and
  say so. Do not reset `main` or force anything.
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

## Design process record

`docs/case-study/process-log.md` is a running record of how this framework is
designed, kept for a case study. These rules are for the main Claude Code
session.

- After each piece of work that changes the design, finds a fault or settles
  a decision, add an entry to the timeline in the same branch as the work.
  Follow "How this record is kept" at the top of that file.
- Add to the record; do not rewrite earlier entries. Correct a mistake with a
  dated note under the entry.
- Do not name the client or the site, and do not copy drawings or
  screenshots of them into the repository.
