#!/usr/bin/env bash
set -euo pipefail

: "${GH_USER:?Set GH_USER to your GitHub username in lowercase}"
TARGET="ghcr.io/$GH_USER/secure-app:${1:-1.0}"

./security/vulnerability-gate.sh secure-app:1.0
docker tag secure-app:1.0 "$TARGET"
docker push "$TARGET"
