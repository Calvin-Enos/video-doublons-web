@echo off
setlocal
cd /d "%~dp0"
if not defined VIDEO_DOUBLONS_VIDEOS set "VIDEO_DOUBLONS_VIDEOS=%~dp0videos"
if not exist "%VIDEO_DOUBLONS_VIDEOS%\_doublons" mkdir "%VIDEO_DOUBLONS_VIDEOS%\_doublons"
docker compose up -d --build
echo Dashboard : http://localhost:8080
