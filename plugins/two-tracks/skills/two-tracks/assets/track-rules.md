## Track A and Track B

Two tracks share this repo so that one can ship while the other builds. `track-b` → `main` → `release/staging` → `release/production`: `/release` moves code along it, `/housekeeping` tidies PRs, worktrees and branches. Suites and deploy health URLs: `.claude/tracks.json`.

- **Track A** (worktree `track-A`, resting on `track-a`): branches from `main`, PRs into `main`.
- **Track B** (worktree `Track-B`, on `track-b`): branches from `track-b`, PRs into `track-b` (`gh pr create --base track-b`); never a PR into `main`, and `track-b` is merged into `main` only when the user asks (`/release`).
- **Merge `main` into `track-b`** at the start of every Track B task and before every Track B PR, whenever `git log origin/track-b..origin/main` shows commits: a plain merge, never a rebase or force-push (the branch is shared). On the result, `git grep -nE '^(<<<<<<<|>>>>>>>) '` returns nothing, the database migrations (if any) have one head, and the suites pass; then push `track-b`. Resolve conflicts keeping Track A's decisions; ask when unclear.
- Never edit, commit or push in the other track's worktree or branches, and never cherry-pick from them: Track A reaches Track B only through `main`.
- `release/staging` and `release/production` move only through `/release`, by merge-commit PRs; production only takes `release/staging`.

### A done branch is deleted

A branch's work is done once its PR reads `MERGED` (`gh pr view <N> --json state`) and its merge commit is on `origin/<base>` (`git merge-base --is-ancestor`); gh's exit code alone proves nothing. Then its worktree is removed and its branch deleted, locally and on origin (`/housekeeping`). `main`, `track-a`, `track-b` and `release/*` are long-lived and never deleted.
