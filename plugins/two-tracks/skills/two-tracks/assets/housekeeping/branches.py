#!/usr/bin/env python3
"""Done branches: the local branches whose work main or track-b already holds (the repo rules › A done branch is deleted).

Changes nothing: it fetches and reads. A branch is DELETE when it is checked out in no worktree, has no open PR,
merging it into origin/main or origin/track-b changes nothing, and it had work of its own (commits, or a merged PR).
The long-lived branches are never listed. SKILL.md says what to do with the report.
"""

import json

from housekeeping import REPO, git, run

LONG_LIVED = {"main", "track-a", "track-b"}  # and release/*: never deleted
BASES = ("origin/main", "origin/track-b")


def prs(state):
    fields = "headRefName,headRefOid,baseRefName"
    return json.loads(run("gh", "pr", "list", "-R", REPO, "--state", state, "--limit", "5000", "--json", fields).stdout)


def held_by(ref, root, trees):
    """The base whose tree merging `ref` into leaves unchanged, or None."""
    for base, tree in trees.items():
        merged = run("git", "merge-tree", "--write-tree", base, ref, cwd=root, check=False)
        if merged.returncode == 0 and merged.stdout.split()[0] == tree:
            return base
    return None


def verdict(branch, root, trees, merged_tips, on_origin):
    """DELETE or keep, with the reason."""
    base = held_by(branch, root, trees)
    if base is None:
        return "keep", "changes neither main nor track-b holds"
    tip = git("rev-parse", branch, cwd=root)
    if git("rev-list", "--count", f"{base}..{branch}", cwd=root) == "0" and tip not in merged_tips:
        return "keep", "no commits of its own and no merged PR at its tip: may be just started"
    if on_origin and held_by(f"origin/{branch}", root, trees) is None:
        return "keep", f"origin/{branch} has changes neither main nor track-b holds"
    return "DELETE", f"everything in it is on {base.removeprefix('origin/')}"


def main():
    root = git("rev-parse", "--show-toplevel")
    git("fetch", "origin", "-q", "--prune", cwd=root)
    trees = {base: tree for base in BASES  # a base GitHub just deleted (track-b, until /release recreates it) is skipped
             if (tree := git("rev-parse", "--verify", "-q", f"{base}^{{tree}}", cwd=root, check=False))}
    checked_out = {line.removeprefix("branch refs/heads/")
                   for line in git("worktree", "list", "--porcelain", cwd=root).splitlines()
                   if line.startswith("branch ")}
    open_prs = prs("open")
    open_heads = {pr["headRefName"] for pr in open_prs}
    open_bases = {pr["baseRefName"] for pr in open_prs}  # a stacked PR's parent: deleting it closes the child
    merged_tips = {pr["headRefOid"] for pr in prs("merged")}  # by commit: a branch name can be reused
    remote = set(git("for-each-ref", "--format=%(refname:lstrip=3)", "refs/remotes/origin", cwd=root).split())
    print("## Branches")
    for branch in git("for-each-ref", "--format=%(refname:short)", "refs/heads", cwd=root).split():
        if branch in LONG_LIVED or branch.startswith("release/"):
            continue
        if branch in checked_out:
            row = ("keep", "checked out in a worktree")
        elif branch in open_heads:
            row = ("keep", "open PR")
        elif branch in open_bases:
            row = ("keep", "an open PR targets it")
        else:
            row = verdict(branch, root, trees, merged_tips, branch in remote)
        marker = " (also on origin)" if branch in remote and row[0] == "DELETE" else ""
        print(f"- {row[0]} {branch}{marker}: {row[1]}")


if __name__ == "__main__":
    main()
