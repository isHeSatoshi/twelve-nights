#!/usr/bin/env bash
# The Night Sweep: mine the workshop, render the dispatch, publish the gift.
#
#   sweep.py  -> data/history.json   (the record)
#   render.py -> out/latest.md/.html (the words + the card)
#   card.sh   -> out/card.png        (the shareable picture)
#   git push  -> the gallery on GitHub (which wakes the gift-wrapping automation)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"

SWEEP_ROOT="${SWEEP_ROOT:-/run/media/adi/winadi/Project}"
export SWEEP_ROOT

echo "== 1/4 sweeping $SWEEP_ROOT"
python3 scripts/sweep.py

echo "== 2/4 rendering the dispatch"
python3 scripts/render.py

echo "== 3/4 drawing the card"
bash scripts/card.sh

STAMP="$(date +%F)"
cp -f out/card.png "out/card-${STAMP}.png" 2>/dev/null || true

echo "== 4/4 publishing"
if git rev-parse --git-dir >/dev/null 2>&1; then
  git add -A out data scripts README.md 2>/dev/null || true
  if git diff --cached --quiet; then
    echo "nothing new to publish"
  else
    NIGHT="$(grep -c . out/latest.md >/dev/null && ls out/digest-*.md 2>/dev/null | wc -l)"
    git commit -q -m "Night ${NIGHT}: the twelve days of your code (${STAMP})"
    git push -q origin HEAD || echo "push failed (offline?)"
    echo "published night ${NIGHT}"
  fi
else
  echo "not a git repo, skipping publish"
fi

echo "done."
