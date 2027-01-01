#!/usr/bin/env bash
# Download the pinned reference and verify a complete non-India candidate.
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "Usage: $0 MANIFEST_JSON ASSETS_DIRECTORY NEW_REPORT_JSON" >&2
  exit 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$1"
ASSETS="$2"
REPORT="$3"
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT

REFERENCE="$WORK/india-priority-exclusion.geojson.gz"
curl --fail --location --silent --show-error --retry 3 \
  https://github.com/actionanand/localtell-data/releases/download/cell-data-v3-border-soi-v1/india-priority-exclusion.geojson.gz \
  -o "$REFERENCE"

printf '%s  %s\n' \
  "f9e7ebfc949ccd57a93942c6e093d71b21bc6510ccc74afe735ea5f02a597f27" \
  "$REFERENCE" | sha256sum -c -

"${PYTHON:-python3}" "$SCRIPT_DIR/check_india_priority_overlap.py" \
  --manifest "$MANIFEST" --assets "$ASSETS" \
  --reference "$REFERENCE" --report "$REPORT"
