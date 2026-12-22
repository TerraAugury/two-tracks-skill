---
name: housekeeping
description: Tidies this repo's GitHub and local checkouts. Merges every open PR into main or track-b that is ready (not a draft, no conflicts, a Code review section, its checks or suites passed on the merged code), then removes every worktree whose work main already holds, deletes every done branch and fast-forwards local main, track-a and track-b to origin. Use whenever asked for housekeeping, to clean up or tidy the repo, to merge the open / pending / waiting PRs, to clear out old or stale worktrees or branches, or "what's still lying around?", even when the word housekeeping isn't used.
---

# Housekeeping

Four jobs, in this order: merge the ready open PRs, remove the worktrees main has absorbed, delete the done branches (each job often makes the next one's rows: a merge frees a worktree, a removed worktree frees its branch), then align the long-lived branches with origin.

A request for housekeeping is the authorization to merge the PRs the report marks `MERGE`, remove the worktrees it marks `REMOVE`, delete the branches `branches.py` marks `DELETE` and fast-forward the long-lived branches (step 5), without asking first. It authorizes nothing else. A request for a report, a dry run or "what would you clean" is step 1 only.

`main`, `track-a`, `track-b` and `release/*` are long-lived (the repo rules › Track A and Track B): the scripts never list them.

## 1. The report

From any worktree of this repo:

```bash
python3 .claude/skills/housekeeping/housekeeping.py
```

It fetches and changes nothing. A PR with GitHub checks is judged by them. A PR without checks is tested here: the script puts its merge into its base in a throwaway detached worktree (no branch is created), runs the suites of `.claude/tracks.json` whose paths it touches, and removes the worktree.

**Open PRs.** A PR is marked `MERGE` only when all of these hold:
- Its base is `main` or `track-b`. PRs into `release/*`, and `track-b` into `main`, are left to `/release`. A PR whose base is another PR's branch is stacked: it waits until its parent merges and it is retargeted.
- It is not a draft, and GitHub says `MERGEABLE`. `UNKNOWN` means GitHub is still computing mergeability: run the report again in a minute.
- Its body has a `Code review` heading.
- Its checks passed, or, without checks, each suite it touches passes on the merged code. A PR touching only Markdown or `.scratch/` needs no suite.

Any other verdict names the gates it failed. A skipped PR is reported, not fixed: running its suites or adding its Code review section is the work of the session that owns the PR.

**Worktrees.** A worktree is marked `REMOVE` only when merging its `HEAD` into `origin/main` changes nothing, and it had work of its own: commits that main lacks (a squash merge, which `rev-list` alone misses), or a merged PR from its branch. A worktree is kept when it:
- is the main checkout, `track-A` or `Track-B` (the tracks' permanent homes), or the worktree the report runs in;
- has no commits of its own and no merged PR (it may have just been started);
- has a folder that is gone (`git worktree prune` clears the entry);
- has uncommitted changes, is locked, or has an open PR from its branch;
- has an Orca agent `working`, `blocked` or `waiting` in it, because that session may be about to commit.

## 2. Merge the ready PRs

One PR at a time, because each merge moves its base and changes the next PR's merge result. `<repo>` is `gh repo view --json nameWithOwner -q .nameWithOwner`.

1. The PR is still the one the report tested: `gh pr view <N> -R <repo> --json state,headRefOid` is `OPEN` with the same head. If anything changed, go back to step 1.
2. If the report lists `retarget first` for it, retarget those child PRs onto this PR's base (`gh pr edit <child> -R <repo> --base <base>`): GitHub's deletion of this PR's head would close them otherwise.
3. `gh pr merge <N> -R <repo> --squash`, the style for work PRs. Step 4 deletes its local branch once the merge is verified.
4. Verify on values, never on gh's exit code: `git fetch origin -q`; `gh pr view <N> -R <repo> --json state,mergeCommit -q '.state + " " + .mergeCommit.oid'` prints `MERGED <sha>`, and `git merge-base --is-ancestor <sha> origin/<base>` succeeds.
5. Run step 1 again before the next PR.

## 3. Remove the absorbed worktrees

Run the report again after the last merge, then for each `REMOVE` row:

```bash
orca worktree rm --worktree "path:<path>"   # a worktree Orca manages
git worktree remove <path>                   # one Orca doesn't know
```

Never pass `--force`. If a removal refuses, something is in that worktree that the report missed: leave it and report the refusal.

## 4. Delete the done branches

Run the branch report after the last removal:

```bash
python3 .claude/skills/housekeeping/branches.py
```

It fetches and changes nothing. A local branch is `DELETE` only when it is checked out in no worktree, has no open PR, merging it into `origin/main` or `origin/track-b` changes nothing, and it had work of its own (commits, or a merged PR). Every other branch is `keep`, with the reason. For each `DELETE` row:

```bash
git branch -D <branch>              # -D: a squash merge leaves the commits unmerged by ancestry, their changes on main
git push origin --delete <branch>   # only for a row marked "(also on origin)"
```

## 5. Align the long-lived branches

Fast-forward each local long-lived branch to its origin: `main` and `track-a` to `origin/main`, `track-b` to `origin/track-b`. After `git fetch origin -q --prune`, for each one:
- Checked out in a worktree whose `git status --porcelain` is empty: `[ "$(git -C <worktree> branch --show-current)" = <branch> ] && git -C <worktree> merge --ff-only origin/<base>`, in one command, because another session may switch that worktree's branch at any moment.
- Checked out nowhere: `git fetch . origin/<base>:<branch>` (it refuses anything but a fast-forward).
- A dirty worktree, a branch ahead of or diverged from its origin, or `origin/track-b` gone: leave it and name it in the report.

Done when `git rev-list --left-right --count <branch>...origin/<base>` prints `0 0` for each of the three, or the branch is named with the reason it was left.

## Report

- **PRs**: each one merged, with its merge commit; each one skipped, with the reason from the report.
- **Worktrees**: each one removed, with its branch; each one kept, with the reason.
- **Branches**: how many were deleted, and each one kept with its reason.
- **Long-lived branches**: `main`, `track-a` and `track-b`, each fast-forwarded (from which commit) or left (with the reason).
- **Follow-ups**: a track's home left on a merged branch, and `track-b` behind `main` (a Track B task merges it).
