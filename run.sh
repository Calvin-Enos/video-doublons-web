#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ] || { [ ! -f "frontend/dist/index.html" ] && [ ! -f "frontend/compile/index.html" ]; }; then
  ./setup.sh
fi

export VIDEO_DOUBLONS_RACINES="${VIDEO_DOUBLONS_RACINES:-$PWD/videos}"
export VIDEO_DOUBLONS_CACHE="${VIDEO_DOUBLONS_CACHE:-$PWD/.cache}"
if [ -z "${VIDEO_DOUBLONS_FRONT:-}" ]; then
  if [ -f "frontend/dist/index.html" ]; then
    export VIDEO_DOUBLONS_FRONT="$PWD/frontend/dist"
  else
    export VIDEO_DOUBLONS_FRONT="$PWD/frontend/compile"
  fi
fi
export VIDEO_DOUBLONS_HOTE="${VIDEO_DOUBLONS_HOTE:-127.0.0.1}"
export VIDEO_DOUBLONS_PORT="${VIDEO_DOUBLONS_PORT:-8000}"

mkdir -p "$VIDEO_DOUBLONS_RACINES" "$VIDEO_DOUBLONS_CACHE"
echo "Dashboard : http://${VIDEO_DOUBLONS_HOTE}:${VIDEO_DOUBLONS_PORT}"
echo "Le port 8000 est celui du lancement sans Docker. Docker utilise le port 8080."
exec ".venv/bin/python" -m video_doublons_api
