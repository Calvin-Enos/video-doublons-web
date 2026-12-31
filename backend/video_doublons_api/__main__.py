"""Lance l'API en local : python -m video_doublons_api."""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    hote = os.environ.get("VIDEO_DOUBLONS_HOTE", "127.0.0.1")
    port = int(os.environ.get("VIDEO_DOUBLONS_PORT", "8000"))
    uvicorn.run("video_doublons_api.app:app", host=hote, port=port, reload=False)


if __name__ == "__main__":
    main()
