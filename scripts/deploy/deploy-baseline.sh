#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <target-org-alias-or-username>"
  exit 1
fi

TARGET_ORG="$1"

sf project deploy start \
  --target-org "$TARGET_ORG" \
  --manifest manifest/package-baseline.xml
