#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ] || [ ! -f "frontend/dist/index.html" ]; then
  ./setup.sh
fi

export VIDEO_DOUBLONS_RACINES="${VIDEO_DOUBLONS_RACINES:-$PWD/videos}"
export VIDEO_DOUBLONS_CACHE="${VIDEO_DOUBLONS_CACHE:-$PWD/.cache}"
export VIDEO_DOUBLONS_FRONT="${VIDEO_DOUBLONS_FRONT:-$PWD/frontend/dist}"
export VIDEO_DOUBLONS_HOTE="${VIDEO_DOUBLONS_HOTE:-127.0.0.1}"
export VIDEO_DOUBLONS_PORT="${VIDEO_DOUBLONS_PORT:-8000}"

mkdir -p "$VIDEO_DOUBLONS_RACINES" "$VIDEO_DOUBLONS_CACHE"
echo "Dashboard : http://${VIDEO_DOUBLONS_HOTE}:${VIDEO_DOUBLONS_PORT}"
exec ".venv/bin/python" -m video_doublons_api
