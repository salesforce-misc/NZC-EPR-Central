#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <target-org-alias-or-username> <analytics|industries|all>"
  exit 1
fi

TARGET_ORG="$1"
OPTIONAL_SET="$2"

deploy_manifest() {
  local manifest_path="$1"
  echo "Deploying manifest: ${manifest_path}"
  sf project deploy start \
    --target-org "$TARGET_ORG" \
    --manifest "$manifest_path"
}

case "$OPTIONAL_SET" in
  analytics)
    deploy_manifest manifest/package-analytics.xml
    ;;
  industries)
    deploy_manifest manifest/package-industries.xml
    ;;
  all)
    deploy_manifest manifest/package-industries.xml
    deploy_manifest manifest/package-analytics.xml
    ;;
  *)
    echo "Invalid optional set: $OPTIONAL_SET"
    echo "Allowed values: analytics | industries | all"
    exit 1
    ;;
esac
