#!/usr/bin/env bash
# The gift wrapper: take the night's dispatch and hang it somewhere people can see.
#
# Default destination is a GitHub issue on the gallery repo. If a Slack
# connector is available in the session, the automation also posts there.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"

REPO="${TWELVE_NIGHTS_REPO:-isHeSatoshi/twelve-nights}"
BRANCH="${TWELVE_NIGHTS_BRANCH:-main}"
STAMP="$(date +%F)"
TITLE="Gift Wrapping (chained) - Night ${STAMP} - 'Twas the Night"

if ! command -v gh >/dev/null 2>&1; then
  echo "gh not available" >&2
  exit 1
fi

# The card is the gift wrapping; keep a copy next to the issue and push it
# first, so the image in the issue body resolves as soon as the issue exists.
if [[ -f out/card.png ]]; then
  mkdir -p out/issues
  cp -f out/card.png "out/issues/${STAMP}.png"
  git add -f "out/issues/${STAMP}.png" >/dev/null 2>&1 || true
  if ! git diff --cached --quiet; then
    git commit -q -m "Gift wrap: ${STAMP}" >/dev/null 2>&1 || true
  fi
  # A global credential.helper may point at a gh path that no longer exists
  # after an upgrade, so resolve the installed gh and offer it as a fallback.
  GH_BIN="$(command -v gh || true)"
  if [[ -n "$GH_BIN" ]]; then
    git -c "credential.https://github.com.helper=!${GH_BIN} auth git-credential" \
        -c "credential.https://gist.github.com.helper=!${GH_BIN} auth git-credential" \
        push -q origin "HEAD:refs/heads/${BRANCH}" >/dev/null 2>&1 \
      || echo "push failed for the wrapped card" >&2
  else
    git push -q origin "HEAD:refs/heads/${BRANCH}" >/dev/null 2>&1 \
      || echo "push failed for the wrapped card" >&2
  fi
fi

BODY="$(cat out/latest.md)"

# The card is the gift; show it at the top of the issue so people can see it.
CARD_URL="https://raw.githubusercontent.com/${REPO}/${BRANCH}/out/issues/${STAMP}.png"
if [[ -f out/card.png ]]; then
  BODY="![Night ${STAMP} card](${CARD_URL})

${BODY}"
fi

EXISTING="$(gh issue list --repo "$REPO" --state all --search "\"Night ${STAMP}\" in:title" \
  --json number --limit 1 --jq '.[0].number' 2>/dev/null || true)"

if [[ -n "${EXISTING:-}" && "$EXISTING" != "null" ]]; then
  gh issue edit "$EXISTING" --repo "$REPO" --title "$TITLE" --body "$BODY" >/dev/null
  echo "updated issue #${EXISTING} on ${REPO}"
else
  URL="$(gh issue create --repo "$REPO" --title "$TITLE" --body "$BODY" 2>/dev/null || true)"
  echo "created issue on ${REPO}: ${URL}"
fi

echo "wrapped."
