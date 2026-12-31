#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
fi
mkdir -p "${VIDEO_DOUBLONS_VIDEOS:-./videos}/_doublons"
docker compose up -d --build
echo "Dashboard : http://localhost:8080"
