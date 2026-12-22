#!/usr/bin/env bash
# GitHub rules for the long-lived branches, and the merge settings /release and /housekeeping rely on.
# Adds what is missing; an existing ruleset of the same name is left as it is.
#   - "Long-lived branches": main, track-b and release/* can't be deleted or force-pushed.
#   - "Through PRs": main and release/* change only through a PR (no approval required).
set -euo pipefail

repo=$(gh repo view --json nameWithOwner -q .nameWithOwner)
if [ "$(gh repo view --json viewerCanAdminister -q .viewerCanAdminister)" != true ]; then
  echo "- not applied: this GitHub account is not an admin of $repo (rulesets and merge settings need admin)."
  echo "  An admin of $repo runs this script, or adds the two rulesets and settings below by hand."
  exit 2
fi
existing=$(gh api "repos/$repo/rulesets" -q '.[].name')

ruleset() {  # <name> <branches json> <rules json>
  if grep -qx "$1" <<<"$existing"; then
    echo "- ruleset \"$1\": exists, left as it is"
    return
  fi
  gh api -X POST "repos/$repo/rulesets" --input - >/dev/null <<EOF
{"name": "$1", "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": $2, "exclude": []}},
 "rules": $3}
EOF
  echo "- ruleset \"$1\": created"
}

ruleset "Long-lived branches" '["refs/heads/main", "refs/heads/track-b", "refs/heads/release/*"]' \
  '[{"type": "deletion"}, {"type": "non_fast_forward"}]'
ruleset "Through PRs" '["refs/heads/main", "refs/heads/release/*"]' \
  '[{"type": "pull_request", "parameters": {"required_approving_review_count": 0,
     "dismiss_stale_reviews_on_push": false, "require_code_owner_review": false,
     "require_last_push_approval": false, "required_review_thread_resolution": false}}]'

# merge commits for releases, squash for work PRs; GitHub deletes a merged head (never a protected one)
gh api -X PATCH "repos/$repo" -F allow_merge_commit=true -F allow_squash_merge=true \
  -F delete_branch_on_merge=true >/dev/null
echo "- merge settings: merge commits and squash allowed, merged heads deleted"
