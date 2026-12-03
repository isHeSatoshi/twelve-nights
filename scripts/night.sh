#!/usr/bin/env bash
# The Night Sweep: mine the workshop, render the dispatch, publish the gift.
#
#   sweep.py  -> data/history.json   (the record)
#   render.py -> out/latest.md/.html (the words + the card)
#   card.sh   -> out/card.png        (the shareable picture)
#   git push  -> the gallery on GitHub (which wakes the gift-wrapping automation)
#
# The push always targets a named branch, never a detached HEAD, so the sweep
# works the same from a worktree as from the main checkout.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"

SWEEP_ROOT="${SWEEP_ROOT:-/run/media/adi/winadi/Project}"
export SWEEP_ROOT

BRANCH="${TWELVE_NIGHTS_BRANCH:-main}"

echo "== 1/4 sweeping $SWEEP_ROOT"
python3 scripts/sweep.py

echo "== 2/4 rendering the dispatch"
python3 scripts/render.py

echo "== 3/4 drawing the card"
bash scripts/card.sh

STAMP="$(date +%F)"
cp -f out/card.png "out/card-${STAMP}.png"

echo "== 4/4 publishing"
if git rev-parse --git-dir >/dev/null 2>&1; then
  git add -A .
  if git diff --cached --quiet; then
    echo "nothing new to publish"
  else
    NIGHT="$(ls out/digest-*.md 2>/dev/null | wc -l | tr -d ' ')"
    git commit -q -m "Night ${NIGHT}: the twelve days of your code (${STAMP})"
    if git push -q origin "HEAD:refs/heads/$BRANCH"; then
      echo "published night ${NIGHT} to ${BRANCH}"
    else
      echo "PUBLISH FAILED: could not push HEAD to refs/heads/${BRANCH}" >&2
      exit 1
    fi
  fi
else
  echo "not a git repo, skipping publish"
fi

echo "done."
