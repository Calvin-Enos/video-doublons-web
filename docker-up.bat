@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".env" if exist ".env.example" copy /Y ".env.example" ".env" >nul

if not defined VIDEO_DOUBLONS_VIDEOS set "VIDEO_DOUBLONS_VIDEOS=%~dp0videos"
if not exist "%VIDEO_DOUBLONS_VIDEOS%" mkdir "%VIDEO_DOUBLONS_VIDEOS%"

where docker >nul 2>&1
if errorlevel 1 (
  echo Docker est introuvable. Installez Docker Desktop avec le moteur WSL2, puis relancez.
  goto echec
)

docker compose up -d --build
if errorlevel 1 (
  echo Echec de docker compose. Verifiez que Docker Desktop est demarre.
  goto echec
)

echo Dashboard : http://localhost:8080
echo Le port 8080 est celui de Docker. Sans Docker, run.bat utilise le port 8000.
exit /b 0

:echec
if defined CI exit /b 1
if defined VIDEO_DOUBLONS_SANS_PAUSE exit /b 1
pause
exit /b 1
