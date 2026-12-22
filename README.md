# two-tracks

A Claude Code skill that sets up the Track A / Track B branch system in a GitHub repo:
`track-b` -> `main` -> `release/staging` -> `release/production`, the `track-A` and `Track-B`
worktrees, the track rules in CLAUDE.md/AGENTS.md, repo-level `/release` and `/housekeeping`
skills, and GitHub rulesets protecting the long-lived branches.

## Install

In Claude Code:

    /plugin marketplace add TerraAugury/two-tracks-skill
    /plugin install two-tracks@two-tracks

Update later with `/plugin marketplace update two-tracks`. The repo is private: your `gh`/git
login needs read access to it.

Then, in a repo's main checkout: "set this repo up with two tracks".

## Needs

- `gh` signed in (`gh auth status`), `git`, `python3`
- Admin rights on the target repo for the branch rulesets; without them that step is skipped and reported
- Orca is optional: without it the worktrees are made with `git worktree add` under `~/orca/workspaces/<repo>/`

## Note

Running it on a repo pushes the setup files to `main`, creates branches on origin and turns on
"PRs only" for `main` and `release/*`. Re-running is safe: it only adds what is missing.

The matching Orca ticket panel (Track filter): `TerraAugury/orca-mattpocock-workflow-tracks`.

## License

MIT, see `LICENSE`.
