#!/usr/bin/env bash
# The gift wrapper: take the night's dispatch and hang it somewhere people can see.
#
# Default destination is a GitHub issue on the gallery repo. If a Slack
# connector is available in the session, the automation also posts there.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"

REPO="${TWELVE_NIGHTS_REPO:-isHeSatoshi/twelve-nights}"
STAMP="$(date +%F)"
TITLE="Night ${STAMP} - 'Twas the Night"

if ! command -v gh >/dev/null 2>&1; then
  echo "gh not available" >&2
  exit 1
fi

BODY="$(cat out/latest.md)"

EXISTING="$(gh issue list --repo "$REPO" --state all --search "\"$TITLE\" in:title" \
  --json number --limit 1 --jq '.[0].number' 2>/dev/null || true)"

if [[ -n "${EXISTING:-}" && "$EXISTING" != "null" ]]; then
  gh issue edit "$EXISTING" --repo "$REPO" --title "$TITLE" --body "$BODY" >/dev/null
  echo "updated issue #${EXISTING} on ${REPO}"
else
  URL="$(gh issue create --repo "$REPO" --title "$TITLE" --body "$BODY" 2>/dev/null || true)"
  echo "created issue on ${REPO}: ${URL}"
fi

# The card is the gift wrapping; keep a copy next to the issue.
if [[ -f out/card.png ]]; then
  mkdir -p out/issues
  cp -f out/card.png "out/issues/${STAMP}.png"
  git add -f "out/issues/${STAMP}.png" >/dev/null 2>&1 || true
  git commit -q -m "Gift wrap: ${STAMP}" >/dev/null 2>&1 || true
  git push -q origin HEAD >/dev/null 2>&1 || true
fi

echo "wrapped."
