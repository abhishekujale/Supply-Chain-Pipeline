#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:-secure-app:1.0}"
TRIVY="aquasec/trivy:0.77.0"

mkdir -p reports
docker save "$IMAGE" -o reports/image.tar

trivy() {
    docker run --rm \
        -v trivy-cache:/root/.cache/ \
        -v "$PWD/reports:/reports:ro" \
        "$TRIVY" image --input /reports/image.tar "$@"
}

trivy --scanners vuln,secret --severity HIGH,CRITICAL > reports/trivy-report.txt
trivy --format cyclonedx > reports/sbom.json

rm reports/image.tar
cat reports/trivy-report.txt
