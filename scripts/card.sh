#!/usr/bin/env bash
# Render the share card to a full-page PNG using headless chromium.
#
# Chromium puts a unix socket inside TMPDIR, and the socket path is limited to
# ~104 characters. The gallery lives deep under /run/media, so the scratch
# directory has to be short or chromium aborts with "Socket path too long".
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HTML="${1:-$HERE/out/latest.html}"
PNG="${2:-$HERE/out/card.png}"
CHROME="${CHROME:-chromium}"

if [[ ! -f "$HTML" ]]; then
  echo "no html at $HTML" >&2
  exit 1
fi

SCRATCH="$(mktemp -d /tmp/n3card.XXXXXX)"
cleanup() { rm -rf "$SCRATCH"; }
trap cleanup EXIT

chrome() {
  TMPDIR="$SCRATCH" \
  XDG_CACHE_HOME="$SCRATCH/c" \
  XDG_CONFIG_HOME="$SCRATCH/h" \
  XDG_DATA_HOME="$SCRATCH/d" \
  "$CHROME" --headless --no-sandbox --disable-gpu \
    --user-data-dir="$SCRATCH/profile" \
    --allow-file-access-from-files \
    "$@"
}

HEIGHT="$(chrome --dump-dom "file://$HTML" 2>/dev/null \
  | grep -o 'H[0-9]\+' | head -1 | tr -d 'H')"

if [[ -z "${HEIGHT:-}" ]]; then
  HEIGHT=2600
  echo "could not measure page height, falling back to $HEIGHT" >&2
fi

chrome --hide-scrollbars --force-device-scale-factor=2 \
  --window-size=1000,$((HEIGHT + 40)) \
  --screenshot="$PNG" "file://$HTML" 2>/dev/null

echo "card -> $PNG (${HEIGHT}px tall)"
