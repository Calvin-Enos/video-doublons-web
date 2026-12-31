@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set "RACINE=%~dp0"
set "LOG=%RACINE%setup.log"
> "%LOG%" echo [%DATE% %TIME%] debut de setup.bat

call :dire "Installation de Doublons video"
call :dire "Journal : %LOG%"

call :trouver_python
if errorlevel 1 goto echec

if not exist "%RACINE%.venv\Scripts\python.exe" goto creer_venv
"%RACINE%.venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >> "%LOG%" 2>&1
if not errorlevel 1 goto venv_ok
call :dire "Environnement Python hors 3.10-3.14, recreation de .venv"
rmdir /s /q "%RACINE%.venv"

:creer_venv
call :dire "Creation de l'environnement Python"
call %LANCEUR% -m venv "%RACINE%.venv" >> "%LOG%" 2>&1
if errorlevel 1 (
  call :dire "Impossible de creer .venv. Voir setup.log."
  goto echec
)
:venv_ok
set "PY=%RACINE%.venv\Scripts\python.exe"
if not exist "%PY%" (
  call :dire "Python de l'environnement introuvable : %PY%"
  goto echec
)
"%PY%" -c "import sys; print(sys.executable); print(sys.version)" >> "%LOG%" 2>&1

call :dire "Installation des dependances Python"
"%PY%" -m pip install -U pip >> "%LOG%" 2>&1
if errorlevel 1 (
  call :dire "Echec de la mise a jour de pip. Voir setup.log."
  goto echec
)
"%PY%" -m pip install -e "." >> "%LOG%" 2>&1
if errorlevel 1 (
  call :dire "Echec de l'installation du paquet. Voir setup.log."
  goto echec
)

where npm >nul 2>&1
if errorlevel 1 goto front_sans_node
call :dire "Node.js detecte : compilation du dashboard"
pushd "%RACINE%frontend"
call npm ci >> "%LOG%" 2>&1
if errorlevel 1 (
  popd
  call :dire "Echec de npm ci. Voir setup.log."
  goto echec
)
call npm run build >> "%LOG%" 2>&1
if errorlevel 1 (
  popd
  call :dire "Echec de la compilation du dashboard. Voir setup.log."
  goto echec
)
popd
goto front_ok

:front_sans_node
if exist "%RACINE%frontend\compile\index.html" (
  call :dire "Node.js absent : utilisation du dashboard precompile frontend\compile"
  goto front_ok
)
call :dire "Node.js est absent et le dashboard precompile frontend\compile est introuvable."
goto echec

:front_ok
if exist "%RACINE%frontend\dist\index.html" goto fin_ok
if exist "%RACINE%frontend\compile\index.html" goto fin_ok
call :dire "Le dashboard compile est introuvable."
goto echec

:fin_ok
call :dire "Installation terminee. Lancez run.bat puis ouvrez http://127.0.0.1:8000"
exit /b 0

:trouver_python
set "LANCEUR="
call py -3.12 -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >> "%LOG%" 2>&1
if not errorlevel 1 set "LANCEUR=py -3.12"
if defined LANCEUR goto python_ok
call py -3.11 -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >> "%LOG%" 2>&1
if not errorlevel 1 set "LANCEUR=py -3.11"
if defined LANCEUR goto python_ok
call py -3.13 -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >> "%LOG%" 2>&1
if not errorlevel 1 set "LANCEUR=py -3.13"
if defined LANCEUR goto python_ok
call py -3.10 -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >> "%LOG%" 2>&1
if not errorlevel 1 set "LANCEUR=py -3.10"
if defined LANCEUR goto python_ok
call python -c "import sys; raise SystemExit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)" >> "%LOG%" 2>&1
if not errorlevel 1 set "LANCEUR=python"
if defined LANCEUR goto python_ok
call :dire "Aucune version compatible de Python n'a ete trouvee."
call :dire "Installez Python 3.12 : https://www.python.org/downloads/release/python-31210/"
call :dire "Cochez Add python.exe to PATH. Versions acceptees : 3.10 a 3.14."
exit /b 1
:python_ok
call :dire "Python detecte avec : %LANCEUR%"
call %LANCEUR% -c "import sys; print(sys.version)" >> "%LOG%" 2>&1
exit /b 0

:dire
echo %~1
>> "%LOG%" echo %~1
exit /b 0

:echec
call :dire "Installation interrompue. Le detail est dans setup.log."
if defined CI exit /b 1
if defined VIDEO_DOUBLONS_SANS_PAUSE exit /b 1
pause
exit /b 1
