@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if errorlevel 1 (
  echo Python 3.10 ou plus recent est necessaire.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv ".venv"
)

set "PY=%~dp0.venv\Scripts\python.exe"
"%PY%" -m pip install -U pip
"%PY%" -m pip install -e ".[dev]"

where npm >nul 2>&1
if errorlevel 1 (
  echo Node.js et npm sont necessaires pour compiler le dashboard.
  exit /b 1
)

pushd "%~dp0frontend"
call npm ci
call npm run build
popd

echo Installation terminee.
