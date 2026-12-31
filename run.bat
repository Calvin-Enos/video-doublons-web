@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" goto setup
if not exist "frontend\dist\index.html" goto setup
goto run

:setup
call "%~dp0setup.bat"
if errorlevel 1 exit /b 1

:run
set "PY=%~dp0.venv\Scripts\python.exe"
if not defined VIDEO_DOUBLONS_RACINES set "VIDEO_DOUBLONS_RACINES=%~dp0videos"
if not defined VIDEO_DOUBLONS_CACHE set "VIDEO_DOUBLONS_CACHE=%~dp0.cache"
if not defined VIDEO_DOUBLONS_FRONT set "VIDEO_DOUBLONS_FRONT=%~dp0frontend\dist"
if not defined VIDEO_DOUBLONS_HOTE set "VIDEO_DOUBLONS_HOTE=127.0.0.1"
if not defined VIDEO_DOUBLONS_PORT set "VIDEO_DOUBLONS_PORT=8000"

if not exist "%VIDEO_DOUBLONS_RACINES%" mkdir "%VIDEO_DOUBLONS_RACINES%"
if not exist "%VIDEO_DOUBLONS_CACHE%" mkdir "%VIDEO_DOUBLONS_CACHE%"

echo Dashboard : http://%VIDEO_DOUBLONS_HOTE%:%VIDEO_DOUBLONS_PORT%
"%PY%" -m video_doublons_api
