---
name: two-tracks
description: Sets up a two-track branch system in any GitHub repo. It creates track-b, release/staging and release/production on GitHub and the track-A and Track-B worktrees. It adds the Track A / Track B rules to the repo's CLAUDE.md or AGENTS.md, installs repo-level /release and /housekeeping skills, and protects the long-lived branches. Use it whenever the user wants Track A and Track B, staging and production branches, a release flow, or /release or /housekeeping in a repo that lacks them. Use it also to check or repair a repo that has only part of the system, even when the user doesn't say "two tracks".
---

# Two tracks

The system runs two lines of work in one repo, so one can ship while the other builds:

`track-b` → `main` → `release/staging` → `release/production`

Track A works from `main`. Track B builds up on `track-b` and joins `main` only when the user asks. `/release` moves code down the line by merge-commit PRs. `/housekeeping` merges the ready work PRs and removes what main has absorbed. This skill installs all of that in the current repo, adding only what is missing and never moving a branch that exists, so it is safe to run again on a repo that is half set up.

Invoking the skill authorizes every step below in the current repo, except the two marked **ask**.

`<skill dir>` below is this skill's base directory, shown when the skill loads.

## 0. Look first

From the repo's main checkout (not a worktree), with `gh auth status` signed in:

```bash
git remote get-url origin && git ls-remote --heads origin
ls CLAUDE.md AGENTS.md .claude/skills .claude/tracks.json .github/workflows 2>/dev/null
gh api "repos/$(gh repo view --json nameWithOwner -q .nameWithOwner)/rulesets" -q '.[].name'
```

Stop and tell the user if there is no GitHub `origin` or it has no `main`. Then give a one-line plan: what exists and what this run will add.

## 1. The repo's files, on main

These go in first: once step 3 protects `main`, changes reach it only through PRs.

1. **`.claude/tracks.json`**: the suites `/release` and `/housekeeping` run, and the health URLs when the repo deploys:

   ```json
   {
     "suites": [
       {"name": "backend", "paths": ["backend/"], "run": "cd backend && uv run pytest -q"},
       {"name": "frontend", "paths": ["frontend/"], "run": "cd frontend && npm ci --silent && npm test && npm run typecheck"}
     ],
     "deploy": {"staging": {"health": ""}, "production": {"health": ""}}
   }
   ```

   Find the real commands in the repo: its README, AGENTS.md or CLAUDE.md, `package.json` scripts, `pyproject.toml`, `Makefile`, CI workflows. Each `run` executes in a fresh checkout with no dependencies installed, so it installs what it needs (`npm ci`; `uv run` installs by itself). `paths` are the path prefixes whose changes need that suite. Leave out `deploy` when nothing deploys from the release branches. If a workflow deploys on a push to plain `staging` or `production`, change its trigger to `release/staging` and `release/production`.
2. **The skills**: copy `assets/release/` to `.claude/skills/release/` and `assets/housekeeping/` to `.claude/skills/housekeeping/`. If the repo already has one of them, compare it with the asset and keep the repo's version unless it lacks the track system. Say which one you kept.
3. **The rules**: add `assets/track-rules.md` to the file the repo's sessions read. That is `AGENTS.md` when `CLAUDE.md` imports it (`@AGENTS.md`) or there is no `CLAUDE.md`, and `CLAUDE.md` otherwise. Skip it if a "Track A and Track B" heading is already there. Fit it to the repo: drop the migrations clause if the repo has none.
4. **Commit and push to main**: respect the repo's own rules (file-size limits, pre-commit hooks, its tests). Run its suites once to see that `tracks.json` is right. Commit with the attribution lines the session asks for, then `git push origin main`. If `main` already refuses direct pushes, push a branch and open a PR into `main` instead, and tell the user it waits for their merge.

## 2. Branches and worktrees

```bash
bash <skill dir>/scripts/branches.sh
```

It creates the missing `track-b`, `release/staging` and `release/production` on origin from `origin/main`. A plain `staging` or `production` that already exists seeds its `release/` successor instead, so whatever was deployed stays deployed. It also creates the two track homes: `track-A` on a local `track-a` that follows `origin/main`, and `Track-B` on `track-b`. Both go under `~/orca/workspaces/<repo>/`, made by Orca when it knows the repo and by `git worktree add` otherwise. Pass `--worktrees <dir>` for another place.

**Ask** before deleting a plain `staging` or `production` the script reported as legacy. The user may have deploys or habits that still use it. On a yes: `git push origin --delete <branch>`.

## 3. Protect the long-lived branches

```bash
bash <skill dir>/scripts/protect.sh
```

It adds two GitHub rulesets:
- "Long-lived branches": `main`, `track-b` and `release/*` can be neither deleted nor force-pushed.
- "Through PRs": `main` and `release/*` change only through PRs, with no approval required.

It also allows merge commits (releases) and squash (work PRs), and makes GitHub delete a merged PR's head, which never applies to the protected branches.

It needs admin rights on the repo: without them it changes nothing and exits 2. GitHub also refuses rulesets on a private repo of a free plan. Either way, say so and name who can apply it; don't work around it. If the organisation already has rulesets covering `release/*`, leave them; the repo's rulesets add `main` and `track-b`. Tell the user plainly that direct pushes to `main` stop working from now on: work reaches it by PR, as Track A's rule says.

## 4. Check and report

```bash
git fetch origin -q && git ls-remote --heads origin && git worktree list
python3 .claude/skills/housekeeping/branches.py   # the copied script runs in this repo
```

Report:
- each branch on origin, created or left;
- the two worktrees and their paths;
- the files added to main, with the commit;
- the rulesets, created, left, or refused;
- anything left to the user: a legacy branch, a deploy trigger, a missing health URL, or a PR waiting for merge.

**Ask** nothing else; offer `/release` for the first alignment report.
