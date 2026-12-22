#!/usr/bin/env python3
"""Housekeeping report: which open PRs are ready to merge and which worktrees main already holds.

Changes nothing: it fetches, and checks each PR's merge result in a throwaway detached worktree
(no branch) that it removes again. SKILL.md says what to do with the report.
The repo's suites come from .claude/tracks.json ("suites": name, paths, run).
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

BASES = {"main", "track-b"}  # release/* PRs belong to /release
HOMES = {"track-a", "track-b"}  # the tracks' permanent worktrees, never removed
BUSY = {"working", "blocked", "waiting"}


def run(*cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stderr}")
    return r


def git(*args, cwd=None, check=True):
    return run("git", *args, cwd=cwd, check=check).stdout.strip()


REPO = run("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner").stdout.strip()


def suites(root):
    with open(os.path.join(root, ".claude", "tracks.json")) as f:
        return json.load(f)["suites"]


def suites_needed(files, all_suites):
    """The suites whose paths the change touches; Markdown and .scratch/ need none."""
    code = [f for f in files if not f.endswith(".md") and not f.startswith(".scratch/")]
    return [s for s in all_suites if any(f.startswith(tuple(s["paths"])) for f in code)]


def checks_failed(pr):
    """GitHub's checks on the PR: None when it has none, else the names that did not pass."""
    rollup = pr.get("statusCheckRollup") or []
    if not rollup:
        return None
    ok = {"SUCCESS", "NEUTRAL", "SKIPPED"}
    return [c.get("name") or c.get("context") for c in rollup if (c.get("conclusion") or c.get("state")) not in ok]


def check_merge_result(pr, root):
    """Reasons the PR's merge into its base is not ready; empty when it is."""
    failed = checks_failed(pr)
    if failed is not None:  # the repo has CI: trust it rather than rerun the suites here
        return [f"check {n} did not pass" for n in failed]
    sha = pr["headRefOid"]
    git("fetch", "origin", "-q", f"pull/{pr['number']}/head", cwd=root)
    tmp = tempfile.mkdtemp(prefix=f"hk-pr-{pr['number']}-")
    try:
        git("worktree", "add", "-q", "--detach", tmp, f"origin/{pr['baseRefName']}", cwd=root)
        if run("git", "merge", "-q", "--no-ff", "--no-commit", sha, cwd=tmp, check=False).returncode:
            return ["does not merge cleanly into its base (a conflict, or its head moved: rerun)"]
        files = git("diff", "--cached", "--name-only", "HEAD", cwd=tmp).splitlines()
        reasons = []
        for s in suites_needed(files, suites(root)):
            # ponytail: installs dependencies afresh per PR; a test ledger keyed on the tree would skip reruns
            if run("bash", "-c", s["run"], cwd=tmp, check=False).returncode:
                reasons.append(f"{s['name']} suite fails on the merged code")
            else:
                pr.setdefault("passed", []).append(s["name"])
        return reasons
    finally:
        run("git", "worktree", "remove", "--force", tmp, cwd=root, check=False)
        git("worktree", "prune", cwd=root, check=False)
        shutil.rmtree(tmp, ignore_errors=True)


def pr_report(root):
    fields = "number,title,baseRefName,headRefName,headRefOid,isDraft,mergeable,body,statusCheckRollup"
    prs = json.loads(run("gh", "pr", "list", "-R", REPO, "--state", "open",
                         "--limit", "500", "--json", fields).stdout)
    heads = {p["headRefName"] for p in prs}
    for pr in prs:
        reasons = []
        if pr["baseRefName"] not in BASES:
            stacked = pr["baseRefName"] in heads
            reasons.append(f"base {pr['baseRefName']}: "
                           + ("stacked on another PR" if stacked else "left to /release"))
        elif pr["headRefName"] == "track-b":
            reasons.append("track-b into main: /release")
        if pr["isDraft"]:
            reasons.append("draft")
        if pr["mergeable"] != "MERGEABLE":
            reasons.append(f"GitHub says {pr['mergeable']}")
        if not re.search(r"^#+\s*Code review", pr["body"] or "", re.M | re.I):
            reasons.append("no Code review section")
        if not reasons:
            reasons = check_merge_result(pr, root)
        pr["reasons"] = reasons
        pr["children"] = [p["number"] for p in prs if p["baseRefName"] == pr["headRefName"]]
    return prs


def busy_paths():
    r = run("orca", "agent", "list", "--json", check=False) if shutil.which("orca") else None
    try:
        agents = json.loads(r.stdout)["result"]["agents"]
    except (AttributeError, ValueError, KeyError, TypeError):
        return None  # Orca not reachable: the report says so
    return {(a.get("worktreeId") or "").split("::", 1)[-1]
            for a in agents if a.get("state") in BUSY}


def merged_pr(branch):
    """A merged PR from this branch: its work went in (a merge commit leaves it 0 ahead)."""
    if branch == "(detached)":
        return False
    r = run("gh", "pr", "list", "-R", REPO, "--state", "merged", "--head", branch,
            "--json", "number", check=False)
    return r.returncode == 0 and r.stdout.strip() not in ("", "[]")


def worktree_report(root, prs):
    main_tree = git("rev-parse", "origin/main^{tree}", cwd=root)
    open_heads = {p["headRefName"]: p["number"] for p in prs}
    busy = busy_paths()
    entries = git("worktree", "list", "--porcelain", cwd=root).split("\n\n")
    rows = []
    for i, entry in enumerate(entries):
        kv = dict(line.split(" ", 1) if " " in line else (line, "") for line in entry.splitlines())
        path = kv["worktree"]
        branch = kv.get("branch", "").removeprefix("refs/heads/") or "(detached)"
        if "/hk-pr-" in path:  # this script's own throwaway worktree
            continue
        if not os.path.isdir(path):
            reason = "its folder is gone: `git worktree prune` clears the entry"
        elif i == 0 or os.path.basename(path).lower() in HOMES or branch in HOMES:
            reason = "the main checkout or a track's home"
        elif os.path.realpath(path) == os.path.realpath(root):
            reason = "the report runs in it"
        elif "locked" in kv:
            reason = "locked"
        elif git("status", "--porcelain", cwd=path, check=False):
            reason = "uncommitted changes"
        elif branch in open_heads:
            reason = f"open PR #{open_heads[branch]}"
        elif busy is not None and path in busy:
            reason = "an Orca agent is working there"
        else:
            merged = run("git", "merge-tree", "--write-tree", "origin/main", "HEAD",
                         cwd=path, check=False)
            ahead = git("rev-list", "--count", "origin/main..HEAD", cwd=path, check=False)
            absorbed = merged.returncode == 0 and merged.stdout.split()[0] == main_tree
            if absorbed and (ahead != "0" or merged_pr(branch)):
                rows.append((path, branch, "REMOVE", "everything in it is on main"))
                continue
            reason = (f"{ahead} commit(s) whose changes main lacks" if not absorbed
                      else "no commits of its own and no merged PR: may be just started")
        rows.append((path, branch, "keep", reason))
    return rows, busy is None


def main():
    root = git("rev-parse", "--show-toplevel")
    git("fetch", "origin", "-q", cwd=root)
    prs = pr_report(root)
    print("## Open PRs")
    for pr in prs:
        verdict = "MERGE" if not pr["reasons"] else "skip: " + "; ".join(pr["reasons"])
        print(f"- #{pr['number']} {pr['baseRefName']} <- {pr['headRefName']}: {verdict}")
        print(f"  {pr['title']}")
        if pr.get("passed"):
            print(f"  suites passed on the merged code: {', '.join(pr['passed'])}")
        if pr["children"]:
            print(f"  retarget first (stacked on it): {pr['children']}")
    if not prs:
        print("- none open")
    rows, no_orca = worktree_report(root, prs)
    print("\n## Worktrees")
    if no_orca:
        print("- (Orca not reachable: agent activity unchecked)")
    for path, branch, verdict, reason in rows:
        print(f"- {verdict} {path} [{branch}]: {reason}")


if __name__ == "__main__":
    main()
