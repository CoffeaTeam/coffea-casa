#!/usr/bin/env bash
# Render the SVG sources of the docs figures to PNG (the PDF/ePub builds on
# Read the Docs cannot embed SVG). Needs Google Chrome or Chromium.
#
#   tools/render-docs-figures.sh            # all figures below
#
# Each SVG declares its size (width/height); the PNG is rendered at 2x.
set -euo pipefail
cd "$(dirname "$0")/../docs/_static"
CHROME="${CHROME:-}"
for c in "$CHROME" google-chrome chromium chromium-browser \
         "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"; do
  [ -n "$c" ] && command -v "$c" >/dev/null 2>&1 && { CHROME="$c"; break; }
done
[ -n "$CHROME" ] || { echo "Chrome/Chromium not found; set CHROME=" >&2; exit 1; }
for name in coffea-casa-architecture coffea-casa-resources; do
  w=$(sed -n 's/.*<svg[^>]* width="\([0-9]*\)".*/\1/p' "$name.svg" | head -1)
  h=$(sed -n 's/.*<svg[^>]* height="\([0-9]*\)".*/\1/p' "$name.svg" | head -1)
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars \
    --force-device-scale-factor=2 --window-size="$w,$h" \
    --screenshot="$PWD/$name.png" "file://$PWD/$name.svg" >/dev/null 2>&1
  echo "$name.png (${w}x${h} @2x)"
done
