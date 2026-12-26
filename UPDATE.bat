@echo off
setlocal
title Video Montage Studio - Updater
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PY_CMD="
if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_CMD=%~dp0.venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        set "PY_CMD=python"
    ) else (
        where py >nul 2>nul
        if not errorlevel 1 set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python not found. Run START.bat once first to set up the portable environment.
    echo [BLAD] Nie znaleziono Pythona. Uruchom najpierw raz START.bat, aby skonfigurowac srodowisko.
    pause
    exit /b 1
)

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0updater.py" %*
) else (
    %PY_CMD% "%~dp0updater.py" %*
)
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
    echo [INFO] Updater finished with code %EXIT_CODE%.
)
pause
exit /b %EXIT_CODE%
