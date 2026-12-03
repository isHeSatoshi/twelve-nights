#!/usr/bin/env bash
# Render the share card to a full-page PNG using headless chromium.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HTML="${1:-$HERE/out/latest.html}"
PNG="${2:-$HERE/out/card.png}"
CHROME="${CHROME:-chromium}"

if [[ ! -f "$HTML" ]]; then
  echo "no html at $HTML" >&2
  exit 1
fi

HEIGHT="$("$CHROME" --headless --no-sandbox --disable-gpu --dump-dom "file://$HTML" 2>/dev/null \
  | grep -o 'H[0-9]\+' | head -1 | tr -d 'H')"

if [[ -z "${HEIGHT:-}" ]]; then
  HEIGHT=2600
  echo "could not measure page height, falling back to $HEIGHT" >&2
fi

"$CHROME" --headless --no-sandbox --disable-gpu --hide-scrollbars \
  --force-device-scale-factor=2 --window-size=1000,$((HEIGHT + 40)) \
  --screenshot="$PNG" "file://$HTML" 2>/dev/null

echo "card -> $PNG (${HEIGHT}px tall)"
