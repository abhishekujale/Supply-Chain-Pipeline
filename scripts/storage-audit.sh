#!/usr/bin/env bash
set -euo pipefail
df -h /
docker system df
docker ps -a --size
docker images
docker volume ls
