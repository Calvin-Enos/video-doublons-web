#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
fi
mkdir -p "${VIDEO_DOUBLONS_VIDEOS:-./videos}"
docker compose up -d --build
echo "Dashboard : http://localhost:8080"
echo "Le port 8080 est celui de Docker. Sans Docker, run.sh utilise le port 8000."
