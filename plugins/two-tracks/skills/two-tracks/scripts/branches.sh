#!/usr/bin/env bash
# The long-lived branches on origin, and the two track worktrees. Run from the repo's main checkout.
# Creates only what is missing; never moves, renames or deletes a branch that exists.
#   branches.sh [--worktrees <dir>]   default dir: ~/orca/workspaces/<repo name>
set -euo pipefail

root=$(git rev-parse --show-toplevel)
name=$(basename "$root")
wt_dir="$HOME/orca/workspaces/$name"
if [ "${1:-}" = "--worktrees" ]; then wt_dir=$2; fi

git -C "$root" remote get-url origin >/dev/null || { echo "no origin remote: add one first"; exit 1; }
git -C "$root" fetch origin -q --prune
git -C "$root" rev-parse -q --verify origin/main >/dev/null || { echo "origin has no main: push main first"; exit 1; }

echo "## Branches on origin"
for b in track-b release/staging release/production; do
  if sha=$(git -C "$root" rev-parse -q --verify "origin/$b"); then
    echo "- $b: exists at ${sha:0:7}, left as it is"
    continue
  fi
  legacy=${b#release/}  # a plain staging / production keeps what it deployed
  from=origin/main
  if [ "$b" != "$legacy" ] && git -C "$root" rev-parse -q --verify "origin/$legacy" >/dev/null; then from=origin/$legacy; fi
  git -C "$root" push -q origin "$from:refs/heads/$b"
  echo "- $b: created from $from"
  if [ "$from" != origin/main ]; then echo "  legacy branch $legacy still on origin: delete it only once the user agrees"; fi
done
git -C "$root" fetch origin -q

echo "## Track worktrees in $wt_dir"
mkdir -p "$wt_dir"
add_worktree() {  # <folder> <branch> <base>
  local folder=$1 branch=$2 base=$3 path="$wt_dir/$1"
  if git -C "$root" worktree list --porcelain | grep -qx "branch refs/heads/$branch"; then
    echo "- $folder: $branch is already checked out in a worktree, left"
    return
  fi
  if command -v orca >/dev/null && ! git -C "$root" rev-parse -q --verify "refs/heads/$branch" >/dev/null &&
     orca worktree create --repo "path:$root" --name "$folder" --branch "$branch" --base-branch "$base" \
       --no-parent --setup skip --json >/dev/null 2>&1; then
    echo "- $folder: created by Orca on $branch"
  elif git -C "$root" rev-parse -q --verify "refs/heads/$branch" >/dev/null; then
    git -C "$root" worktree add -q "$path" "$branch"
    echo "- $folder: $path on the existing $branch"
  else
    git -C "$root" worktree add -q -b "$branch" "$path" "$base"
    echo "- $folder: $path on a new $branch"
  fi
  git -C "$root" branch -q --set-upstream-to="$base" "$branch"
}
add_worktree track-A track-a origin/main
add_worktree Track-B track-b origin/track-b
