#!/usr/bin/env bash
set -euo pipefail

file="${1:-docker/Dockerfile}"
allowed='^python:3\.13-slim@sha256:[a-f0-9]{64}$'
count=0
failed=0

while read -r _ image _; do
    count=$((count + 1))
    if [[ $image =~ $allowed ]]; then
        echo "PASS: $image"
    else
        echo "FAIL: $image is not an approved, pinned image"
        failed=1
    fi
done < <(grep -i '^FROM ' "$file")

if (( count == 0 || failed == 1 )); then
    exit 1
fi
