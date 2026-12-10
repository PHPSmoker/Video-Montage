@echo off
setlocal
cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "DEPS_MARK=%~dp0.venv\.deps_installed_v2"

if exist "%VENV_PY%" if exist "%DEPS_MARK%" goto :launch

echo.
echo ================================================================
echo   Video Montage Studio - First-time automatic setup
echo   Pierwsze uruchomienie - automatyczna konfiguracja srodowiska
echo ================================================================
echo.

REM 1. Check for real system Python 3.10+ (ignore Microsoft Store stub)
set "SYS_PY="
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 (
    set "SYS_PY=python"
    goto :setup_with_sys_python
)

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if not errorlevel 1 (
    set "SYS_PY=py -3"
    goto :setup_with_sys_python
)

REM 2. No Python found - download portable Python 3.12 via uv (no admin needed)
echo [INFO] Python 3.10+ not found on this PC.
echo [INFO] Nie wykryto Pythona 3.10+ - pobieram lokalna, przenosna wersje...
echo.

set "TOOLS_DIR=%~dp0.tools"
set "UV_DIR=%TOOLS_DIR%\uv"
set "UV_EXE=%UV_DIR%\uv.exe"
set "UV_PYTHON_INSTALL_DIR=%TOOLS_DIR%\python"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_ARCH=x86_64"
if /I "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "UV_ARCH=aarch64"

if exist "%UV_EXE%" goto :uv_ready

echo [1/3] Downloading portable Python manager (uv)...
if not exist "%UV_DIR%" mkdir "%UV_DIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $url='https://github.com/astral-sh/uv/releases/latest/download/uv-'+$env:UV_ARCH+'-pc-windows-msvc.zip'; $zip=Join-Path $env:UV_DIR 'uv.zip'; Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing; Expand-Archive -Path $zip -DestinationPath $env:UV_DIR -Force; Remove-Item $zip -Force -ErrorAction SilentlyContinue; $f=Get-ChildItem -Path $env:UV_DIR -Filter 'uv.exe' -Recurse | Select-Object -First 1; if ($f -and $f.FullName -ne $env:UV_EXE) { Copy-Item $f.FullName $env:UV_EXE -Force }"
if errorlevel 1 goto :setup_failed

:uv_ready
if not exist "%UV_EXE%" goto :setup_failed

echo [2/3] Downloading portable Python 3.12 and creating .venv...
"%UV_EXE%" venv "%~dp0.venv" --python 3.12
if errorlevel 1 goto :setup_failed

echo [3/3] Installing app dependencies...
"%UV_EXE%" pip install --python "%VENV_PY%" -r "%~dp0requirements.txt"
if errorlevel 1 goto :setup_failed

echo ok> "%DEPS_MARK%"
goto :launch

:setup_with_sys_python
echo [1/2] Creating virtual environment (.venv) using system Python...
if exist "%VENV_PY%" goto :sys_pip_install
%SYS_PY% -m venv "%~dp0.venv"
if errorlevel 1 goto :setup_failed

:sys_pip_install
echo [2/2] Installing app dependencies...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto :setup_failed

echo ok> "%DEPS_MARK%"
goto :launch

:launch
echo.
echo Starting Video Montage Studio...
"%VENV_PY%" "%~dp0app.py" %*
if errorlevel 1 goto :app_failed
exit /b 0

:app_failed
echo.
echo [ERROR] Application exited with an error.
pause
exit /b 1

:setup_failed
echo.
echo [ERROR] Automatic setup failed. Check your internet connection and try again.
echo [BLAD] Automatyczna konfiguracja nie powiodla sie. Sprawdz polaczenie z internetem i sprobuj ponownie.
pause
exit /b 1