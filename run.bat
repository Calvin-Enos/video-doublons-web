@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set "RACINE=%~dp0"

if not exist "%RACINE%.venv\Scripts\python.exe" goto setup
if exist "%RACINE%frontend\dist\index.html" goto run
if exist "%RACINE%frontend\compile\index.html" goto run
goto setup

:setup
call "%RACINE%setup.bat"
if errorlevel 1 exit /b 1

:run
set "PY=%RACINE%.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Environnement Python introuvable. Relancez setup.bat.
  goto echec
)
if not defined VIDEO_DOUBLONS_RACINES set "VIDEO_DOUBLONS_RACINES=%RACINE%videos"
if not defined VIDEO_DOUBLONS_CACHE set "VIDEO_DOUBLONS_CACHE=%RACINE%.cache"
if not defined VIDEO_DOUBLONS_FRONT if exist "%RACINE%frontend\dist\index.html" set "VIDEO_DOUBLONS_FRONT=%RACINE%frontend\dist"
if not defined VIDEO_DOUBLONS_FRONT set "VIDEO_DOUBLONS_FRONT=%RACINE%frontend\compile"
if not defined VIDEO_DOUBLONS_HOTE set "VIDEO_DOUBLONS_HOTE=127.0.0.1"
if not defined VIDEO_DOUBLONS_PORT set "VIDEO_DOUBLONS_PORT=8000"

if not exist "%VIDEO_DOUBLONS_RACINES%" mkdir "%VIDEO_DOUBLONS_RACINES%"
if not exist "%VIDEO_DOUBLONS_CACHE%" mkdir "%VIDEO_DOUBLONS_CACHE%"

echo Dashboard : http://%VIDEO_DOUBLONS_HOTE%:%VIDEO_DOUBLONS_PORT%
echo Le port 8000 est celui du lancement sans Docker. Docker utilise le port 8080.
"%PY%" -m video_doublons_api
if errorlevel 1 goto echec
exit /b 0

:echec
echo Le service s'est arrete. Relancez setup.bat si l'installation est incomplete.
if defined CI exit /b 1
if defined VIDEO_DOUBLONS_SANS_PAUSE exit /b 1
pause
exit /b 1
