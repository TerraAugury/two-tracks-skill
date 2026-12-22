---
name: release
description: Moves code between this repo's long-lived branches. Use when asked whether main, Track A, Track B, staging and production are aligned, to merge track-b into main, to release / merge / deploy main to staging, or to release / deploy / go live with staging on production (prod).
---

# Release

Four branches carry the code from work to production: `track-b` (Track B's work) → `main` (Track A and everything shipped) → `release/staging` → `release/production`. Production only ever takes `release/staging` itself: nothing reaches production that staging hasn't had. Each move is a **merge-commit PR**, opened and merged with `gh`. `<repo>` below is `gh repo view --json nameWithOwner -q .nameWithOwner`.

Run step 1 for every request, then only the move asked for. A request to merge is the authorization to merge: open, merge and verify without stopping to ask, unless a check below fails. The same request authorizes the two writes this skill makes to the other track's branches, and nothing more there: recreating `track-b` (step 2.6) and fast-forwarding `track-a` (step 3.1).

`.claude/tracks.json` names the repo's suites (`suites`: name, paths, run) and, when the repo deploys, each environment's health URL (`deploy.staging.health`, `deploy.production.health`). A deploy is a GitHub workflow triggered by a push to `release/staging` or `release/production`; with none, steps 3.6–3.7 and 4.7–4.8 are skipped and the report says the release deployed nothing.

Every `origin/…` ref is the last fetch's: `git fetch origin -q` after each merge, before reading or pushing one.

## 1. Alignment

```bash
git fetch origin -q
git rev-list --left-right --count origin/main...origin/track-b
git rev-list --left-right --count origin/main...origin/release/staging
git rev-list --left-right --count origin/main...track-a
git rev-list --left-right --count origin/release/staging...origin/release/production
git worktree list
```

Report one table: each branch against `origin/main`, behind / ahead, and what the difference is (`git log --oneline --first-parent A..B`, with its PRs). Include `track-a` and the branch each worktree has checked out.

How to read it:
- `track-b` ahead of main is normal: Track B's work waiting for its merge. `main` commits missing from `track-b` mean main must be merged into `track-b` first.
- `release/staging` always shows commits main lacks: its own release merge commits. It holds nothing main lacks when `git log --oneline --no-merges origin/main..origin/release/staging` is empty.
- `release/production` is read against `release/staging`: what staging has that production lacks is the next production release.

## 2. track-b into main

Only when the user asks for it: Track B reaches staging through main.

1. **Main is already in track-b**: `git rev-list --count origin/track-b..origin/main` is 0. If not, stop: merging main into `track-b` is a Track B task (the repo rules › Track A and Track B).
2. **Suites on that tree**: in a throwaway worktree detached at `origin/track-b` (`git worktree add --detach <scratchpad>/rel origin/track-b`), run every suite's `run` from `.claude/tracks.json`; remove the worktree after. A failing suite stops the move.
3. **PR**: list the PRs merged into `track-b` since the last Track B merge (`gh pr list -R <repo> --state merged --base track-b`), body as in [Bodies](#bodies), then `gh pr create -R <repo> --base main --head track-b --title "Track B into main: <topics>" --body-file <scratchpad>/pr_body.md`.
4. **Merge**: record `TB=$(git rev-parse origin/track-b)`, then `gh pr merge <N> -R <repo> --merge`, never `--delete-branch`. A merge commit keeps main in `track-b`'s history; a squash makes every later merge conflict on everything.
5. **Verified**: `git fetch origin -q`; `gh pr view <N> -R <repo> --json state -q .state` prints `MERGED` and `git merge-base --is-ancestor $TB origin/main` succeeds. Gate on these values, never on gh's exit code.
6. **track-b again at main**: if `origin/track-b` is gone (a repo that deletes merged heads), `git push origin origin/main:refs/heads/track-b`. If it is there, it is fast-forwarded by its next Track B task; leave it.

## 3. main into staging

1. **Track A is aligned with main**:
   - `git log --oneline origin/main..track-a` is empty. Commits there are Track A work that never reached main: stop and show them to the user.
   - `track-a` behind main: fast-forward it. If the track-A worktree has it checked out and is clean, `git -C <track-A worktree> merge --ff-only origin/main`; if no worktree has it checked out, `git fetch . origin/main:track-a`. Leave a dirty worktree alone and name it.
   - Open PRs into main (`gh pr list -R <repo> --base main --state open`): ask the user, for each, whether to wait for it or release without it.
2. **Staging holds nothing main lacks**: `git log --oneline --no-merges origin/main..origin/release/staging` is empty, and `git merge-tree --write-tree origin/release/staging origin/main` exits 0. A commit there is a fix made on staging alone: stop and show it to the user.
3. **Suites on main's tip**: as step 2.2, detached at `origin/main`.
4. **What ships**: `PREV=$(git merge-base origin/release/staging origin/main)`; `git log --oneline --first-parent $PREV..origin/main`; `git diff --name-only $PREV origin/main`. A new migration, environment variable, secret or dependency in that diff goes under Merge Danger; ask the user whether a new variable or secret is already set where staging runs.
5. **PR and merge**: head `main`, base `release/staging`, title `Release main to staging: <topics>`, body as in [Bodies](#bodies). `gh pr merge <N> -R <repo> --merge`, never `--delete-branch` (the head is `main`). Verify as step 2.5 with `origin/main` in `origin/release/staging`.
6. **Deploy run**: poll `gh run list -R <repo> --branch release/staging --json databaseId,headSha,status` until a run's `headSha` is `$(git rev-parse origin/release/staging)`, then `gh run watch <id> -R <repo> --exit-status`.
7. **Up**: a green run does not prove the new build serves. With `deploy.staging.health` set, poll it with `curl -s -m 30` every 20 s until it answers; if its answer names a commit, wait until it names `origin/release/staging`'s tip. Still the old build 15 minutes after the green run: stop and tell the user.

Done when staging's branch holds this release and, if the repo deploys, staging serves it.

## 4. staging into production

Only when the user asks for a production release. The PR's head is `release/staging`, never `main` or a feature branch. Work on main not yet on staging doesn't ship; name it, and if the user wants it, run section 3 first.

1. **Staging proven**: `S=$(git rev-parse origin/release/staging)`. If the repo deploys, the staging run whose `headSha` is `$S` concluded `success` and staging serves it (step 3.7). Otherwise production waits.
2. **Production holds nothing staging lacks**: `git diff --quiet $(git merge-base origin/release/production origin/release/staging) origin/release/production` succeeds. A difference is a fix made on production alone: stop and show it to the user.
3. **No production deploy in flight**: `gh run list -R <repo> --branch release/production --limit 3` shows none `queued`, `waiting` or `in_progress`; if one is, watch it, fetch, and start again at step 4.1.
4. **What ships**: `git log --oneline --first-parent origin/release/production..origin/release/staging` and `git diff --name-only origin/release/production origin/release/staging`, read as step 3.4 for production.
5. **PR**: head `release/staging`, base `release/production`, title `Release staging to production: <topics>`, body as in [Bodies](#bodies). If the branch rules ask for a review, open it, tell the user it waits for that approval, and stop there.
6. **Merge**: `git fetch origin -q`; `origin/release/staging` must still be `$S` (if it moved, start again at step 4.1). `gh pr merge <N> -R <repo> --merge --match-head-commit $S`, never `--delete-branch`. Verify as step 2.5 with `$S` in `origin/release/production`, then `git diff --quiet origin/release/staging origin/release/production`: production's tree is staging's.
7. **Deploy run**: as step 3.6 with `--branch release/production`.
8. **Up**: as step 3.7 with `deploy.production.health`.

Done when production's tree is staging's and, if the repo deploys, production serves this release.

## Bodies

Write the body to the session scratchpad. Sections, in order:

- **Summary**: one line on what moves, then the PRs, `#N Title` each, or the `--first-parent` log as a `text` block.
- **Evidence**: each suite run with its result and the tree it ran on; for production, also the staging run of `$S`.
- **Code review**: each PR listed carries its own Code review section; this PR adds no code.
- **Merge Danger**: `**Door:** two-way` (one-way when a migration drops or rewrites data), then every migration, environment variable, dependency or manual step, or "none", with the file count.
- End with the attribution line from the session's instructions.

## Report

The alignment table of step 1, before and after. Then PR numbers and merge state, the deploy run and the health check that proved the new build (or "deploys nothing"), and every branch now behind main that the next task must fast-forward (the Track-B worktree's `track-b`, `track-a`, open feature branches).
